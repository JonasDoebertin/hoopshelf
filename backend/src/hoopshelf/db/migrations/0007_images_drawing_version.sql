-- Which version of the stitch drawing made the image; photos keep the default.
ALTER TABLE images ADD COLUMN drawing_version INTEGER NOT NULL DEFAULT 1;
