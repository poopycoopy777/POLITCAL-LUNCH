import pytest
from app import app, init_db, get_db
import sqlite3
import os

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['DATABASE'] = ':memory:'

    with app.test_client() as client:
        with app.app_context():
            # Override get_db to use in-memory db
            db = sqlite3.connect(':memory:')
            db.row_factory = sqlite3.Row
            with open(os.path.join(app.root_path, 'schema.sql'), 'r') as f:
                db.executescript(f.read())

            # Monkeypatch get_db globally in app
            import app as my_app
            original_get_db = my_app.get_db
            my_app.get_db = lambda: db

            yield client

            my_app.get_db = original_get_db


def test_api_violations_empty(client):
    response = client.get('/api/violations')
    assert response.status_code == 200
    assert response.json == []

def test_api_violations_basic_conversation(client):
    import app as my_app
    db = my_app.get_db()

    # Insert a conversation
    db.execute("""
        INSERT INTO conversations (address, contact_name, is_political, first_msg_date_utc)
        VALUES ('+1234567890', 'Test Org', 1, '2023-01-01 12:00:00')
    """)

    # Insert messages for this conversation
    # 1. Incoming msg
    db.execute("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type, is_political)
        VALUES ('+1234567890', 'Test Org', 'Vote for me!', '2023-01-01 12:00:00', 'incoming', 1)
    """)

    # 2. Outgoing STOP
    db.execute("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type, is_political)
        VALUES ('+1234567890', 'Me', 'STOP', '2023-01-01 12:05:00', 'outgoing', 0)
    """)

    # 3. Incoming post-stop (violation)
    db.execute("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type, is_political)
        VALUES ('+1234567890', 'Test Org', 'Still vote for me!', '2023-01-02 12:00:00', 'incoming', 1)
    """)
    db.commit()

    response = client.get('/api/violations')
    assert response.status_code == 200

    data = response.json
    assert len(data) == 1

    convo = data[0]
    assert convo["address"] == "+1234567890"
    assert convo["contact_name"] == "Test Org"

    assert convo["first_incoming"] is not None
    assert convo["first_incoming"]["body"] == "Vote for me!"

    assert convo["stop_reply"] is not None
    assert convo["stop_reply"]["body"] == "STOP"

    assert len(convo["post_stop_messages"]) == 1
    assert convo["post_stop_messages"][0]["body"] == "Still vote for me!"

    assert len(convo["messages"]) == 3

def test_api_violations_sorting(client):
    import app as my_app
    db = my_app.get_db()

    # Convo 1: 1 violation
    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+111', 1, '2023-01-01')")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+111', 'msg', '2023-01-01', 'incoming', 1)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+111', 'STOP', '2023-01-02', 'outgoing', 0)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+111', 'viol1', '2023-01-03', 'incoming', 1)")

    # Convo 2: 2 violations
    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+222', 1, '2023-01-01')")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+222', 'msg', '2023-01-01', 'incoming', 1)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+222', 'STOP', '2023-01-02', 'outgoing', 0)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+222', 'viol1', '2023-01-03', 'incoming', 1)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+222', 'viol2', '2023-01-04', 'incoming', 1)")

    # Convo 3: 0 violations
    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+333', 1, '2023-01-01')")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+333', 'msg', '2023-01-01', 'incoming', 1)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+333', 'STOP', '2023-01-02', 'outgoing', 0)")
    db.commit()

    response = client.get('/api/violations')
    data = response.json

    assert len(data) == 3
    # Should be sorted by number of post-stop messages descending
    assert data[0]["address"] == "+222" # 2 violations
    assert data[1]["address"] == "+111" # 1 violation
    assert data[2]["address"] == "+333" # 0 violations

def test_api_violations_sender_name_extraction(client):
    import app as my_app
    db = my_app.get_db()

    # Name from body
    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+444', 1, '2023-01-01')")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+444', 'You successfully unsubscribed from texts from Team Awesome and will not receive more.', '2023-01-01', 'incoming', 1)")

    db.commit()

    response = client.get('/api/violations')
    data = response.json

    assert len(data) == 1
    assert data[0]["contact_name"] == "Team Awesome"

def test_api_violations_multiple_stops(client):
    import app as my_app
    db = my_app.get_db()

    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+555', 1, '2023-01-01')")
    # Incoming msg
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+555', 'msg1', '2023-01-01 10:00:00', 'incoming', 1)")
    # First stop
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+555', 'STOP', '2023-01-01 10:05:00', 'outgoing', 0)")
    # Post-stop message
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+555', 'viol1', '2023-01-01 10:10:00', 'incoming', 1)")
    # Second stop
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+555', 'STOP', '2023-01-01 10:15:00', 'outgoing', 0)")
    # Post-second-stop message
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+555', 'viol2', '2023-01-01 10:20:00', 'incoming', 1)")

    db.commit()

    response = client.get('/api/violations')
    data = response.json

    assert len(data) == 1
    # Check that post-stop includes everything after the FIRST stop, as per logic
    # stop_found = False, so it's only set to True on first stop.
    assert len(data[0]["post_stop_messages"]) == 3 # viol1, second STOP, viol2
    assert data[0]["post_stop_messages"][0]["body"] == "viol1"
    assert data[0]["post_stop_messages"][1]["body"] == "STOP"
    assert data[0]["post_stop_messages"][2]["body"] == "viol2"

def test_api_violations_no_stop(client):
    import app as my_app
    db = my_app.get_db()

    db.execute("INSERT INTO conversations (address, is_political, first_msg_date_utc) VALUES ('+666', 1, '2023-01-01')")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+666', 'msg1', '2023-01-01 10:00:00', 'incoming', 1)")
    db.execute("INSERT INTO messages (address, body, date_utc, msg_type, is_political) VALUES ('+666', 'msg2', '2023-01-01 10:10:00', 'incoming', 1)")

    db.commit()

    response = client.get('/api/violations')
    data = response.json

    assert len(data) == 1
    assert data[0]["stop_reply"] is None
    assert len(data[0]["post_stop_messages"]) == 0
