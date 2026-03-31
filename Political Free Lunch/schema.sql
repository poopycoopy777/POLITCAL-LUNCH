CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    contact_name TEXT,
    body TEXT,
    date_utc TEXT NOT NULL,
    msg_type TEXT NOT NULL CHECK(msg_type IN ('incoming', 'outgoing', 'incoming_call', 'outgoing_call', 'missed_call', 'voicemail', 'rejected_call', 'blocked_call')),
    is_political INTEGER DEFAULT 0,
    import_batch TEXT
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL UNIQUE,
    contact_name TEXT,
    is_political INTEGER DEFAULT 0,
    stop_sent INTEGER DEFAULT 0,
    stop_date_utc TEXT,
    first_msg_date_utc TEXT,
    last_msg_date_utc TEXT,
    violation_count INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_messages_address ON messages(address);
CREATE INDEX IF NOT EXISTS idx_messages_political ON messages(is_political);
CREATE INDEX IF NOT EXISTS idx_conversations_political ON conversations(is_political);
