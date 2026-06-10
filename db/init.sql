CREATE TABLE IF NOT EXISTS feeds (
    id            SERIAL PRIMARY KEY,
    url           TEXT UNIQUE NOT NULL,
    name          TEXT,
    interval_secs INT DEFAULT 900,
    last_fetched  TIMESTAMPTZ,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inbox_items (
    id               SERIAL PRIMARY KEY,
    feed_id          INT REFERENCES feeds(id),
    guid             TEXT UNIQUE NOT NULL,
    title            TEXT,
    url              TEXT,
    published_at     TIMESTAMPTZ,
    raw_summary      TEXT,
    full_content     TEXT,
    status           TEXT DEFAULT 'pending',
    scrape_attempts  INT DEFAULT 0,
    scraped_at       TIMESTAMPTZ,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_inbox_items_status   ON inbox_items(status);
CREATE INDEX IF NOT EXISTS idx_inbox_items_feed_id  ON inbox_items(feed_id);
