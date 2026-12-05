"""Citizen ownership, assisted intake, document attachment, and explicitly public communication."""
import hashlib
import os
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from .db import get_db
from .models import User, Department, Application, File, Movement, CitizenProfile, Submission, PublicUpdate, FileDocument
from .models import now
from .citizen_schemas import CitizenRegister, ProfileInput, SubmissionInput, AssistedInput, ReceiptInput, PublicMessage
from .schemas import DocumentUploadInput
from .security import roles, hash_password
from .services import refresh, audit
from .doc_parser import save_and_extract

router = APIRouter(prefix='/api', tags=['Citizen and assisted services'])


def seed_citizen(db):
    """Ensure the default citizen account exists on fresh or existing databases."""
    if os.environ.get('SEED_DEMO_USERS', 'true').lower() not in {'1', 'true', 'yes'}:
        return
    if not db.scalar(select(User).where(User.email == 'citizen@fileflow.app')):
        user = User(name='Asha Patel', email='citizen@fileflow.app', password=hash_password('FileFlow@123'), role='citizen', department_id=None)
        db.add(user)
        db.flush()
        db.add(CitizenProfile(user_id=user.id, locality='Central Ward'))
        db.commit()


def profile_data(db, user):
    profile = db.get(CitizenProfile, user.id)
    return {
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'phone': profile.phone if profile else '',
        'locality': profile.locality if profile else '',
    }


def public_submission(db, s, include_private=True):
    """Allowlist projection: never return internal remarks, decisions, AI scores or contact to receipt lookups."""
    f = db.get(File, s.file_id)
    result = {
        'file_id': f.id,
        'title': f.title,
        'kind': s.kind,
        'channel': s.channel,
        'department': db.get(Department, f.department_id).name,
        'stage': f.stage,
        'status': f.status,
        'created_at': s.created_at,
        'movements': [
            {'stage': m.to_stage, 'entered_at': m.entered_at}
            for m in db.scalars(select(Movement).where(Movement.file_id == f.id).order_by(Movement.id))
        ],
        'updates': [
            {'id': p.id, 'text': p.text, 'author_kind': p.author_kind, 'created_at': p.created_at}
            for p in db.scalars(select(PublicUpdate).where(PublicUpdate.file_id == f.id).order_by(PublicUpdate.id))
        ],
    }
    if include_private:
        docs = [
            {'id': d.id, 'filename': d.filename, 'size_bytes': d.size_bytes, 'created_at': d.created_at}
            for d in db.scalars(
                select(FileDocument)
                .where(FileDocument.file_id == f.id, FileDocument.is_public == True)
                .order_by(FileDocument.id.desc())
            )
        ]
        result.update(description=s.description, applicant_name=s.applicant_name, phone=s.phone, documents=docs)
    return result


def owned(db, user, file_id):
    s = db.scalar(select(Submission).where(Submission.file_id == file_id, Submission.citizen_id == user.id))
    if not s:
        raise HTTPException(404, 'Submission not found')
    return s


def staff_submission(db, user, file_id):
    s = db.scalar(select(Submission).where(Submission.file_id == file_id))
    if not s:
        raise HTTPException(404, 'This file has no citizen submission')
    f = db.get(File, file_id)
    if f.department_id != user.department_id:
        raise HTTPException(403, 'File belongs to another department')
    return s


def _store_documents(db, file_id: str, documents: list[DocumentUploadInput], user_id: int, uploader_role: str):
    for doc in documents:
        try:
            info = save_and_extract(file_id, doc.filename, doc.content_base64, doc.content_type)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        db.add(
            FileDocument(
                file_id=file_id,
                filename=info['filename'],
                content_type=info['content_type'],
                size_bytes=info['size_bytes'],
                storage_path=info['storage_path'],
                extracted_text=info['extracted_text'],
                extraction_method=info['extraction_method'],
                uploaded_by=user_id,
                uploader_role=uploader_role,
                is_public=bool(doc.is_public) if uploader_role != 'citizen' else True,
            )
        )


def create_submission(db, user, data, assisted=False):
    if not db.get(Department, data.department_id):
        raise HTTPException(422, 'Unknown department')
    if assisted and data.department_id != user.department_id:
        raise HTTPException(403, 'Select your assigned department')
    timestamp = now()
    while True:
        file_id = f'GOV-{datetime.now(timezone.utc).year}-{secrets.randbelow(90000000) + 10000000}'
        if not db.get(File, file_id):
            break
    application = Application(citizen_ref='ASSISTED' if assisted else f'CIT-{user.id}')
    db.add(application)
    db.flush()
    f = File(
        id=file_id,
        title=data.title,
        application_id=application.id,
        department_id=data.department_id,
        stage='Submission',
        entered_at=timestamp,
        impact='Normal',
        status='Active',
    )
    db.add(f)
    db.flush()
    code = secrets.token_urlsafe(18) if assisted else None
    profile = profile_data(db, user) if not assisted else None
    s = Submission(
        file_id=f.id,
        citizen_id=None if assisted else user.id,
        submitted_by=user.id,
        kind=data.kind,
        channel='Clerk assisted' if assisted else 'Citizen portal',
        description=data.description,
        applicant_name=data.applicant_name if assisted else user.name,
        phone=data.phone if assisted else profile['phone'],
        receipt_hash=hashlib.sha256(code.encode()).hexdigest() if code else None,
    )
    db.add(s)
    db.add(Movement(file_id=f.id, to_stage='Submission', entered_at=timestamp, actor_id=user.id, note='Submission intake'))
    db.add(PublicUpdate(file_id=f.id, author_id=user.id, author_kind='System', text=f'{data.kind} received and registered for departmental review.'))
    if getattr(data, 'documents', None):
        _store_documents(db, f.id, data.documents, user.id, 'clerk' if assisted else 'citizen')
    db.flush()
    refresh(db, f)
    audit(db, user, 'ASSISTED_SUBMISSION' if assisted else 'CITIZEN_SUBMISSION', f.id, data.kind)
    return s, code


@router.post('/auth/citizen-register', status_code=201)
def register(data: CitizenRegister, db=Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, 'Email is already registered')
    user = User(name=data.name, email=email, password=hash_password(data.password), role='citizen', department_id=None)
    db.add(user)
    try:
        db.flush()
        db.add(CitizenProfile(user_id=user.id, phone=data.phone, locality=data.locality))
        audit(db, user, 'CITIZEN_REGISTERED', user.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Email is already registered')
    return {'ok': True}


@router.get('/citizen/profile')
def profile(user=Depends(roles('citizen')), db=Depends(get_db)):
    return profile_data(db, user)


@router.put('/citizen/profile')
def update_profile(data: ProfileInput, user=Depends(roles('citizen')), db=Depends(get_db)):
    p = db.get(CitizenProfile, user.id)
    if not p:
        p = CitizenProfile(user_id=user.id)
        db.add(p)
    user.name = data.name
    p.phone = data.phone
    p.locality = data.locality
    audit(db, user, 'PROFILE_UPDATED', user.id)
    db.commit()
    return profile_data(db, user)


@router.get('/citizen/submissions')
def submissions(user=Depends(roles('citizen')), db=Depends(get_db)):
    return [
        public_submission(db, s)
        for s in db.scalars(select(Submission).where(Submission.citizen_id == user.id).order_by(Submission.id.desc()))
    ]


@router.get('/citizen/submissions/{file_id}')
def submission(file_id: str, user=Depends(roles('citizen')), db=Depends(get_db)):
    return public_submission(db, owned(db, user, file_id))


@router.post('/citizen/submissions', status_code=201)
async def submit(data: SubmissionInput, request: Request, user=Depends(roles('citizen')), db=Depends(get_db)):
    s, _ = create_submission(db, user, data)
    db.commit()
    await request.app.state.broadcast()
    return public_submission(db, s)


@router.post('/citizen/submissions/{file_id}/documents', status_code=201)
async def citizen_upload_document(
    file_id: str,
    data: DocumentUploadInput,
    request: Request,
    user=Depends(roles('citizen')),
    db=Depends(get_db),
):
    owned(db, user, file_id)
    f = db.get(File, file_id)
    if f.status in ('Resolved', 'Rejected'):
        raise HTTPException(409, f'{f.status} submissions are read only')
    _store_documents(db, file_id, [data], user.id, 'citizen')
    db.add(PublicUpdate(file_id=file_id, author_id=user.id, author_kind='Citizen', text=f'Uploaded supporting document: {data.filename}'))
    db.flush()
    refresh(db, f)
    audit(db, user, 'DOCUMENT_UPLOADED', file_id, data.filename)
    db.commit()
    await request.app.state.broadcast()
    return {'ok': True}


@router.post('/staff/assisted-submissions', status_code=201)
async def assisted(data: AssistedInput, request: Request, user=Depends(roles('clerk')), db=Depends(get_db)):
    s, code = create_submission(db, user, data, assisted=True)
    db.commit()
    await request.app.state.broadcast()
    return {**public_submission(db, s), 'access_code': code}


def receipt_submission(db, data):
    s = db.scalar(select(Submission).where(Submission.file_id == data.file_id))
    digest = hashlib.sha256(data.access_code.encode()).hexdigest()
    if not s or not s.receipt_hash or not secrets.compare_digest(s.receipt_hash, digest):
        raise HTTPException(404, 'Tracking number or access code is incorrect')
    return s


@router.post('/track')
def track(data: ReceiptInput, db=Depends(get_db)):
    return public_submission(db, receipt_submission(db, data), include_private=False)


@router.post('/citizen/claim')
async def claim(data: ReceiptInput, request: Request, user=Depends(roles('citizen')), db=Depends(get_db)):
    s = receipt_submission(db, data)
    changed = db.execute(
        update(Submission).where(Submission.id == s.id, Submission.citizen_id == None).values(citizen_id=user.id, receipt_hash=None)
    )
    if changed.rowcount != 1:
        raise HTTPException(409, 'This submission is already linked to an account')
    audit(db, user, 'ASSISTED_SUBMISSION_CLAIMED', s.file_id)
    db.commit()
    await request.app.state.broadcast()
    return {'ok': True}


@router.post('/staff/submissions/{file_id}/updates')
async def staff_update(file_id: str, data: PublicMessage, request: Request, user=Depends(roles('clerk', 'officer')), db=Depends(get_db)):
    staff_submission(db, user, file_id)
    db.add(PublicUpdate(file_id=file_id, author_id=user.id, author_kind='Department', text=data.text))
    audit(db, user, 'PUBLIC_UPDATE', file_id)
    db.commit()
    await request.app.state.broadcast()
    return {'ok': True}


@router.post('/citizen/submissions/{file_id}/messages')
async def citizen_message(file_id: str, data: PublicMessage, request: Request, user=Depends(roles('citizen')), db=Depends(get_db)):
    owned(db, user, file_id)
    f = db.get(File, file_id)
    if f.status in ('Resolved', 'Rejected'):
        raise HTTPException(409, f'{f.status} submissions are read only')
    db.add(PublicUpdate(file_id=file_id, author_id=user.id, author_kind='Citizen', text=data.text))
    db.flush()
    refresh(db, f)
    audit(db, user, 'CITIZEN_MESSAGE', file_id)
    db.commit()
    await request.app.state.broadcast()
    return {'ok': True}
