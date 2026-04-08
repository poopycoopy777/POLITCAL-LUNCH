import os
import tempfile
import sqlite3
import pytest
from datetime import datetime, timezone
from importer import import_sms_xml, _normalize_address, _epoch_ms_to_utc

@pytest.fixture
def db():
    """Create an in-memory SQLite database and initialize the schema."""
    # Use a file-based temporary database for better simulation of disk I/O,
    # but in-memory is usually fine for unit tests unless we're benchmarking.
    # The instructions say "Requires setting up an in-memory SQLite database".
    conn = sqlite3.connect(':memory:')

    # Initialize the schema
    with open(os.path.join(os.path.dirname(__file__), 'schema.sql'), 'r') as f:
        schema_sql = f.read()

    conn.executescript(schema_sql)
    yield conn
    conn.close()

@pytest.fixture
def sample_xml_file():
    """Create a temporary XML file with sample SMS data."""
    xml_content = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="2">
  <sms address="1234567890" date="1609459200000" type="1" body="Hello world" contact_name="John Doe" readable_date="Jan 1, 2021"/>
  <sms address="+19876543210" date="1609545600000" type="2" body="Reply message" contact_name="Jane" readable_date="Jan 2, 2021"/>
</smses>
"""
    fd, path = tempfile.mkstemp(suffix=".xml")
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(xml_content)
        yield path
    finally:
        os.remove(path)

@pytest.fixture
def empty_attributes_xml_file():
    """Create a temporary XML file with missing attributes to test defaults."""
    xml_content = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<smses count="1">
  <sms />
</smses>
"""
    fd, path = tempfile.mkstemp(suffix=".xml")
    try:
        with os.fdopen(fd, 'w') as f:
            f.write(xml_content)
        yield path
    finally:
        os.remove(path)

def test_import_sms_xml_valid(db, sample_xml_file):
    """Test importing a valid XML file."""
    count = import_sms_xml(sample_xml_file, db)

    assert count == 2

    cursor = db.cursor()
    cursor.execute("SELECT address, contact_name, body, date_utc, msg_type, import_batch FROM messages ORDER BY id")
    rows = cursor.fetchall()

    assert len(rows) == 2

    # First message: type=1 (incoming), address=1234567890 -> +11234567890
    assert rows[0][0] == "+11234567890"  # _normalize_address will format it
    assert rows[0][1] == "John Doe"
    assert rows[0][2] == "Hello world"
    assert rows[0][3] == _epoch_ms_to_utc("1609459200000")
    assert rows[0][4] == "incoming"
    assert rows[0][5] is not None  # import_batch should be generated

    # Second message: type=2 (outgoing), address=+19876543210 -> +19876543210
    assert rows[1][0] == "+19876543210"
    assert rows[1][1] == "Jane"
    assert rows[1][2] == "Reply message"
    assert rows[1][3] == _epoch_ms_to_utc("1609545600000")
    assert rows[1][4] == "outgoing"
    assert rows[1][5] == rows[0][5]  # Both should have same import batch

def test_import_sms_xml_empty_attributes(db, empty_attributes_xml_file):
    """Test importing an XML file where sms elements lack attributes."""
    count = import_sms_xml(empty_attributes_xml_file, db)

    assert count == 1

    cursor = db.cursor()
    cursor.execute("SELECT address, contact_name, body, date_utc, msg_type FROM messages")
    row = cursor.fetchone()

    assert row is not None
    assert row[0] == ""  # default address is ""
    assert row[1] == ""  # default contact_name is ""
    assert row[2] == ""  # default body is ""
    assert row[3] == _epoch_ms_to_utc("0")  # default date is "0"
    assert row[4] == "incoming"  # default type is "1" (incoming)
