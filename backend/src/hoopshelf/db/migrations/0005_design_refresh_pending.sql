ALTER TABLE designs ADD COLUMN refresh_pending INTEGER NOT NULL DEFAULT 0
  CHECK (refresh_pending IN (0, 1));

-- A stitch image without a preview source is what a correction stopped between its two
-- transactions leaves; a design unreadable at ingest never had a stitch image.
UPDATE designs SET refresh_pending = 1
  WHERE preview_source_file_id IS NULL
    AND EXISTS (SELECT 1 FROM images WHERE images.design_id = designs.id AND images.kind = 'stitch');

CREATE INDEX designs_pending_refresh ON designs(id) WHERE refresh_pending = 1;
