-- Whether other designs of the ZIP went to other patterns in a split. The photos, instructions
-- and names in such a ZIP describe those designs too, so the AI service does not get them.
ALTER TABLE pattern_zips ADD COLUMN is_partial INTEGER NOT NULL DEFAULT 0
  CHECK (is_partial IN (0, 1));

UPDATE pattern_zips SET is_partial = 1
  WHERE sha256 IN (SELECT sha256 FROM pattern_zips GROUP BY sha256 HAVING COUNT(*) > 1);
