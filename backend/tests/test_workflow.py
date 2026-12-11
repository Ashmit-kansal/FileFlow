import os,tempfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
os.environ['DATABASE_URL']='sqlite:///'+str(Path(tempfile.mkdtemp())/'test.db')
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db import Base,engine
from backend.app.intelligence import diagnose

@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c: yield c
def login(c,role):
    r=c.post('/api/auth/login',json={'email':role+'@fileflow.app','password':'FileFlow@123'})
    assert r.status_code==200
def payload(id='GOV-2026-9001',**kwargs):
    return {'id':id,'title':'Integration test case','department_id':1,'stage':'Verification','entered_at':(datetime.now(timezone.utc)-timedelta(hours=100)).isoformat(),'remark':'Missing documents applicant must submit certificate',**kwargs}
def test_auth_and_scope(client):
    assert client.get('/api/files').status_code==401
    assert client.post('/api/auth/login',json={'email':'officer@fileflow.app','password':'bad'}).status_code==401
    login(client,'officer')
    session_cookie=client.cookies.get('session')
    with TestClient(app,cookies={'session':session_cookie}) as restarted:
        assert restarted.get('/api/auth/me').status_code==200
    assert all(f['department_id']==1 for f in client.get('/api/files').json())
    assert client.get('/api/files/GOV-2026-0002').status_code==403
    assert client.get('/api/admin/users').status_code==403
    client.post('/api/auth/logout')
    assert client.get('/api/files').status_code==401
def test_end_to_end_alert_clear_and_audit(client):
    login(client,'clerk')
    with client.websocket_connect('/ws/alerts') as ws:
        assert ws.receive_json()['type']=='connected'
        r=client.post('/api/files',json=payload());assert r.status_code==201
        assert ws.receive_json()['type']=='refresh'
        assert r.json()['analysis']['status']=='Breached'
        assert r.json()['analysis']['delay_reason']=='missing_info'
        assert any(a['file_id']=='GOV-2026-9001' for a in client.get('/api/alerts').json())
        assert client.post('/api/files/GOV-2026-9001/actions',json={'action':'Escalate','note':'Please expedite'}).status_code==403
        login(client,'officer')
        assert client.post('/api/files/GOV-2026-9001/actions',json={'action':'Request information','note':'Request the missing certificate'}).status_code==200
        assert client.post('/api/files/GOV-2026-9001/move',json={'stage':'Department Review','note':'Documents verified by officer'}).status_code==200
        assert not any(a['file_id']=='GOV-2026-9001' for a in client.get('/api/alerts').json())
        detail=client.get('/api/files/GOV-2026-9001').json()
        assert len(detail['movements'])==2 and len(detail['actions'])==1
    login(client,'admin')
    assert any(a['action_type']=='OFFICER_ACTION' for a in client.get('/api/audit').json())
def test_validation_and_atomic_import(client):
    login(client,'clerk')
    assert client.post('/api/files',json=payload(id='bad')).status_code==422
    assert client.post('/api/files',json=payload(entered_at='2099-01-01T00:00:00Z')).status_code==422
    assert client.post('/api/files',json=payload(entered_at='2026-01-01T00:00:00')).status_code==422
    assert client.post('/api/files',json=payload(department_id=2)).status_code==403
    assert client.post('/api/import',json=[payload(),payload()]).status_code==409
    assert client.get('/api/files/GOV-2026-9001').status_code==404
    assert client.post('/api/files',json=payload()).status_code==201
    assert client.post('/api/files',json=payload()).status_code==409
    assert client.post('/api/files/GOV-2026-9001/move',json={'stage':'Resolution','note':'Skip workflow'}).status_code==422
def test_admin_rules_users_and_readonly_monitor(client):
    login(client,'admin')
    assert client.put('/api/admin/slas/1',json={'max_hours':10,'warning_hours':20}).status_code==422
    assert client.put('/api/admin/slas/1',json={'max_hours':200,'warning_hours':180}).status_code==200
    r=client.post('/api/admin/users',json={'name':'Test clerk','email':'test@example.test','password':'Password123!','role':'clerk','department_id':2});assert r.status_code==201
    assert client.patch('/api/admin/users/'+str(r.json()['id'])).json()['active']==False
    login(client,'monitor')
    assert len(client.get('/api/files').json())==30
    assert client.post('/api/files',json=payload()).status_code==403
    assert client.get('/api/reports.csv').status_code==200
def test_approval_requires_officer(client):
    login(client,'clerk')
    assert client.post('/api/files',json=payload(stage='Department Review')).status_code==201
    assert client.post('/api/files/GOV-2026-9001/move',json={'stage':'Officer Approval','note':'Ready for approval'}).status_code==403
    login(client,'officer')
    assert client.post('/api/files/GOV-2026-9001/move',json={'stage':'Officer Approval','note':'Reviewed and submitted'}).status_code==200
    assert client.post('/api/files/GOV-2026-9001/move',json={'stage':'Resolution','note':'Officer confirms resolution'}).status_code==200
    assert client.get('/api/files/GOV-2026-9001').json()['analysis']['priority_score']==0
    assert client.post('/api/files/GOV-2026-9001/actions',json={'action':'Escalate','note':'Already resolved'}).status_code==409
@pytest.mark.parametrize('text,expected',[
 ('Applicant has not provided required supporting documents','missing_info'),
 ('Pending clearance from Finance department','cross_dept_dependency'),
 ('Identity verification and scrutiny pending','verification_pending'),
 ('Awaiting officer signature for final approval','delayed_approval'),
 ('','unclassified'),('zqxwv 123','unclassified')])
def test_nlp(text,expected): assert diagnose(text)[0]==expected


def test_actor_attribution_and_single_handler_flag(client):
    login(client, 'clerk')
    assert client.post('/api/files', json=payload(id='GOV-2026-9101', stage='Submission')).status_code == 201
    assert client.post('/api/files', json=payload(id='GOV-2026-9102', stage='Submission')).status_code == 201
    # File 9102 has a clerk move first
    assert client.post('/api/files/GOV-2026-9102/move', json={'stage': 'Verification', 'note': 'Clerk checked'}).status_code == 200

    login(client, 'officer')
    for stg in ('Verification', 'Department Review', 'Officer Approval', 'Resolution'):
        assert client.post('/api/files/GOV-2026-9101/move', json={'stage': stg, 'note': f'Officer moved to {stg}'}).status_code == 200
    d1 = client.get('/api/files/GOV-2026-9101').json()
    assert d1['single_handler_completion'] is True
    assert d1['completed_by']['role'] == 'officer'
    assert d1['movements'][0]['actor_name'] and d1['movements'][0]['actor_role'] == 'officer'

    for stg in ('Department Review', 'Officer Approval', 'Resolution'):
        assert client.post('/api/files/GOV-2026-9102/move', json={'stage': stg, 'note': f'Officer moved to {stg}'}).status_code == 200
    d2 = client.get('/api/files/GOV-2026-9102').json()
    assert d2['single_handler_completion'] is False
    assert {h['role'] for h in d2['handlers']} == {'clerk', 'officer'}
