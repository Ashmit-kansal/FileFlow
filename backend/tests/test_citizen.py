from backend.tests.test_workflow import client,login
from backend.app.db import Session,Base,engine
from backend.app.models import Submission,User,File
from backend.app.citizen import seed_citizen
from sqlalchemy import select

def registration(email='newcitizen@example.test',**extra):
    return {'name':'Test Citizen','email':email,'password':'TestPass123!','phone':'','locality':'Test locality',**extra}
def submit_data(**extra):
    return {'kind':'Complaint','title':'Road maintenance complaint','description':'Road surface repair and drainage inspection needed.','department_id':1,**extra}
def register_login(client,email='newcitizen@example.test'):
    assert client.post('/api/auth/citizen-register',json=registration(email)).status_code==201
    assert client.post('/api/auth/login',json={'email':email,'password':'TestPass123!'}).status_code==200

def test_registration_profile_and_no_privilege_escalation(client):
    assert client.post('/api/auth/citizen-register',json=registration(role='admin')).status_code==422
    assert client.post('/api/auth/citizen-register',json=registration(name='  ')).status_code==422
    register_login(client)
    assert client.get('/api/auth/me').json()['role']=='citizen'
    assert client.post('/api/auth/citizen-register',json=registration()).status_code==409
    result=client.put('/api/citizen/profile',json={'name':'Updated Citizen','phone':'1234567890','locality':'North ward'})
    assert result.status_code==200 and result.json()['name']=='Updated Citizen'
    for path in ['/api/files','/api/files/GOV-2026-0001','/api/alerts','/api/admin/users','/api/admin/slas','/api/audit','/api/reports.csv']:
        assert client.get(path).status_code==403,path
    assert client.post('/api/staff/assisted-submissions',json=submit_data(applicant_name='Someone')).status_code==403
    assert client.post('/api/files/GOV-2026-0001/move',json={'stage':'Verification','note':'Cannot do this'}).status_code==403

def test_citizen_submission_staff_workflow_and_safe_projection(client):
    login(client,'citizen')
    with client.websocket_connect('/ws/alerts') as ws:
        assert ws.receive_json()['type']=='connected'
        r=client.post('/api/citizen/submissions',json=submit_data());assert r.status_code==201
        assert ws.receive_json()['type']=='refresh'
    file_id=r.json()['file_id']
    assert r.json()['stage']=='Submission'
    login(client,'clerk')
    assert file_id in [f['id'] for f in client.get('/api/files').json()]
    detail=client.get('/api/files/'+file_id).json()
    assert detail['submission']['kind']=='Complaint' and detail['submission_channel']=='Citizen portal'
    assert client.post(f'/api/files/{file_id}/remarks',json={'text':'PRIVATE INTERNAL NOTE'}).status_code==200
    assert client.post(f'/api/staff/submissions/{file_id}/updates',json={'text':'Please clarify the location of the issue.'}).status_code==200
    assert client.post(f'/api/files/{file_id}/move',json={'stage':'Verification','note':'Internal verification begins'}).status_code==200
    login(client,'citizen')
    response=client.get('/api/citizen/submissions/'+file_id)
    assert response.json()['stage']=='Verification'
    assert 'Please clarify' in response.text
    assert 'PRIVATE INTERNAL' not in response.text and 'Internal verification' not in response.text
    for key in ['analysis','priority_score','remarks','actions','receipt_hash']: assert key not in response.json()
    assert client.post(f'/api/citizen/submissions/{file_id}/messages',json={'text':'This is near the central community hall.'}).status_code==200
    login(client,'officer')
    assert 'central community hall' in client.get('/api/files/'+file_id).text

def test_citizens_cannot_access_each_others_records(client):
    login(client,'citizen'); file_id=client.post('/api/citizen/submissions',json=submit_data(kind='Application')).json()['file_id']
    register_login(client)
    assert client.get('/api/citizen/submissions').json()==[]
    assert client.get('/api/citizen/submissions/'+file_id).status_code==404
    assert client.post(f'/api/citizen/submissions/{file_id}/messages',json={'text':'Not my submission'}).status_code==404
    assert client.post('/api/citizen/submissions',json=submit_data(citizen_id=5)).status_code==422
    assert client.post('/api/citizen/submissions',json=submit_data(stage='Resolution')).status_code==422

def test_clerk_assistance_receipt_tracking_and_claim(client):
    login(client,'clerk')
    result=client.post('/api/staff/assisted-submissions',json=submit_data(applicant_name='Walk In Citizen',phone='1234567890'))
    assert result.status_code==201
    record=result.json(); credentials={'file_id':record['file_id'],'access_code':record['access_code']}
    with Session() as db:
        submission=db.scalar(select(Submission).where(Submission.file_id==record['file_id']))
        assert submission.citizen_id is None and submission.receipt_hash!=record['access_code']
    client.post('/api/auth/logout')
    tracked=client.post('/api/track',json=credentials)
    assert tracked.status_code==200 and tracked.json()['kind']=='Complaint'
    for key in ['applicant_name','phone','description','analysis','citizen_id']: assert key not in tracked.json()
    assert client.post('/api/track',json={**credentials,'access_code':'incorrect-access-code'}).status_code==404
    register_login(client)
    assert client.post('/api/citizen/claim',json=credentials).status_code==200
    assert client.get('/api/citizen/submissions').json()[0]['file_id']==record['file_id']
    assert client.post('/api/track',json=credentials).status_code==404
    assert client.post('/api/citizen/claim',json=credentials).status_code==404

def test_department_validation_and_staff_public_update_scope(client):
    login(client,'citizen')
    assert client.post('/api/citizen/submissions',json=submit_data(department_id=999)).status_code==422
    assert client.post('/api/citizen/submissions',json=submit_data(description='  ')).status_code==422
    file_id=client.post('/api/citizen/submissions',json=submit_data(department_id=2)).json()['file_id']
    login(client,'clerk')
    assert client.post('/api/staff/assisted-submissions',json=submit_data(applicant_name='Walk in',department_id=2)).status_code==403
    assert client.post(f'/api/staff/submissions/{file_id}/updates',json={'text':'Wrong department'}).status_code==403
    login(client,'monitor')
    assert client.post(f'/api/staff/submissions/{file_id}/updates',json={'text':'Read only role'}).status_code==403

def test_existing_database_upgrade_is_additive_and_idempotent(client):
    with Session() as db:
        count=len(list(db.scalars(select(File))))
        citizen=db.scalar(select(User).where(User.email=='citizen@fileflow.app'))
        existing_id=citizen.id
        Base.metadata.create_all(engine);seed_citizen(db);seed_citizen(db)
        assert len(list(db.scalars(select(File))))==count
        assert db.scalar(select(User).where(User.email=='citizen@fileflow.app')).id==existing_id

def test_application_resolution_and_citizen_read_only_afterwards(client):
    login(client,'citizen');file_id=client.post('/api/citizen/submissions',json=submit_data(kind='Application')).json()['file_id']
    login(client,'officer')
    for stage in ['Verification','Department Review','Officer Approval','Resolution']:
        assert client.post(f'/api/files/{file_id}/move',json={'stage':stage,'note':'Officer explicitly confirms movement'}).status_code==200
    login(client,'citizen')
    assert client.get('/api/citizen/submissions/'+file_id).json()['status']=='Resolved'
    assert client.post(f'/api/citizen/submissions/{file_id}/messages',json={'text':'Should be read only'}).status_code==409
