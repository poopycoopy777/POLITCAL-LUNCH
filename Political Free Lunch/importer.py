"""SMS import from XML (SMS Backup & Restore app) and ADB."""
import os
import subprocess
import sqlite3
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import uuid

ADB_PATH = r"C:\Users\earla\AppData\Local\Android\Sdk\platform-tools\adb.exe"
if not os.path.exists(ADB_PATH):
    ADB_PATH = "adb"


def _normalize_address(addr):
    """Strip formatting from phone numbers for consistent grouping."""
    if not addr:
        return ""
    digits = "".join(c for c in addr if c.isdigit() or c == "+")
    if len(digits) >= 10 and not digits.startswith("+"):
        if len(digits) == 10:
            digits = "+1" + digits
        elif len(digits) == 11 and digits.startswith("1"):
            digits = "+" + digits
    return digits


def _epoch_ms_to_utc(epoch_ms):
    """Convert millisecond epoch timestamp to UTC ISO string."""
    try:
        ts = int(epoch_ms) / 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    except (ValueError, TypeError, OSError):
        return datetime.now(tz=timezone.utc).isoformat()


def import_sms_xml(filepath, db):
    """Import from SMS Backup & Restore XML format.

    Each <sms> element has attributes:
      address, body, date (epoch ms), type (1=received, 2=sent),
      contact_name, readable_date
    """
    tree = ET.parse(filepath)
    root = tree.getroot()

    batch_id = str(uuid.uuid4())[:8]
    count = 0
    cursor = db.cursor()

    rows = []
    for sms in root.iter("sms"):
        address = _normalize_address(sms.get("address", ""))
        body = sms.get("body", "")
        date_utc = _epoch_ms_to_utc(sms.get("date", "0"))
        sms_type = sms.get("type", "1")
        contact_name = sms.get("contact_name", "")

        msg_type = "incoming" if sms_type == "1" else "outgoing"

        rows.append((address, contact_name, body, date_utc, msg_type, batch_id))
        count += 1

    cursor.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type, import_batch)
        VALUES (?, ?, ?, ?, ?, ?)
    """, rows)

    db.commit()
    return count


def import_from_adb(db):
    """Pull SMS from connected Android device via ADB.

    Reads the SMS content provider and imports messages.
    Returns -1 if ADB is unavailable.
    """
    try:
        result = subprocess.run([ADB_PATH, "devices"], capture_output=True, text=True, timeout=5, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            return -1
        lines = result.stdout.strip().split("\n")
        devices = [l for l in lines[1:] if "device" in l and "unauthorized" not in l]
        if not devices:
            return -1
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return -1

    # Query the SMS content provider
    try:
        cmd = [
            ADB_PATH, "shell",
            "content", "query",
            "--uri", "content://sms",
            "--projection", "address:body:date:type:person"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            return -1
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return -1

    import re

    batch_id = str(uuid.uuid4())[:8]
    count = 0
    cursor = db.cursor()

    # Join multiline messages: lines not starting with "Row:" are continuations
    raw_lines = result.stdout.strip().split("\n")
    joined = []
    for line in raw_lines:
        if line.startswith("Row:"):
            joined.append(line)
        elif joined:
            joined[-1] += "\n" + line

    rows = []
    for line in joined:
        address = ""
        body = ""
        date_val = "0"
        sms_type = "1"

        m = re.search(r'address=([^,]+)', line)
        if m:
            address = m.group(1).strip()

        m = re.search(r'date=(\d+)', line)
        if m:
            date_val = m.group(1)
        m = re.search(r'type=(\d+)', line)
        if m:
            sms_type = m.group(1)

        # body is everything between "body=" and ", date=" (multiline safe)
        m = re.search(r'body=(.*?),\s*date=', line, re.DOTALL)
        if m:
            body = m.group(1).strip()

        address = _normalize_address(address)
        date_utc = _epoch_ms_to_utc(date_val)
        msg_type = "incoming" if sms_type == "1" else "outgoing"

        rows.append((address, "", body, date_utc, msg_type, batch_id))
        count += 1

    cursor.executemany("""
        INSERT INTO messages (address, contact_name, body, date_utc, msg_type, import_batch)
        VALUES (?, ?, ?, ?, ?, ?)
    """, rows)

    db.commit()
    return count
