"""Real local document parsing and safe upload storage for TXT, CSV, JSON, DOCX, PDF, and image metadata."""
import base64
import csv
import io
import json
import os
import re
import secrets
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

from .db import ROOT

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB per attachment
MAX_EXTRACTED_CHARS = 30000
ALLOWED_EXTENSIONS = {'.txt', '.md', '.csv', '.json', '.log', '.docx', '.pdf', '.png', '.jpg', '.jpeg', '.webp'}


def upload_root() -> Path:
    path = Path(os.environ.get('FILEFLOW_UPLOAD_DIR', ROOT / 'data' / 'uploads'))
    path.mkdir(parents=True, exist_ok=True)
    return path


def sanitize_filename(filename: str) -> str:
    base = Path(filename or 'document.txt').name
    clean = re.sub(r'[^A-Za-z0-9._-]+', '_', base).strip('._')
    return clean[:120] or 'document.txt'


def _decode_text_bytes(raw: bytes) -> str:
    for enc in ('utf-8', 'utf-16', 'cp1252', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', errors='replace')


def _extract_docx(raw: bytes) -> tuple[str, str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        parts = []
        xml_names = [n for n in zf.namelist() if n == 'word/document.xml' or re.match(r'word/(header|footer)\d*\.xml$', n)]
        for name in sorted(xml_names):
            root = ET.fromstring(zf.read(name))
            paragraphs = []
            for p in root.iter():
                if p.tag.endswith('}p'):
                    texts = [t.text for t in p.iter() if t.tag.endswith('}t') and t.text]
                    line = ''.join(texts).strip()
                    if line:
                        paragraphs.append(line)
            if paragraphs:
                parts.append('\n'.join(paragraphs))
    text = '\n\n'.join(parts).strip()
    return text[:MAX_EXTRACTED_CHARS], 'docx-xml-parser'


def _unescape_pdf_literal(s: bytes) -> str:
    out = bytearray()
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == 92 and i + 1 < n:  # backslash
            nxt = s[i + 1]
            mapping = {ord('n'): 10, ord('r'): 13, ord('t'): 9, ord('b'): 8, ord('f'): 12, ord('('): 40, ord(')'): 41, 92: 92}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            if 48 <= nxt <= 55:  # octal \ddd
                oct_digits = s[i + 1:i + 4]
                m = re.match(rb'[0-7]{1,3}', oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    i += 1 + len(m.group(0))
                    continue
            if nxt in (10, 13):
                i += 2
                continue
        out.append(ch)
        i += 1
    if out.startswith(b'\xfe\xff'):
        return out[2:].decode('utf-16-be', errors='replace')
    return out.decode('latin-1', errors='replace')


def _extract_pdf_streams(raw: bytes) -> list[str]:
    chunks = []
    # Decompress FlateDecode / general zlib streams and inspect raw content operators too
    candidates = [raw]
    for m in re.finditer(rb'stream\r?\n(.*?)\r?\nendstream', raw, re.S):
        stream_data = m.group(1)
        try:
            candidates.append(zlib.decompress(stream_data))
        except Exception:
            candidates.append(stream_data)

    for data in candidates:
        # Extract text inside BT ... ET blocks or Tj/TJ operators
        for m in re.finditer(rb'\(((?:\\.|[^\\()])*)\)\s*Tj', data, re.S):
            txt = _unescape_pdf_literal(m.group(1)).strip()
            if txt:
                chunks.append(txt)
        for m in re.finditer(rb'\[(.*?)\]\s*TJ', data, re.S):
            parts = [_unescape_pdf_literal(p.group(1)) for p in re.finditer(rb'\(((?:\\.|[^\\()])*)\)', m.group(1), re.S)]
            joined = ''.join(parts).strip()
            if joined:
                chunks.append(joined)
        # Fallback for hex strings <...> Tj
        for m in re.finditer(rb'<([0-9A-Fa-f\s]+)>\s*Tj', data):
            hex_clean = re.sub(rb'\s+', b'', m.group(1))
            if len(hex_clean) % 2 == 0 and len(hex_clean) >= 4:
                try:
                    raw_str = bytes.fromhex(hex_clean.decode('ascii'))
                    decoded = raw_str[2:].decode('utf-16-be', errors='ignore') if raw_str.startswith(b'\xfe\xff') else raw_str.decode('latin-1', errors='ignore')
                    if decoded.strip():
                        chunks.append(decoded.strip())
                except Exception:
                    pass
    return chunks


def _extract_pdf(raw: bytes) -> tuple[str, str]:
    try:
        import pypdf  # type: ignore
        reader = pypdf.PdfReader(io.BytesIO(raw))
        text = '\n'.join(page.extract_text() or '' for page in reader.pages).strip()
        if text:
            return text[:MAX_EXTRACTED_CHARS], 'pypdf'
    except Exception:
        pass

    chunks = _extract_pdf_streams(raw)
    text = re.sub(r'\s+', ' ', ' '.join(chunks)).strip()
    if text:
        return text[:MAX_EXTRACTED_CHARS], 'pdf-stream-parser'
    return 'Scanned or image-only PDF (no embedded text layer detected). Attach text/DOCX or enable Vision LLM for OCR.', 'pdf-no-text-layer'


def _inspect_image(raw: bytes, ext: str) -> tuple[str, str]:
    dims = ''
    try:
        if ext == '.png' and raw[:8] == b'\x89PNG\r\n\x1a\n' and len(raw) >= 24:
            w, h = struct.unpack('>II', raw[16:24])
            dims = f'{w}x{h}px'
        elif ext in ('.jpg', '.jpeg') and raw[:2] == b'\xff\xd8':
            i = 2
            while i < len(raw) - 9:
                if raw[i] != 0xFF:
                    break
                marker = raw[i + 1]
                if marker in (0xC0, 0xC2):
                    h, w = struct.unpack('>HH', raw[i + 5:i + 9])
                    dims = f'{w}x{h}px'
                    break
                if marker == 0xD9 or marker == 0xDA:
                    break
                seg_len = struct.unpack('>H', raw[i + 2:i + 4])[0]
                i += 2 + seg_len
    except Exception:
        pass
    info = f'{ext.lstrip(".").upper()} image' + (f' ({dims})' if dims else '')
    return f'{info} attached. No embedded text layer; manual visual check or Vision LLM required.', 'image-metadata'


def extract_text_from_bytes(filename: str, raw: bytes) -> tuple[str, str]:
    ext = Path(filename).suffix.lower()
    if ext in ('.txt', '.md', '.log'):
        return _decode_text_bytes(raw).strip()[:MAX_EXTRACTED_CHARS], 'plain-text'
    if ext == '.csv':
        decoded = _decode_text_bytes(raw)
        rows = list(csv.reader(io.StringIO(decoded)))
        preview = '\n'.join(', '.join(r) for r in rows[:60])
        return preview.strip()[:MAX_EXTRACTED_CHARS], 'csv-parser'
    if ext == '.json':
        decoded = _decode_text_bytes(raw)
        try:
            obj = json.loads(decoded)
            return json.dumps(obj, indent=2, ensure_ascii=False)[:MAX_EXTRACTED_CHARS], 'json-parser'
        except Exception:
            return decoded.strip()[:MAX_EXTRACTED_CHARS], 'plain-text'
    if ext == '.docx':
        try:
            return _extract_docx(raw)
        except Exception:
            return 'Unable to parse DOCX XML structure.', 'docx-parse-error'
    if ext == '.pdf':
        return _extract_pdf(raw)
    if ext in ('.png', '.jpg', '.jpeg', '.webp'):
        return _inspect_image(raw, ext)
    return _decode_text_bytes(raw).strip()[:MAX_EXTRACTED_CHARS], 'fallback-text'


def save_and_extract(file_id: str, filename: str, content_base64: str, content_type: str = '') -> dict:
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f'Unsupported file type "{ext or "unknown"}". Allowed: {", ".join(sorted(ALLOWED_EXTENSIONS))}')

    try:
        # Strip optional data URL prefix if sent from browser
        b64_payload = content_base64.split(',', 1)[-1].strip()
        raw = base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise ValueError('Invalid base64 file content') from exc

    if not raw:
        raise ValueError('Uploaded file is empty')
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError(f'File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB')

    target_dir = upload_root() / re.sub(r'[^A-Za-z0-9_-]+', '_', file_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f'{secrets.token_hex(6)}_{clean_name}'
    target_path = target_dir / stored_name
    target_path.write_bytes(raw)

    extracted_text, method = extract_text_from_bytes(clean_name, raw)
    return {
        'filename': clean_name,
        'content_type': content_type or 'application/octet-stream',
        'size_bytes': len(raw),
        'storage_path': str(target_path),
        'extracted_text': extracted_text,
        'extraction_method': method,
    }
