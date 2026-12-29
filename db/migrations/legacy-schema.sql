-- Run once against an existing database from the previous version before starting
-- the new API. This leaves old text values untouched and lets new jobs omit them.
ALTER TABLE jobs ALTER COLUMN input_text DROP NOT NULL;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS input_location TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS input_file_name TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS input_content_type TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS output_content_type TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS error_message TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS processing_option TEXT;
