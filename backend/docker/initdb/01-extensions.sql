-- Runs once when the local database volume is first created.
-- Alembic migrations (day 6) will also create the extension, so staging and
-- production do not depend on this file.
CREATE EXTENSION IF NOT EXISTS vector;
