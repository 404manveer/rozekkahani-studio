-- Short-lived private preview checkpoints; never Git or public artifacts.
CREATE TABLE IF NOT EXISTS morning_preview_manifests (cache_key TEXT PRIMARY KEY, generation TEXT NOT NULL, body TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS morning_preview_chunks (generation TEXT NOT NULL, name TEXT NOT NULL, idx INTEGER NOT NULL, data TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(generation,name,idx));
CREATE INDEX IF NOT EXISTS morning_preview_manifest_age ON morning_preview_manifests(created);
CREATE INDEX IF NOT EXISTS morning_preview_chunks_age ON morning_preview_chunks(created);
