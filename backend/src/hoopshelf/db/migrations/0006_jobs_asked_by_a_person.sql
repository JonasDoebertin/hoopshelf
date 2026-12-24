ALTER TABLE jobs ADD COLUMN asked_by_person INTEGER NOT NULL DEFAULT 0
  CHECK (asked_by_person IN (0, 1));
