-- The latest report of each repository (docs/adr/0052-the-receiver-and-the-report-app.md). Migrations only add.
CREATE TABLE reports (
  repository_id INTEGER PRIMARY KEY, -- GitHub's id
  run_id        INTEGER NOT NULL,
  run_attempt   INTEGER NOT NULL,
  received_at   INTEGER NOT NULL,    -- the receiver's clock, milliseconds
  report        TEXT NOT NULL        -- report.json, checked against the schema
) STRICT;
