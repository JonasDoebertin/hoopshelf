ALTER TABLE jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;

UPDATE jobs SET attempts = 1 WHERE state = 'running';

CREATE TABLE images_new (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  pattern_id INTEGER NOT NULL REFERENCES patterns(id) ON DELETE CASCADE,
  kind       TEXT NOT NULL CHECK (kind IN ('photo', 'stitch')),
  file_id    INTEGER REFERENCES files(id) ON DELETE CASCADE,
  design_id  INTEGER REFERENCES designs(id) ON DELETE CASCADE,
  version    INTEGER NOT NULL DEFAULT 1,
  CHECK ((kind = 'photo') = (file_id IS NOT NULL)),
  CHECK ((kind = 'stitch') = (design_id IS NOT NULL))
) STRICT;

INSERT INTO images_new (id, pattern_id, kind, file_id, design_id, version)
  SELECT id, pattern_id, kind, file_id, design_id, version FROM images;

DROP TABLE images;

ALTER TABLE images_new RENAME TO images;
