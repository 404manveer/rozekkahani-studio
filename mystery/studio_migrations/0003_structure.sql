-- How a story is built (fixed words) and how it is told: to recognise old plots and to take turns.
ALTER TABLE stories ADD COLUMN build TEXT NOT NULL DEFAULT '';
ALTER TABLE stories ADD COLUMN form TEXT NOT NULL DEFAULT '';
