import os
import sqlite3
import pytest
from importer import import_sms_xml

@pytest.fixture
def temp_db():
    db = sqlite3.connect(':memory:')
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, 'r') as f:
        db.executescript(f.read())
    yield db
    db.close()

def test_import_sms_xml(temp_db, tmp_path):
    xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<smses count="1">
  <sms address="+1234567890" date="1672531200000" type="1" subject="null" body="Test message" toa="null" sc_toa="null" service_center="null" read="1" status="-1" locked="0" date_sent="0" sub_id="-1" readable_date="Jan 1, 2023 12:00:00 AM" contact_name="John Doe" />
</smses>
"""
    xml_file = tmp_path / "test.xml"
    xml_file.write_text(xml_content)

    count = import_sms_xml(str(xml_file), temp_db)
    assert count == 1

    cursor = temp_db.cursor()
    cursor.execute("SELECT address, body FROM messages")
    messages = cursor.fetchall()
    assert len(messages) == 1
    assert messages[0][0] == "+1234567890"
    assert messages[0][1] == "Test message"
