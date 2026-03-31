"""Classify SMS conversations as political robo-texts."""

# High-confidence phrases (worth 3 points each) — these are strong political signals
POLITICAL_STRONG = [
    "paid for by", "authorized by",
    "actblue", "winred",
    "political action committee", "super pac",
    "for congress", "for senate", "for governor", "for president",
    "re-elect", "elect ", "vote for",
    "chip in", "pitch in", "donate to",
    "triple match", "double match", "match your donation",
    "sign the petition",
    "msg&data rates", "msg & data rates",
    "reply stop to", "txt stop", "text stop to",
    "unsubscribed from texts from",
    "campaign committee", "victory fund",
]

# Medium-confidence keywords (worth 1 point each)
POLITICAL_KEYWORDS = [
    "vote", "voter", "voting", "ballot", "election",
    "campaign", "candidate",
    "republican", "democrat", "gop", "dnc", "rnc",
    "trump", "biden",
    "donate", "donation", "contribution",
    "congress", "senator", "representative",
    "supreme court", "scotus",
    "pro-life", "pro-choice",
    "2nd amendment", "second amendment",
    "fundrais",
]

# Short codes commonly used by political campaigns
POLITICAL_SHORT_CODES = {
    "80810", "88022", "88802", "21333", "43367",
    "62262", "22422", "30330", "90999", "50457",
}


def _score_message(body):
    """Return a political score for a message body."""
    if not body:
        return 0
    lower = body.lower()
    score = 0
    for phrase in POLITICAL_STRONG:
        if phrase in lower:
            score += 3
    for kw in POLITICAL_KEYWORDS:
        if kw in lower:
            score += 1
    return score


def _score_conversation(messages):
    """Score a full conversation. Higher = more likely political."""
    total = 0
    for m in messages:
        total += _score_message(m["body"])
    return total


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


def classify_conversations(db):
    """Re-classify all conversations and update the conversations table."""
    cursor = db.cursor()

    # Get all unique addresses
    addresses = cursor.execute("SELECT DISTINCT address FROM messages").fetchall()

    for (addr,) in addresses:
        msgs = cursor.execute("""
            SELECT address, body, date_utc, msg_type
            FROM messages WHERE address = ?
            ORDER BY date_utc ASC
        """, (addr,)).fetchall()
        msgs = [dict(m) for m in msgs]

        if not msgs:
            continue

        score = _score_conversation(msgs)
        is_political = 1 if score >= 4 else 0

        # Mark messages
        cursor.execute("UPDATE messages SET is_political = ? WHERE address = ?",
                        (is_political, addr))

        # Find first/last dates
        first_date = msgs[0]["date_utc"]
        last_date = msgs[-1]["date_utc"]

        # Find contact name (first non-empty)
        contact_name = ""
        for m in msgs:
            name = cursor.execute(
                "SELECT contact_name FROM messages WHERE address = ? AND contact_name != '' LIMIT 1",
                (addr,)
            ).fetchone()
            if name:
                contact_name = name[0]
                break

        # Check for STOP reply — first incoming after STOP is confirmation, not a violation
        stop_sent = 0
        stop_date = None
        violation_count = 0
        stop_found = False
        confirmation_received = False

        for m in msgs:
            if not stop_found and m["msg_type"] == "outgoing":
                body = (m["body"] or "").strip().lower()
                if body in ("stop", "stop.", "stop!", "unsubscribe", "quit", "cancel", "end"):
                    stop_sent = 1
                    stop_date = m["date_utc"]
                    stop_found = True
                    continue
            if stop_found:
                # Any incoming communication after STOP is a potential violation
                if m["msg_type"] in ["incoming", "incoming_call", "missed_call", "voicemail", "rejected_call", "blocked_call"]:
                    if m["msg_type"] == "incoming":
                        if not confirmation_received:
                            confirmation_received = True
                            continue
                        if not _is_unsub_confirmation(m["body"]):
                            violation_count += 1
                    else:
                        # Call types are immediately counted as violations, they are not confirmations
                        violation_count += 1

        cursor.execute("""
            INSERT INTO conversations (address, contact_name, is_political, stop_sent,
                                       stop_date_utc, first_msg_date_utc, last_msg_date_utc, violation_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(address) DO UPDATE SET
                contact_name = excluded.contact_name,
                is_political = excluded.is_political,
                stop_sent = excluded.stop_sent,
                stop_date_utc = excluded.stop_date_utc,
                first_msg_date_utc = excluded.first_msg_date_utc,
                last_msg_date_utc = excluded.last_msg_date_utc,
                violation_count = excluded.violation_count
        """, (addr, contact_name, is_political, stop_sent, stop_date,
              first_date, last_date, violation_count))

    db.commit()
