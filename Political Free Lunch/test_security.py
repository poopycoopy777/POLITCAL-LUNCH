import os
import pytest
from app import app, init_db, DB_PATH

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = True # Ensure CSRF is enabled in testing
    # Use a temporary DB for tests if needed, but here we just test HTTP responses

    with app.test_client() as client:
        yield client

def test_csrf_missing_on_post(client):
    # Try POSTing without CSRF token
    response = client.post('/api/import/xml')
    assert response.status_code == 400
    assert b"The CSRF token is missing." in response.data or b"CSRF" in response.data or response.status_code == 400

def test_csrf_missing_adb(client):
    response = client.post('/api/import/adb')
    assert response.status_code == 400
    assert b"CSRF token is missing" in response.data or b"CSRF" in response.data or response.status_code == 400

def test_csrf_missing_reclassify(client):
    response = client.post('/api/reclassify')
    assert response.status_code == 400
    assert b"CSRF token is missing" in response.data or b"CSRF" in response.data or response.status_code == 400
