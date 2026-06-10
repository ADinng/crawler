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
    feed_id          INT NOT NULL REFERENCES feeds(id) ON DELETE CASCADE,
    guid             TEXT UNIQUE NOT NULL,
    title            TEXT,
    url              TEXT NOT NULL,
    published_at     TIMESTAMPTZ,
    raw_summary      TEXT,
    full_content     TEXT,
    status           TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'scraped', 'failed')),
    scrape_attempts  INT DEFAULT 0,
    scraped_at       TIMESTAMPTZ,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_inbox_items_status_created ON inbox_items(status, created_at);
CREATE INDEX IF NOT EXISTS idx_inbox_items_feed_id  ON inbox_items(feed_id);
