import os
import tempfile
import pytest
import io
import json
import sqlite3
from app import app, init_db, DB_PATH

@pytest.fixture
def client():
    # Use a temporary file for the database
    db_fd, app.config['DATABASE'] = tempfile.mkstemp()
    app.config['TESTING'] = True

    with app.test_client() as client:
        with app.app_context():
            # Override DB_PATH to use the temp database
            global DB_PATH
            original_db_path = DB_PATH
            import app as app_module
            app_module.DB_PATH = app.config['DATABASE']

            # Initialize the database
            init_db()

        yield client

        # Cleanup
        app_module.DB_PATH = original_db_path

    os.close(db_fd)
    os.unlink(app.config['DATABASE'])

def test_api_import_xml_no_file(client):
    response = client.post('/api/import/xml')
    assert response.status_code == 400
    assert response.get_json() == {"error": "No file uploaded"}

def test_api_import_xml_success(client):
    xml_data = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="1">
  <sms protocol="0" address="+1234567890" date="1614556800000" type="1" subject="null" body="Please vote for our candidate!" toa="null" sc_toa="null" service_center="null" read="1" status="-1" locked="0" />
</smses>"""

    data = {
        'file': (io.BytesIO(xml_data.encode('utf-8')), 'test.xml')
    }

    response = client.post('/api/import/xml', data=data, content_type='multipart/form-data')
    assert response.status_code == 200
    assert response.get_json() == {"imported": 1}

def test_api_import_xml_db_state(client):
    xml_data = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="2">
  <sms protocol="0" address="+1234567890" date="1614556800000" type="1" subject="null" body="Please vote for our candidate!" contact_name="Candidate Bob" />
  <sms protocol="0" address="+1987654321" date="1614556810000" type="2" subject="null" body="Just saying hi" />
</smses>"""

    data = {
        'file': (io.BytesIO(xml_data.encode('utf-8')), 'test.xml')
    }

    client.post('/api/import/xml', data=data, content_type='multipart/form-data')

    # Verify database state using app's test context
    with app.app_context():
        import app as app_module
        db = app_module.get_db()

        # Check messages table
        messages = db.execute("SELECT * FROM messages ORDER BY date_utc ASC").fetchall()
        assert len(messages) == 2

        msg1, msg2 = messages
        assert msg1['address'] == "+1234567890"
        assert msg1['body'] == "Please vote for our candidate!"
        assert msg1['contact_name'] == "Candidate Bob"
        assert msg1['msg_type'] == "incoming"
        assert msg1['is_political'] == 1 # Has "vote"

        assert msg2['address'] == "+1987654321"
        assert msg2['body'] == "Just saying hi"
        assert msg2['msg_type'] == "outgoing"
        assert msg2['is_political'] == 0

        # Check conversations table (from classify_conversations)
        convos = db.execute("SELECT * FROM conversations").fetchall()
        assert len(convos) == 2

        convo1 = [c for c in convos if c['address'] == '+1234567890'][0]
        assert convo1['is_political'] == 1

        convo2 = [c for c in convos if c['address'] == '+1987654321'][0]
        assert convo2['is_political'] == 0
