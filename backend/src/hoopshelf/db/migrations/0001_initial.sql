CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
) STRICT;

CREATE TABLE sessions (
  token_hash   TEXT PRIMARY KEY,
  created_at   TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  expires_at   TEXT NOT NULL
) STRICT;

CREATE TABLE categories (
  id   INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE
) STRICT;

CREATE TABLE tags (
  id   INTEGER PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE
) STRICT;

CREATE TABLE patterns (
  id                      INTEGER PRIMARY KEY AUTOINCREMENT,
  title                   TEXT NOT NULL,
  status                  TEXT NOT NULL CHECK (status IN ('to_review', 'saved')),
  category_id             INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  notes                   TEXT NOT NULL DEFAULT '',
  cover_image_id          INTEGER,
  folder_name             TEXT NOT NULL UNIQUE,
  zip_name                TEXT NOT NULL,
  zip_size_bytes          INTEGER NOT NULL,
  zip_sha256              TEXT NOT NULL UNIQUE,
  title_suggestion        TEXT NOT NULL,
  title_suggestion_source TEXT NOT NULL CHECK (title_suggestion_source IN ('pdf_heading', 'zip_name')),
  title_suggestion_detail TEXT NOT NULL,
  ai_state                TEXT,
  created_at              TEXT NOT NULL,
  updated_at              TEXT NOT NULL
) STRICT;

CREATE TABLE pattern_tags (
  pattern_id INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  tag_id     INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
  PRIMARY KEY (pattern_id, tag_id)
) STRICT, WITHOUT ROWID;

CREATE TABLE designs (
  id                     INTEGER PRIMARY KEY,
  pattern_id             INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  name                   TEXT NOT NULL,
  comment                TEXT NOT NULL DEFAULT '',
  width_mm               REAL,
  height_mm              REAL,
  stitch_count           INTEGER,
  color_count            INTEGER,
  preview_source_file_id INTEGER
) STRICT;

CREATE TABLE files (
  id             INTEGER PRIMARY KEY,
  pattern_id     INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  design_id      INTEGER REFERENCES designs(id) ON DELETE SET NULL,
  kind           TEXT NOT NULL CHECK (kind IN ('embroidery', 'image', 'instruction', 'other')),
  format         TEXT,
  name           TEXT NOT NULL,
  original_path  TEXT NOT NULL,
  stored_path    TEXT NOT NULL,
  size_bytes     INTEGER NOT NULL,
  sha256         TEXT NOT NULL,
  extracted_text TEXT,
  heading        TEXT,
  page_count     INTEGER
) STRICT;

CREATE INDEX files_by_pattern ON files(pattern_id);
CREATE INDEX files_by_sha256 ON files(sha256);
CREATE INDEX designs_by_pattern ON designs(pattern_id);

CREATE TABLE images (
  id         INTEGER PRIMARY KEY,
  pattern_id INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('photo', 'stitch')),
  file_id    INTEGER REFERENCES files(id) ON DELETE CASCADE,
  design_id  INTEGER REFERENCES designs(id) ON DELETE CASCADE,
  version    INTEGER NOT NULL DEFAULT 1,
  CHECK ((kind = 'photo') = (file_id IS NOT NULL)),
  CHECK ((kind = 'stitch') = (design_id IS NOT NULL))
) STRICT;

CREATE TABLE jobs (
  id          TEXT PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('ingest', 'ai_suggest')),
  state       TEXT NOT NULL CHECK (state IN ('queued', 'running', 'done', 'failed')),
  filename    TEXT,
  size_bytes  INTEGER,
  zip_sha256  TEXT,
  steps       TEXT NOT NULL,
  pattern_id  INTEGER REFERENCES patterns(id) ON DELETE SET NULL,
  result      TEXT,
  error       TEXT,
  created_at  TEXT NOT NULL,
  started_at  TEXT,
  finished_at TEXT
) STRICT;

CREATE VIRTUAL TABLE pattern_search USING fts5(
  title, category, tags, design_names, notes, design_comments, pdf_text, docx_text,
  tokenize = "trigram remove_diacritics 1"
);
