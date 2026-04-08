import sqlite3
import tempfile
import os
import pytest
from classifier import classify_conversations

@pytest.fixture
def db():
    # Create a temporary file-based database
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    # Read and apply schema
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r") as f:
        schema = f.read()
    conn.executescript(schema)
    conn.commit()

    yield conn

    # Cleanup
    conn.close()
    try:
        os.remove(path)
    except OSError:
        pass

def test_classify_conversations_empty(db):
    # Should run without error when db has no messages
    classify_conversations(db)

    # Conversations table should be empty
    cursor = db.cursor()
    count = cursor.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
    assert count == 0

def test_classify_conversations_non_political(db):
    cursor = db.cursor()
    addr = "+15551234567"

    # Insert some normal messages
    messages = [
        (addr, "John Doe", "Hey, are we still on for lunch?", "2023-01-01T12:00:00Z", "incoming"),
        (addr, "John Doe", "Yes, see you at 12:30", "2023-01-01T12:05:00Z", "outgoing"),
    ]
    cursor.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES (?, ?, ?, ?, ?)
    """, messages)
    db.commit()

    classify_conversations(db)

    # Check conversation
    conv = cursor.execute("SELECT * FROM conversations WHERE address = ?", (addr,)).fetchone()
    assert conv is not None
    assert conv["is_political"] == 0
    assert conv["violation_count"] == 0
    assert conv["stop_sent"] == 0
    assert conv["contact_name"] == "John Doe"

def test_classify_conversations_political(db):
    cursor = db.cursor()
    addr = "+15559876543"

    # Insert political messages (score >= 4 needed)
    # "vote for" = 3 pts, "election" = 1 pt -> Total 4 pts
    messages = [
        (addr, "Campaign", "Please vote for John Smith in the upcoming election!", "2023-01-02T10:00:00Z", "incoming"),
    ]
    cursor.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES (?, ?, ?, ?, ?)
    """, messages)
    db.commit()

    classify_conversations(db)

    # Check conversation
    conv = cursor.execute("SELECT * FROM conversations WHERE address = ?", (addr,)).fetchone()
    assert conv is not None
    assert conv["is_political"] == 1

def test_classify_conversations_stop_and_violations(db):
    cursor = db.cursor()
    addr = "+15550001111"

    messages = [
        # 1. Initial political message
        (addr, "PAC", "Donate to our super pac today!", "2023-01-03T10:00:00Z", "incoming"),
        # 2. User sends STOP
        (addr, "PAC", "STOP", "2023-01-03T10:05:00Z", "outgoing"),
        # 3. Confirmation (should NOT be a violation)
        (addr, "PAC", "You have been unsubscribed and will no longer receive messages.", "2023-01-03T10:06:00Z", "incoming"),
        # 4. Violation 1
        (addr, "PAC", "Wait, are you sure? Donate now!", "2023-01-04T10:00:00Z", "incoming"),
        # 5. Violation 2
        (addr, "PAC", "Last chance to pitch in!", "2023-01-05T10:00:00Z", "incoming"),
    ]
    cursor.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type)
        VALUES (?, ?, ?, ?, ?)
    """, messages)
    db.commit()

    classify_conversations(db)

    conv = cursor.execute("SELECT * FROM conversations WHERE address = ?", (addr,)).fetchone()
    assert conv is not None
    assert conv["is_political"] == 1
    assert conv["stop_sent"] == 1
    assert conv["stop_date_utc"] == "2023-01-03T10:05:00Z"
    assert conv["violation_count"] == 2
