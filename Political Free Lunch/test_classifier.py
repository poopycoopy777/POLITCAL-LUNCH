import sqlite3
import pytest
import os
from classifier import classify_conversations

@pytest.fixture
def db():
    # Create an in-memory database
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row

    # Load schema
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r") as f:
        connection.executescript(f.read())

    yield connection
    connection.close()


def test_classify_conversations_empty(db):
    """Ensure it handles an empty database without errors."""
    classify_conversations(db)

    # Check that there are no conversations
    count = db.cursor().execute("SELECT count(*) FROM conversations").fetchone()[0]
    assert count == 0


def test_classify_conversations_non_political(db):
    """Test that regular messages are classified as is_political=0."""
    db.execute("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES ('+1234567890', 'Mom', 'Did you eat lunch?', '2023-01-01T12:00:00Z', 'incoming')
    """)
    db.commit()

    classify_conversations(db)

    msg = db.cursor().execute("SELECT is_political FROM messages WHERE address = '+1234567890'").fetchone()
    assert msg["is_political"] == 0

    conv = db.cursor().execute("SELECT is_political FROM conversations WHERE address = '+1234567890'").fetchone()
    assert conv["is_political"] == 0


def test_classify_conversations_political(db):
    """Test that messages with strong political signals mark conversations as political."""
    db.execute("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES ('+1987654321', '', 'Vote for Smith! Reply STOP to opt out', '2023-01-01T12:00:00Z', 'incoming')
    """)
    db.commit()

    classify_conversations(db)

    msg = db.cursor().execute("SELECT is_political FROM messages WHERE address = '+1987654321'").fetchone()
    assert msg["is_political"] == 1

    conv = db.cursor().execute("SELECT is_political FROM conversations WHERE address = '+1987654321'").fetchone()
    assert conv["is_political"] == 1


def test_classify_conversations_contact_name(db):
    """Test that contact_name is populated from the first non-empty value."""
    # First message has no contact name, second one does
    db.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES (?, ?, ?, ?, ?)
    """, [
        ('+1555555555', '', 'Hello', '2023-01-01T12:00:00Z', 'incoming'),
        ('+1555555555', 'Alice', 'Hello again', '2023-01-01T12:01:00Z', 'incoming')
    ])
    db.commit()

    classify_conversations(db)

    conv = db.cursor().execute("SELECT contact_name FROM conversations WHERE address = '+1555555555'").fetchone()
    assert conv["contact_name"] == 'Alice'


def test_classify_conversations_stop_and_violations(db):
    """Test the STOP flow and violation count calculation."""
    # 1. Incoming message
    # 2. Outgoing STOP
    # 3. Incoming confirmation
    # 4. Incoming violation
    # 5. Incoming violation
    db.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES (?, ?, ?, ?, ?)
    """, [
        ('+1000000000', 'Spammer', 'Buy our stuff', '2023-01-01T12:00:00Z', 'incoming'),
        ('+1000000000', 'Spammer', 'STOP', '2023-01-01T12:05:00Z', 'outgoing'),
        ('+1000000000', 'Spammer', 'You have been unsubscribed.', '2023-01-01T12:06:00Z', 'incoming'),
        ('+1000000000', 'Spammer', 'Wait buy more stuff', '2023-01-01T12:10:00Z', 'incoming'),
        ('+1000000000', 'Spammer', 'Please!', '2023-01-01T12:11:00Z', 'incoming')
    ])
    db.commit()

    classify_conversations(db)

    conv = db.cursor().execute("""
        SELECT stop_sent, stop_date_utc, violation_count
        FROM conversations
        WHERE address = '+1000000000'
    """).fetchone()

    assert conv["stop_sent"] == 1
    assert conv["stop_date_utc"] == '2023-01-01T12:05:00Z'
    assert conv["violation_count"] == 2
