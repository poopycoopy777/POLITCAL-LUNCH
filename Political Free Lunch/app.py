import os
import sqlite3
import json
import webbrowser
import threading
from datetime import datetime, timezone
from flask import Flask, render_template, request, jsonify, g

from importer import import_sms_xml, import_from_adb
from classifier import classify_conversations, POLITICAL_KEYWORDS

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "messages.db")

app = Flask(__name__, template_folder=os.path.join(APP_DIR, "templates"),
            static_folder=os.path.join(APP_DIR, "static"))


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    with open(os.path.join(APP_DIR, "schema.sql")) as f:
        db.executescript(f.read())
    db.close()


# ── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/import/xml", methods=["POST"])
def api_import_xml():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    f = request.files["file"]
    tmp_path = os.path.join(APP_DIR, "tmp_import.xml")
    f.save(tmp_path)
    try:
        count = import_sms_xml(tmp_path, get_db())
        classify_conversations(get_db())
        return jsonify({"imported": count})
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.route("/api/import/adb", methods=["POST"])
def api_import_adb():
    try:
        count = import_from_adb(get_db())
    except Exception as e:
        return jsonify({"error": f"ADB error: {e}"}), 500
    if count < 0:
        return jsonify({"error": "ADB not found or no device connected. Check USB debugging is on."}), 500
    classify_conversations(get_db())
    return jsonify({"imported": count})


@app.route("/api/conversations")
def api_conversations():
    db = get_db()
    rows = db.execute("""
        SELECT * FROM conversations
        WHERE is_political = 1
        ORDER BY first_msg_date_utc ASC
    """).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/conversation/<address>")
def api_conversation(address):
    db = get_db()
    msgs = db.execute("""
        SELECT * FROM messages
        WHERE address = ?
        ORDER BY date_utc ASC
    """, (address,)).fetchall()
    return jsonify([dict(m) for m in msgs])


@app.route("/api/violations")
def api_violations():
    """Return political conversations with all texts in 3 sections:
    1. First incoming text (date, time, name, number)
    2. STOP reply (date, time) — if you sent one
    3. Every text after your STOP (date, time, name, number)
    """
    db = get_db()
    convos = db.execute("""
        SELECT * FROM conversations
        WHERE is_political = 1
        ORDER BY first_msg_date_utc ASC
    """).fetchall()

    print(f"[DEBUG] Found {len(convos)} political conversations.")

    all_msgs = db.execute("""
        SELECT m.* FROM messages m
        JOIN conversations c ON m.address = c.address
        WHERE c.is_political = 1
        ORDER BY m.date_utc ASC
    """).fetchall()

    msgs_by_addr = {}
    for m in all_msgs:
        addr = m["address"]
        if addr not in msgs_by_addr:
            msgs_by_addr[addr] = []
        msgs_by_addr[addr].append(dict(m))

    results = []
    for c in convos:
        addr = c["address"]
        msgs = msgs_by_addr.get(addr, [])
        print(f"[DEBUG] Conversation {addr}: {len(msgs)} messages.")

        first_incoming = None
        stop_msg = None
        post_stop = []
        sender_name = ""

        stop_found = False
        for m in msgs:
            if not first_incoming and m["msg_type"] == "incoming":
                first_incoming = m
            if not stop_found and m["msg_type"] == "outgoing" and _is_stop(m["body"]):
                stop_msg = m
                stop_found = True
                continue
            if stop_found:
                post_stop.append(m)
            # Extract name from unsub messages
            if not sender_name and m["body"]:
                name = _extract_sender_name(m["body"])
                if name:
                    sender_name = name

        if not sender_name:
            sender_name = c["contact_name"] or addr

        results.append({
            "address": addr,
            "contact_name": sender_name,
            "first_incoming": first_incoming,
            "stop_reply": stop_msg,
            "post_stop_messages": post_stop,
            "messages": msgs
        })

    print(f"[DEBUG] Returning {len(results)} conversations to frontend.")
    # Sort: violations first (most post-stop texts at top), then rest
    results.sort(key=lambda r: len(r["post_stop_messages"]), reverse=True)
    return jsonify(results)


@app.route("/api/stats")
def api_stats():
    db = get_db()
    total = db.execute("SELECT COUNT(*) c FROM messages").fetchone()["c"]
    political = db.execute("SELECT COUNT(*) c FROM messages WHERE is_political = 1").fetchone()["c"]
    convos = db.execute("SELECT COUNT(*) c FROM conversations WHERE is_political = 1").fetchone()["c"]
    violations = db.execute("SELECT COUNT(*) c FROM conversations WHERE is_political = 1 AND violation_count > 0").fetchone()["c"]
    return jsonify({
        "total_messages": total,
        "political_messages": political,
        "political_conversations": convos,
        "violations": violations
    })


def _is_stop(body):
    if not body:
        return False
    cleaned = body.strip().lower()
    return cleaned in ("stop", "stop.", "stop!", "unsubscribe", "quit", "cancel", "end")


def _is_unsub_confirmation(body):
    if not body:
        return False
    lower = body.lower()
    unsub_phrases = [
        "unsubscribed", "opted out", "opt-out", "removed from",
        "no longer receive", "will not receive", "won't receive",
        "have been removed", "successfully unsubscribed",
        "you have been unsubscribed", "request has been accepted",
    ]
    return any(phrase in lower for phrase in unsub_phrases)


def _extract_sender_name(body):
    """Pull org name from 'unsubscribed from texts from X' or 'unsubscribed from X'."""
    if not body:
        return None
    import re
    # "unsubscribed from texts from NAME and will"
    m = re.search(r'unsubscribed from texts from (.+?)(?:\s+and will|\s+BID|\.|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # "unsubscribed from NAME BID"
    m = re.search(r'unsubscribed from (.+?)(?:\s+BID|\s+and will|\.|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    # "paid for by NAME"
    m = re.search(r'paid for by (.+?)(?:\.|,|\s*$)', body, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return None


if __name__ == "__main__":
    # Fresh DB every start so reclassification is always clean
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()
    print("Starting Political Free Lunch on http://localhost:5000")
    threading.Timer(1.0, lambda: webbrowser.open("http://localhost:5000")).start()
    from waitress import serve
    serve(app, host="0.0.0.0", port=5000)

@app.route("/api/reclassify", methods=["POST"])
def api_reclassify():
    db = get_db()
    from classifier import classify_conversations
    classify_conversations(db)
    return jsonify({"status": "reclassified"})
