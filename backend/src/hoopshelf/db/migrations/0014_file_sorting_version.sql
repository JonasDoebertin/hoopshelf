-- The version of the rules that sorted the files of a pattern into its designs. Patterns with
-- an older version are sorted again in the background after a start.
ALTER TABLE patterns ADD COLUMN file_sorting_version INTEGER NOT NULL DEFAULT 0;
