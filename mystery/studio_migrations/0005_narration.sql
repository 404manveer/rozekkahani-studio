-- Private short-lived audio checkpoints. No story text, audio or secrets in Git.
CREATE TABLE IF NOT EXISTS narration_clips (key TEXT PRIMARY KEY, digest TEXT NOT NULL, size INTEGER NOT NULL, chunks INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS narration_chunks (key TEXT NOT NULL, idx INTEGER NOT NULL, data TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(key,idx));
CREATE INDEX IF NOT EXISTS narration_clips_age ON narration_clips(created);
CREATE INDEX IF NOT EXISTS narration_chunks_age ON narration_chunks(created);
