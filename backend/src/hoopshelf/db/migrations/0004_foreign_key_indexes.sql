CREATE INDEX images_by_pattern ON images(pattern_id);
CREATE INDEX images_by_design ON images(design_id);
CREATE INDEX images_by_file ON images(file_id);
CREATE INDEX files_by_design ON files(design_id);
CREATE INDEX patterns_by_category ON patterns(category_id);
CREATE INDEX pattern_tags_by_tag ON pattern_tags(tag_id);
CREATE INDEX jobs_by_pattern ON jobs(pattern_id);
