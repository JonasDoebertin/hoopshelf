-- A title can come from the folder in the ZIP. SQLite cannot change a CHECK in place, so the
-- column is replaced by one that allows the third source.
ALTER TABLE patterns ADD COLUMN new_title_suggestion_source TEXT NOT NULL DEFAULT 'zip_name'
  CHECK (new_title_suggestion_source IN ('pdf_heading', 'folder_name', 'zip_name'));
UPDATE patterns SET new_title_suggestion_source = title_suggestion_source;
ALTER TABLE patterns DROP COLUMN title_suggestion_source;
ALTER TABLE patterns RENAME COLUMN new_title_suggestion_source TO title_suggestion_source;
