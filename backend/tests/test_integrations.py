from unittest.mock import AsyncMock, MagicMock, patch
from backend.tests.test_workflow import client, login


def test_pincode_lookup_live_and_offline_fallback(client):
    assert client.get('/api/integrations/pincode/123').status_code == 422

    # Offline fallback when external network fails
    with patch('backend.app.gov_integrations.httpx.AsyncClient.get', new=AsyncMock(side_effect=RuntimeError('offline'))):
        offline = client.get('/api/integrations/pincode/110001')
        assert offline.status_code == 200
        assert offline.json()['district'] == 'New Delhi'
        assert offline.json()['source'] == 'offline-cache'

    # Live response parsing when India Post API succeeds
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = [
        {
            'Status': 'Success',
            'PostOffice': [
                {'Name': 'Kavi Nagar', 'Block': 'Ghaziabad', 'District': 'Ghaziabad', 'State': 'Uttar Pradesh'}
            ],
        }
    ]
    with patch('backend.app.gov_integrations.httpx.AsyncClient.get', new=AsyncMock(return_value=mock_resp)):
        live = client.get('/api/integrations/pincode/201002')
        assert live.status_code == 200
        assert live.json()['district'] == 'Ghaziabad'
        assert live.json()['source'] == 'live:api.postalpincode.in'


def test_holidays_connectors_and_registry_check(client):
    assert client.get('/api/integrations/holidays').status_code == 401
    assert client.get('/api/integrations/status').status_code == 401

    login(client, 'citizen')
    assert client.get('/api/integrations/status').status_code == 403
    assert client.post('/api/files/GOV-2026-0001/registry-check').status_code == 403

    with patch('backend.app.gov_integrations.httpx.AsyncClient.get', new=AsyncMock(side_effect=RuntimeError('offline'))):
        hol = client.get('/api/integrations/holidays?year=2026&country=IN')
        assert hol.status_code == 200
        assert len(hol.json()['holidays']) >= 5
        assert hol.json()['source'] == 'offline-cache'

    login(client, 'officer')
    status = client.get('/api/integrations/status')
    assert status.status_code == 200
    assert len(status.json()) == 3

    reg = client.post('/api/files/GOV-2026-0001/registry-check')
    assert reg.status_code == 200
    data = reg.json()
    assert data['file_id'] == 'GOV-2026-0001'
    assert len(data['checks']) >= 2
    assert any('SD-2026-4418' in c['reference'] for c in data['checks'])
