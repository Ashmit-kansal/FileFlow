from unittest.mock import AsyncMock, patch
from backend.tests.test_workflow import client, login
from backend.app.ai_assistant import ai_config


def test_ai_endpoints_rbac_and_scoping(client):
    login(client, 'citizen')
    for method, path, body in [
        ('get', '/api/ai/status', None),
        ('post', '/api/ai/triage', None),
        ('post', '/api/files/GOV-2026-0001/ai-brief', None),
        ('post', '/api/files/GOV-2026-0001/ai-draft-reply', None),
        ('post', '/api/files/GOV-2026-0001/ai-ask', {'question': 'Why is this delayed?'}),
        ('get', '/api/admin/ai-config', None),
    ]:
        res = getattr(client, method)(path, json=body) if body else getattr(client, method)(path)
        assert res.status_code == 403, path

    login(client, 'officer')
    assert client.post('/api/files/GOV-2026-0002/ai-brief').status_code == 403
    assert client.get('/api/admin/ai-config').status_code == 403


def test_ai_brief_ask_draft_and_triage_local_hybrid(client):
    ai_config.provider = 'local'
    login(client, 'officer')

    status_res = client.get('/api/ai/status')
    assert status_res.status_code == 200
    assert status_res.json()['active_backend'] == 'local'

    brief = client.post('/api/files/GOV-2026-0001/ai-brief')
    assert brief.status_code == 200
    data = brief.json()
    assert data['provider'] == 'local'
    assert data['summary'] and data['next_step'] and data['draft_citizen_update']
    assert len(data['documents']) >= 1

    ask = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'Why is this file stuck?'})
    assert ask.status_code == 200
    assert 'GOV-2026-0001' in ask.json()['answer']

    draft = client.post('/api/files/GOV-2026-0001/ai-draft-reply')
    assert draft.status_code == 200
    assert 'GOV-2026-0001' in draft.json()['draft']

    triage = client.post('/api/ai/triage')
    assert triage.status_code == 200
    triage_data = triage.json()
    assert triage_data['headline'] and len(triage_data['top_cases']) <= 3
    assert isinstance(triage_data['clusters'], list) and len(triage_data['clusters']) >= 1
    assert isinstance(triage_data['stage_hotspots'], list) and len(triage_data['stage_hotspots']) >= 1
    assert isinstance(triage_data['blockers'], list)
    assert triage_data['recommended_focus']


def test_admin_ai_config_and_llm_fallback(client):
    original_provider = ai_config.provider
    original_key = ai_config.gemini_api_key
    try:
        login(client, 'admin')
        assert client.put('/api/admin/ai-config', json={'provider': 'ollama', 'ollama_base_url': 'ftp://bad'}).status_code == 422

        updated = client.put('/api/admin/ai-config', json={
            'provider': 'gemini',
            'gemini_api_key': 'secret-test-key',
            'gemini_model': 'gemini-2.5-flash',
        })
        assert updated.status_code == 200
        cfg = updated.json()
        assert cfg['active_backend'] == 'gemini'
        assert cfg['has_gemini_key'] is True
        assert 'secret-test-key' not in updated.text

        audit_text = client.get('/api/audit').text
        assert 'AI_CONFIG_UPDATED' in audit_text
        assert 'secret-test-key' not in audit_text

        login(client, 'officer')
        with patch('backend.app.ai_assistant.httpx.AsyncClient.post', new=AsyncMock(side_effect=RuntimeError('network down'))):
            fallback_res = client.post('/api/files/GOV-2026-0001/ai-brief')
            assert fallback_res.status_code == 200
            assert fallback_res.json()['provider'] == 'local'
            assert 'fallback_notice' in fallback_res.json()
    finally:
        ai_config.provider = original_provider
        ai_config.gemini_api_key = original_key


def test_auto_mode_fails_over_from_gemini_to_openai(client):
    original_provider = ai_config.provider
    original_gemini = ai_config.gemini_api_key
    original_openai = ai_config.openai_api_key
    try:
        ai_config.provider = 'auto'
        ai_config.gemini_api_key = 'gemini-test-key'
        ai_config.openai_api_key = 'groq-test-key'
        login(client, 'officer')

        class _OkResp:
            def raise_for_status(self):
                return None

            def json(self):
                return {'choices': [{'message': {'content': 'Concise Groq failover answer.'}}]}

        calls = []

        async def fake_post(self, url, **kwargs):
            calls.append(url)
            if 'generativelanguage.googleapis.com' in url:
                raise RuntimeError('gemini 503')
            return _OkResp()

        with patch('backend.app.ai_assistant.httpx.AsyncClient.post', new=fake_post):
            res = client.post('/api/files/GOV-2026-0001/ai-ask', json={'question': 'Why is this delayed?'})
            assert res.status_code == 200
            assert res.json()['provider'] == 'openai'
            assert res.json()['answer'] == 'Concise Groq failover answer.'
            assert len(calls) == 2
    finally:
        ai_config.provider = original_provider
        ai_config.gemini_api_key = original_gemini
        ai_config.openai_api_key = original_openai
