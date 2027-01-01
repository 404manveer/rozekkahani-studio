-- Genre isolation on the shared D1 schema; no new data or service.
CREATE INDEX IF NOT EXISTS research_refs_genre_status ON research_refs(genre,status);
CREATE INDEX IF NOT EXISTS research_uses_genre_at ON research_uses(genre,at);
CREATE INDEX IF NOT EXISTS research_notes_genre_kind_at ON research_notes(genre,kind,at);
CREATE INDEX IF NOT EXISTS research_episodes_genre ON research_episodes(genre,checked);
