-- The title of the pattern the ZIP belonged to before a merge, so a set can be split back into
-- its patterns. Empty for a ZIP that was never merged and for one whose designs came from several
-- patterns.
ALTER TABLE pattern_zips ADD COLUMN title TEXT;
