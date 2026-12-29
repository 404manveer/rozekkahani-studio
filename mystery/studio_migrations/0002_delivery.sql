-- Messages for the owner wait here until Telegram has really accepted them.
CREATE TABLE IF NOT EXISTS outbox (id TEXT PRIMARY KEY, story_id TEXT NOT NULL DEFAULT '', body TEXT NOT NULL DEFAULT '', at INTEGER NOT NULL, sent INTEGER NOT NULL DEFAULT 0, tries INTEGER NOT NULL DEFAULT 0);
