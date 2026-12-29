-- One ZIP can feed several patterns after a split, and a merged set has several ZIPs, so the
-- ZIPs leave the patterns table. Every file remembers the ZIP it came in.
CREATE TABLE pattern_zips (
  id          INTEGER PRIMARY KEY,
  pattern_id  INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  name        TEXT NOT NULL,
  size_bytes  INTEGER NOT NULL,
  sha256      TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  UNIQUE (pattern_id, sha256),
  UNIQUE (pattern_id, name)
) STRICT;

CREATE INDEX pattern_zips_by_sha256 ON pattern_zips(sha256);

INSERT INTO pattern_zips (pattern_id, name, size_bytes, sha256, uploaded_at)
  SELECT id, zip_name, zip_size_bytes, zip_sha256, created_at FROM patterns ORDER BY id;

ALTER TABLE files ADD COLUMN zip_sha256 TEXT;

UPDATE files SET zip_sha256 = (SELECT zip_sha256 FROM patterns WHERE patterns.id = files.pattern_id);

-- SQLite cannot drop a UNIQUE column or change a CHECK in place, so the table is rebuilt.
CREATE TABLE patterns_new (
  id                      INTEGER PRIMARY KEY AUTOINCREMENT,
  title                   TEXT NOT NULL,
  status                  TEXT NOT NULL CHECK (status IN ('to_review', 'saved')),
  category_id             INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  notes                   TEXT NOT NULL DEFAULT '',
  cover_image_id          INTEGER,
  folder_name             TEXT NOT NULL UNIQUE,
  title_suggestion        TEXT NOT NULL,
  title_suggestion_source TEXT NOT NULL
    CHECK (title_suggestion_source IN ('pdf_heading', 'folder_name', 'zip_name', 'design_name')),
  title_suggestion_detail TEXT NOT NULL,
  -- Whether someone decided how the motifs belong together, so the app does not ask again.
  kept_as_set             INTEGER NOT NULL DEFAULT 0 CHECK (kept_as_set IN (0, 1)),
  ai_state                TEXT,
  created_at              TEXT NOT NULL,
  updated_at              TEXT NOT NULL
) STRICT;

INSERT INTO patterns_new (id, title, status, category_id, notes, cover_image_id, folder_name,
    title_suggestion, title_suggestion_source, title_suggestion_detail, ai_state, created_at,
    updated_at)
  SELECT id, title, status, category_id, notes, cover_image_id, folder_name,
    title_suggestion, title_suggestion_source, title_suggestion_detail, ai_state, created_at,
    updated_at
  FROM patterns;

-- The new table continues the old numbering, because an id is never given out twice.
DELETE FROM sqlite_sequence WHERE name = 'patterns_new';
INSERT INTO sqlite_sequence (name, seq)
  SELECT 'patterns_new', seq FROM sqlite_sequence WHERE name = 'patterns';

DROP TABLE patterns;

ALTER TABLE patterns_new RENAME TO patterns;

CREATE INDEX patterns_by_category ON patterns(category_id);
