import base64
import io
from pathlib import Path
import zipfile
import zlib
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.ai_assistant import ai_config
from backend.app.db import Session
from backend.tests.test_workflow import client, login


def _make_minimal_docx(text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        zf.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>')
        zf.writestr(
            'word/document.xml',
            f'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>',
        )
    return buf.getvalue()


def _make_minimal_pdf(text: str) -> bytes:
    stream = zlib.compress(f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'.encode('latin-1'))
    return (
        b'%PDF-1.4\n1 0 obj << /Length '
        + str(len(stream)).encode('ascii')
        + b' /Filter /FlateDecode >>\nstream\n'
        + stream
        + b'\nendstream\nendobj\n%%EOF\n'
    )


def test_document_upload_parsing_and_grounded_qa(client):
    login(client, 'officer')
    docx_bytes = _make_minimal_docx('Income Certificate verified: Annual income INR 180000 for scholarship.')
    pdf_bytes = _make_minimal_pdf('Tax Clearance Receipt #TX-909 paid on 2026-10-12')

    up_docx = client.post(
        '/api/files/GOV-2026-0001/documents',
        json={
            'filename': 'income_cert.docx',
            'content_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'content_base64': base64.b64encode(docx_bytes).decode('ascii'),
            'is_public': True,
        },
    )
    assert up_docx.status_code == 201
    assert 'INR 180000' in up_docx.json()['extracted_text']
    assert up_docx.json()['extraction_method'] == 'docx-xml-parser'

    up_pdf = client.post(
        '/api/files/GOV-2026-0001/documents',
        json={
            'filename': 'tax_receipt.pdf',
            'content_type': 'application/pdf',
            'content_base64': base64.b64encode(pdf_bytes).decode('ascii'),
            'is_public': False,
        },
    )
    assert up_pdf.status_code == 201
    assert 'TX-909' in up_pdf.json()['extracted_text']

    # Grounded Q&A answers applicant, movement history, dwell, and uploaded document contents specifically
    ai_config.provider = 'local'
    who = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'Who is the applicant?'}).json()['answer']
    assert 'Asha Patel' in who

    hist = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'Summarize the movement history'}).json()['answer']
    assert 'Submission' in hist

    dwell = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'How long has this been stuck?'}).json()['answer']
    assert 'SLA' in dwell

    docs_ans = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'What do the uploaded documents say?'}).json()['answer']
    assert 'income_cert.docx' in docs_ans and 'tax_receipt.pdf' in docs_ans

    # Private staff attachment must not be downloadable by citizen
    doc_id_private = up_pdf.json()['id']
    login(client, 'citizen')
    assert client.get(f'/api/files/GOV-2026-0001/documents/{doc_id_private}/content').status_code == 403


def test_missing_uploaded_file_returns_gone(client):
    import base64
    from sqlalchemy import select
    from backend.app.models import FileDocument

    login(client, 'officer')
    uploaded = client.post(
        '/api/files/GOV-2026-0001/documents',
        json={
            'filename': 'temporary.txt',
            'content_type': 'text/plain',
            'content_base64': base64.b64encode(b'temporary document').decode('ascii'),
            'is_public': True,
        },
    )
    assert uploaded.status_code == 201
    with Session() as db:
        doc = db.scalar(select(FileDocument).where(FileDocument.id == uploaded.json()['id']))
        Path(doc.storage_path).unlink()

    response = client.get(f"/api/files/GOV-2026-0001/documents/{uploaded.json()['id']}/content")
    assert response.status_code == 410
    assert 'free hosting may clear' in response.json()['detail']


def test_send_back_reject_and_remark_preservation(client):
    login(client, 'officer')
    # Add substantive bottleneck remark on GOV-2026-0004 (which is at Verification or Stage 0/3)
    # GOV-2026-0004: i=3 => STAGES[3] = 'Officer Approval', dept = 3%3+1 = 1
    assert client.post('/api/files/GOV-2026-0004/remarks', json={'text': 'Missing documents: applicant address proof required'}).status_code == 200
    # Send back from Officer Approval -> Department Review with generic handoff note
    back = client.post('/api/files/GOV-2026-0004/move', json={'stage': 'Department Review', 'note': 'Returned by officer for department re-check'})
    assert back.status_code == 200
    detail = client.get('/api/files/GOV-2026-0004').json()
    assert detail['stage'] == 'Department Review'
    # Latest remark is preserved rather than overwritten by handoff note
    assert 'Missing documents' in detail['remarks'][0]['text']
    assert detail['movements'][0]['note'] == 'Returned by officer for department re-check'

    # Reject file permanently
    rej = client.post('/api/files/GOV-2026-0004/reject', json={'note': 'Duplicate filing confirmed after department check'})
    assert rej.status_code == 200
    after_rej = client.get('/api/files/GOV-2026-0004').json()
    assert after_rej['status'] == 'Rejected'
    assert after_rej['analysis']['priority_score'] == 0
    assert client.post('/api/files/GOV-2026-0004/move', json={'stage': 'Officer Approval', 'note': 'Cannot move'}).status_code == 409


def test_citizen_submission_diagnosis_and_seeded_flows(client):
    # Seeded data populates citizen submissions, escalations, and audit logs
    login(client, 'citizen')
    subs = client.get('/api/citizen/submissions').json()
    assert len(subs) >= 4

    # New citizen submission without remarks diagnoses from description instead of blind unclassified
    created = client.post(
        '/api/citizen/submissions',
        json={
            'kind': 'Application',
            'title': 'Residence certificate missing proof follow-up',
            'description': 'Applicant has not provided required supporting documents and address proof is absent.',
            'department_id': 1,
        },
    )
    assert created.status_code == 201
    fid = created.json()['file_id']

    login(client, 'officer')
    detail = client.get(f'/api/files/{fid}').json()
    assert detail['analysis']['delay_reason'] == 'missing_info'
    assert detail['analysis']['confidence'] > 0

    # Escalations endpoint & CSV include key fields
    escs = client.get('/api/escalations').json()
    assert len(escs) >= 1
    csv_text = client.get('/api/reports.csv').text
    assert 'Title,Department,Stage,Status,Impact' in csv_text
    assert 'Recommended action,Escalated' in csv_text


def test_admin_user_update_audit_names_and_ai_config_persistence(client):
    original_provider = ai_config.provider
    original_key = ai_config.gemini_api_key
    try:
        login(client, 'admin')
        # Audit returns human actor names
        audits = client.get('/api/audit').json()
        assert len(audits) >= 1
        assert audits[0]['actor_name']

        # Edit a user's department/role
        users = client.get('/api/admin/users').json()
        target = next(u for u in users if u['email'] == 'finance.clerk@fileflow.app')
        upd = client.put(f"/api/admin/users/{target['id']}", json={'role': 'officer', 'department_id': 3})
        assert upd.status_code == 200
        assert upd.json()['role'] == 'officer' and upd.json()['department_id'] == 3

        # AI config persists to DB and supports clearing keys
        client.put('/api/admin/ai-config', json={'provider': 'gemini', 'gemini_api_key': 'temp-key-123'})
        assert ai_config.gemini_api_key == 'temp-key-123'
        ai_config.gemini_api_key = ''
        with Session() as db:
            ai_config.load_from_db(db)
        assert ai_config.gemini_api_key == 'temp-key-123'

        cleared = client.put('/api/admin/ai-config', json={'provider': 'local', 'clear_gemini_api_key': True})
        assert cleared.status_code == 200
        assert cleared.json()['has_gemini_key'] is False

        # Non-JSON LLM response sets fallback_notice instead of silent fallback
        client.put('/api/admin/ai-config', json={'provider': 'gemini', 'gemini_api_key': 'temp-key-456'})
        login(client, 'officer')
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {'candidates': [{'content': {'parts': [{'text': 'Sorry, not valid JSON here'}]}}]}
        with patch('backend.app.ai_assistant.httpx.AsyncClient.post', new=AsyncMock(return_value=mock_resp)):
            brief = client.post('/api/files/GOV-2026-0001/ai-brief').json()
            assert brief['provider'] == 'local'
            assert 'fallback_notice' in brief
    finally:
        ai_config.provider = original_provider
        ai_config.gemini_api_key = original_key
