-- Which default category of `db/default_categories.py` a row is; NULL for the categories people
-- made themselves and for defaults they renamed. The name of a default follows the app language.
ALTER TABLE categories ADD COLUMN default_key TEXT;
CREATE UNIQUE INDEX categories_by_default_key ON categories(default_key);
