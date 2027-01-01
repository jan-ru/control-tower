-- The requests per site and per Worker, and the emails about them (docs/adr/0054-traffic-counts-and-warnings.md).
CREATE TABLE traffic (
  day      TEXT NOT NULL,    -- UTC, 2027-01-31
  kind     TEXT NOT NULL CHECK (kind IN ('site', 'worker')),
  name     TEXT NOT NULL,    -- the host, or the Worker's name
  requests INTEGER NOT NULL,
  visits   INTEGER,          -- of a site only
  PRIMARY KEY (day, kind, name)
) STRICT;

CREATE TABLE traffic_reads (
  kind    TEXT PRIMARY KEY CHECK (kind IN ('site', 'worker')),
  since   INTEGER NOT NULL,  -- the first try, milliseconds
  read_at INTEGER            -- the last read that succeeded, milliseconds; NULL before the first
) STRICT;

CREATE TABLE traffic_notices (
  period  TEXT NOT NULL,     -- the day or month it is about; empty for the first email
  notice  TEXT NOT NULL,     -- '80', '50', 'unread' or 'on'
  sent_at INTEGER NOT NULL,  -- milliseconds
  PRIMARY KEY (period, notice)
) STRICT;
