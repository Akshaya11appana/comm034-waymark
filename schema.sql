CREATE TABLE IF NOT EXISTS draft (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, first_seen TEXT NOT NULL,
  bytes INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS term (
  draft_id TEXT REFERENCES draft, word TEXT, uses INTEGER, starts INTEGER,
  PRIMARY KEY (draft_id, word)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS length (
  draft_id TEXT REFERENCES draft, words INTEGER, occurrences INTEGER,
  PRIMARY KEY (draft_id, words)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS refresh (
  seq INTEGER PRIMARY KEY, utc TEXT, origin TEXT, added INTEGER,
  scanned INTEGER, total INTEGER, elapsed_ms INTEGER
);
