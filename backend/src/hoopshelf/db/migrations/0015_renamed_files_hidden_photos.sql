-- A file someone renamed keeps its path in the ZIP, which tells copies of one file apart, but is
-- shown and downloaded under its new name. A file someone added has no `zip_sha256`.
ALTER TABLE files ADD COLUMN is_renamed INTEGER NOT NULL DEFAULT 0 CHECK (is_renamed IN (0, 1));

-- A photo of the original ZIP can be hidden: it stays in the library folder, but is neither shown
-- nor used as cover nor sent to the AI service.
ALTER TABLE images ADD COLUMN is_hidden INTEGER NOT NULL DEFAULT 0 CHECK (is_hidden IN (0, 1));
