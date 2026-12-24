-- The picture of the first page of a PDF: which version of the drawing made it or gave up on
-- it (0: not tried yet), and its size, which stays NULL when the page cannot be drawn.
ALTER TABLE files ADD COLUMN page_drawing_version INTEGER NOT NULL DEFAULT 0;
ALTER TABLE files ADD COLUMN page_preview_width_px INTEGER;
ALTER TABLE files ADD COLUMN page_preview_height_px INTEGER;
