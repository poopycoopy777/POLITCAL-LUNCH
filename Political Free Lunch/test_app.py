import pytest
from unittest.mock import patch
from app import app, init_db

@pytest.fixture
def client():
    app.config['TESTING'] = True
    # We should also maybe setup the DB context if needed, but app context is enough for the endpoint testing with mock
    with app.test_client() as client:
        with app.app_context():
            # init_db() # If required
            yield client

@patch('app.import_from_adb')
def test_api_import_adb_exception(mock_import_from_adb, client):
    mock_import_from_adb.side_effect = Exception("Simulated ADB error")
    response = client.post('/api/import/adb')
    assert response.status_code == 500
    json_data = response.get_json()
    assert json_data == {"error": "ADB error: Simulated ADB error"}
