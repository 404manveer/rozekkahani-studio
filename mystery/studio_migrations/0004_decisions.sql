-- A version can also be reached by another writer. Stamp the actual decision.
ALTER TABLE stories ADD COLUMN decision_id TEXT NOT NULL DEFAULT '';
-- Public handle for one publication attempt, independent of the private job token.
ALTER TABLE episodes ADD COLUMN attempt_id TEXT NOT NULL DEFAULT '';
UPDATE episodes SET attempt_id=lower(hex(randomblob(12))) WHERE status IN ('publishing','unclear');
