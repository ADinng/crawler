# Crawler Ingestion Layer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build two Docker microservices — `feed-fetcher` and `article-scraper` — that collect RSS feed items and full article content into a shared PostgreSQL database.

**Architecture:** `feed-fetcher` polls RSS feeds on a configurable schedule and writes raw items to PostgreSQL with `status = 'pending'`; `article-scraper` continuously picks up pending items and fetches full article content, updating status to `scraped` or `failed`. Services communicate only through the database on a shared Docker network (`crawler-net`).

**Tech Stack:** Python 3.12, feedparser 6, APScheduler 3, trafilatura 1.12, httpx 0.27, psycopg2-binary 2.9, PyYAML 6, PostgreSQL 16, Docker Compose v2

---

## File Map

```
crawler/
├── docker-compose.yml          # orchestrates all services
├── feeds.yaml                  # RSS feed list (mounted into feed-fetcher)
├── db/
│   └── init.sql                # creates feeds + inbox_items tables on first boot
├── feed-fetcher/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── config.py               # loads feeds.yaml
│   ├── db.py                   # PostgreSQL queries for feed-fetcher
│   ├── fetcher.py              # RSS polling and entry parsing
│   ├── main.py                 # scheduler entry point
│   └── tests/
│       ├── __init__.py
│       ├── test_config.py
│       ├── test_db.py
│       └── test_fetcher.py
└── article-scraper/
    ├── Dockerfile
    ├── requirements.txt
    ├── db.py                   # PostgreSQL queries for article-scraper
    ├── scraper.py              # HTTP fetch + content extraction
    ├── main.py                 # polling loop entry point
    └── tests/
        ├── __init__.py
        ├── test_db.py
        └── test_scraper.py
```

---

## Task 1: DB Schema

**Files:**
- Create: `db/init.sql`

- [ ] **Step 1: Write `db/init.sql`**

```sql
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
```

- [ ] **Step 2: Commit**

```bash
git add db/init.sql
git commit -m "feat: add PostgreSQL schema for feeds and inbox_items"
```

---

## Task 2: Docker Infrastructure

**Files:**
- Create: `docker-compose.yml`
- Create: `feeds.yaml`
- Create: `feed-fetcher/Dockerfile`
- Create: `feed-fetcher/requirements.txt`
- Create: `article-scraper/Dockerfile`
- Create: `article-scraper/requirements.txt`

- [ ] **Step 1: Write `docker-compose.yml`**

```yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: crawler
      POSTGRES_USER: crawler
      POSTGRES_PASSWORD: crawler
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql
    networks: [crawler-net]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U crawler"]
      interval: 5s
      timeout: 5s
      retries: 10

  feed-fetcher:
    build: ./feed-fetcher
    depends_on:
      postgres:
        condition: service_healthy
    volumes:
      - ./feeds.yaml:/app/feeds.yaml
    environment:
      DATABASE_URL: postgresql://crawler:crawler@postgres:5432/crawler
    networks: [crawler-net]
    restart: unless-stopped

  article-scraper:
    build: ./article-scraper
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql://crawler:crawler@postgres:5432/crawler
    networks: [crawler-net]
    restart: unless-stopped

networks:
  crawler-net:

volumes:
  pgdata:
```

- [ ] **Step 2: Write `feeds.yaml`**

```yaml
feeds:
  - url: https://feeds.feedburner.com/ThePragmaticEngineer
    name: The Pragmatic Engineer
    interval_secs: 900
  - url: https://martinfowler.com/feed.atom
    name: Martin Fowler
    interval_secs: 3600
```

- [ ] **Step 3: Write `feed-fetcher/Dockerfile`**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

- [ ] **Step 4: Write `feed-fetcher/requirements.txt`**

```
feedparser==6.0.11
apscheduler==3.10.4
psycopg2-binary==2.9.9
PyYAML==6.0.2
pytest==8.2.2
```

- [ ] **Step 5: Write `article-scraper/Dockerfile`**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2-dev libxslt-dev && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

- [ ] **Step 6: Write `article-scraper/requirements.txt`**

```
httpx==0.27.0
trafilatura==1.12.0
psycopg2-binary==2.9.9
pytest==8.2.2
```

- [ ] **Step 7: Create empty test `__init__.py` files**

```bash
touch feed-fetcher/tests/__init__.py article-scraper/tests/__init__.py
```

- [ ] **Step 8: Commit**

```bash
git add docker-compose.yml feeds.yaml feed-fetcher/ article-scraper/
git commit -m "feat: add Docker infrastructure and project scaffolding"
```

---

## Task 3: Feed Fetcher — Config Module

**Files:**
- Create: `feed-fetcher/config.py`
- Create: `feed-fetcher/tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

`feed-fetcher/tests/test_config.py`:
```python
import pytest
from config import load_feeds


def test_load_feeds_returns_list(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text(
        "feeds:\n"
        "  - url: https://example.com/rss\n"
        "    name: Example\n"
        "    interval_secs: 600\n"
    )
    result = load_feeds(str(f))
    assert len(result) == 1
    assert result[0]["url"] == "https://example.com/rss"
    assert result[0]["name"] == "Example"
    assert result[0]["interval_secs"] == 600


def test_load_feeds_interval_optional(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text("feeds:\n  - url: https://example.com/rss\n    name: Example\n")
    result = load_feeds(str(f))
    assert result[0].get("interval_secs") is None


def test_load_feeds_empty(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text("feeds: []\n")
    assert load_feeds(str(f)) == []
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd feed-fetcher && python -m pytest tests/test_config.py -v
```
Expected: `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 3: Write `feed-fetcher/config.py`**

```python
import yaml


def load_feeds(path="/app/feeds.yaml"):
    with open(path) as f:
        data = yaml.safe_load(f)
    return data.get("feeds", [])
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd feed-fetcher && python -m pytest tests/test_config.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add feed-fetcher/config.py feed-fetcher/tests/test_config.py
git commit -m "feat: add feed-fetcher config module"
```

---

## Task 4: Feed Fetcher — DB Module

**Files:**
- Create: `feed-fetcher/db.py`
- Create: `feed-fetcher/tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

`feed-fetcher/tests/test_db.py`:
```python
from unittest.mock import patch, MagicMock
import db


@patch("db.psycopg2.connect")
def test_upsert_feed_returns_id(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = (7,)

    result = db.upsert_feed("https://example.com/rss", "Example", 900)

    assert result == 7
    assert mock_cur.execute.called
    mock_conn.commit.assert_called_once()


@patch("db.psycopg2.connect")
def test_get_due_feeds_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [(1, "https://example.com/rss", "Example", 900)]

    result = db.get_due_feeds()

    assert result == [(1, "https://example.com/rss", "Example", 900)]
    mock_conn.commit.assert_called_once()


@patch("db.psycopg2.connect")
def test_insert_inbox_item_returns_id(mock_connect):
    from datetime import datetime, timezone
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = (42,)

    dt = datetime(2024, 1, 15, tzinfo=timezone.utc)
    result = db.insert_inbox_item(1, "guid-1", "Title", "https://example.com", dt, "summary")

    assert result == 42
    mock_conn.commit.assert_called_once()


@patch("db.psycopg2.connect")
def test_insert_inbox_item_returns_none_on_duplicate(mock_connect):
    from datetime import datetime, timezone
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = None  # ON CONFLICT DO NOTHING returns nothing

    dt = datetime(2024, 1, 15, tzinfo=timezone.utc)
    result = db.insert_inbox_item(1, "guid-existing", "Title", "https://example.com", dt, "")

    assert result is None


@patch("db.psycopg2.connect")
def test_update_feed_last_fetched(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.update_feed_last_fetched(1)

    assert mock_cur.execute.called
    mock_conn.commit.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd feed-fetcher && python -m pytest tests/test_db.py -v
```
Expected: `ModuleNotFoundError: No module named 'db'`

- [ ] **Step 3: Write `feed-fetcher/db.py`**

```python
import os
from contextlib import contextmanager

import psycopg2


@contextmanager
def _get_cursor():
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def upsert_feed(url, name, interval_secs):
    with _get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO feeds (url, name, interval_secs)
            VALUES (%s, %s, %s)
            ON CONFLICT (url) DO UPDATE
                SET name = EXCLUDED.name,
                    interval_secs = EXCLUDED.interval_secs
            RETURNING id
            """,
            (url, name, interval_secs),
        )
        return cur.fetchone()[0]


def get_due_feeds():
    with _get_cursor() as cur:
        cur.execute(
            """
            SELECT id, url, name, interval_secs FROM feeds
            WHERE last_fetched IS NULL
               OR last_fetched < now() - (interval_secs || ' seconds')::interval
            """
        )
        return cur.fetchall()


def insert_inbox_item(feed_id, guid, title, url, published_at, raw_summary):
    with _get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO inbox_items (feed_id, guid, title, url, published_at, raw_summary)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (guid) DO NOTHING
            RETURNING id
            """,
            (feed_id, guid, title, url, published_at, raw_summary),
        )
        row = cur.fetchone()
        return row[0] if row else None


def update_feed_last_fetched(feed_id):
    with _get_cursor() as cur:
        cur.execute("UPDATE feeds SET last_fetched = now() WHERE id = %s", (feed_id,))
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd feed-fetcher && python -m pytest tests/test_db.py -v
```
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add feed-fetcher/db.py feed-fetcher/tests/test_db.py
git commit -m "feat: add feed-fetcher DB module"
```

---

## Task 5: Feed Fetcher — Fetcher Module

**Files:**
- Create: `feed-fetcher/fetcher.py`
- Create: `feed-fetcher/tests/test_fetcher.py`

- [ ] **Step 1: Write the failing tests**

`feed-fetcher/tests/test_fetcher.py`:
```python
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from fetcher import parse_entry_guid, parse_entry_published, fetch_feed, run_fetch_cycle


def test_parse_entry_guid_uses_id():
    entry = {"id": "guid-123", "link": "https://example.com"}
    assert parse_entry_guid(entry) == "guid-123"


def test_parse_entry_guid_falls_back_to_link():
    entry = {"link": "https://example.com/article"}
    assert parse_entry_guid(entry) == "https://example.com/article"


def test_parse_entry_guid_returns_empty_when_neither():
    assert parse_entry_guid({}) == ""


def test_parse_entry_published_uses_published_parsed():
    entry = {"published_parsed": (2024, 1, 15, 10, 30, 0, 0, 0, 0)}
    result = parse_entry_published(entry)
    assert result == datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)


def test_parse_entry_published_falls_back_to_now():
    entry = {}
    result = parse_entry_published(entry)
    assert isinstance(result, datetime)
    assert result.tzinfo is not None


@patch("fetcher.update_feed_last_fetched")
@patch("fetcher.insert_inbox_item")
@patch("fetcher.feedparser.parse")
def test_fetch_feed_inserts_new_entries(mock_parse, mock_insert, mock_update):
    mock_insert.return_value = 1
    mock_parse.return_value = MagicMock(
        entries=[
            {
                "id": "guid-1",
                "title": "Article 1",
                "link": "https://example.com/1",
                "published_parsed": (2024, 1, 15, 0, 0, 0, 0, 0, 0),
                "summary": "A summary",
            }
        ]
    )

    count = fetch_feed(feed_id=1, url="https://example.com/rss")

    assert count == 1
    mock_insert.assert_called_once_with(
        1,
        "guid-1",
        "Article 1",
        "https://example.com/1",
        datetime(2024, 1, 15, tzinfo=timezone.utc),
        "A summary",
    )
    mock_update.assert_called_once_with(1)


@patch("fetcher.update_feed_last_fetched")
@patch("fetcher.insert_inbox_item")
@patch("fetcher.feedparser.parse")
def test_fetch_feed_skips_duplicates(mock_parse, mock_insert, mock_update):
    mock_insert.return_value = None  # already exists
    mock_parse.return_value = MagicMock(
        entries=[{"id": "guid-dup", "link": "https://example.com/dup", "summary": ""}]
    )

    count = fetch_feed(feed_id=1, url="https://example.com/rss")

    assert count == 0
    mock_update.assert_called_once_with(1)


@patch("fetcher.fetch_feed")
@patch("fetcher.get_due_feeds")
def test_run_fetch_cycle_processes_due_feeds(mock_due, mock_fetch):
    mock_due.return_value = [(1, "https://a.com/rss", "A", 900), (2, "https://b.com/rss", "B", 900)]
    mock_fetch.return_value = 3

    run_fetch_cycle()

    assert mock_fetch.call_count == 2
    mock_fetch.assert_any_call(feed_id=1, url="https://a.com/rss")
    mock_fetch.assert_any_call(feed_id=2, url="https://b.com/rss")


@patch("fetcher.fetch_feed")
@patch("fetcher.get_due_feeds")
def test_run_fetch_cycle_continues_on_error(mock_due, mock_fetch):
    mock_due.return_value = [(1, "https://bad.com/rss", "Bad", 900), (2, "https://ok.com/rss", "OK", 900)]
    mock_fetch.side_effect = [Exception("timeout"), 2]

    run_fetch_cycle()  # should not raise

    assert mock_fetch.call_count == 2
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd feed-fetcher && python -m pytest tests/test_fetcher.py -v
```
Expected: `ModuleNotFoundError: No module named 'fetcher'`

- [ ] **Step 3: Write `feed-fetcher/fetcher.py`**

```python
from datetime import datetime, timezone

import feedparser

from db import get_due_feeds, insert_inbox_item, update_feed_last_fetched


def parse_entry_guid(entry):
    return entry.get("id") or entry.get("link", "")


def parse_entry_published(entry):
    tp = entry.get("published_parsed")
    if tp:
        return datetime(*tp[:6], tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def fetch_feed(feed_id, url):
    parsed = feedparser.parse(url)
    count = 0
    for entry in parsed.entries:
        guid = parse_entry_guid(entry)
        if not guid:
            continue
        item_id = insert_inbox_item(
            feed_id,
            guid,
            entry.get("title", ""),
            entry.get("link", ""),
            parse_entry_published(entry),
            entry.get("summary", ""),
        )
        if item_id:
            count += 1
    update_feed_last_fetched(feed_id)
    return count


def run_fetch_cycle():
    for feed_id, url, name, _interval in get_due_feeds():
        try:
            count = fetch_feed(feed_id=feed_id, url=url)
            print(f"[{name}] {count} new items")
        except Exception as exc:
            print(f"[{name}] error: {exc}")
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd feed-fetcher && python -m pytest tests/test_fetcher.py -v
```
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git add feed-fetcher/fetcher.py feed-fetcher/tests/test_fetcher.py
git commit -m "feat: add feed-fetcher RSS parsing and fetch cycle"
```

---

## Task 6: Feed Fetcher — Main Entry Point

**Files:**
- Create: `feed-fetcher/main.py`

- [ ] **Step 1: Write `feed-fetcher/main.py`**

```python
import time

from apscheduler.schedulers.blocking import BlockingScheduler

from config import load_feeds
from db import upsert_feed
from fetcher import run_fetch_cycle


def seed_feeds():
    feeds = load_feeds()
    for feed in feeds:
        upsert_feed(feed["url"], feed.get("name", ""), feed.get("interval_secs", 900))
    print(f"Seeded {len(feeds)} feed(s)")


def main():
    seed_feeds()
    run_fetch_cycle()  # run once immediately on start

    scheduler = BlockingScheduler()
    scheduler.add_job(run_fetch_cycle, "interval", seconds=60)
    print("Feed fetcher started — polling every 60s")
    scheduler.start()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify it imports cleanly**

```bash
cd feed-fetcher && python -c "import main; print('OK')"
```
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add feed-fetcher/main.py
git commit -m "feat: add feed-fetcher scheduler entry point"
```

---

## Task 7: Article Scraper — DB Module

**Files:**
- Create: `article-scraper/db.py`
- Create: `article-scraper/tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

`article-scraper/tests/test_db.py`:
```python
from unittest.mock import patch, MagicMock

import db


@patch("db.psycopg2.connect")
def test_get_pending_items_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [(1, "https://example.com/1"), (2, "https://example.com/2")]

    result = db.get_pending_items(batch_size=10)

    assert result == [(1, "https://example.com/1"), (2, "https://example.com/2")]
    mock_conn.commit.assert_called_once()


@patch("db.psycopg2.connect")
def test_mark_scraped_updates_status(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_scraped(item_id=5, full_content="Full article text here.")

    mock_cur.execute.assert_called_once()
    args = mock_cur.execute.call_args[0]
    assert "scraped" in args[0]
    assert args[1][0] == "Full article text here."
    assert args[1][1] == 5
    mock_conn.commit.assert_called_once()


@patch("db.psycopg2.connect")
def test_mark_failed_increments_attempts(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_failed(item_id=3)

    mock_cur.execute.assert_called_once()
    args = mock_cur.execute.call_args[0]
    assert "scrape_attempts" in args[0]
    assert args[1] == (3,)
    mock_conn.commit.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd article-scraper && python -m pytest tests/test_db.py -v
```
Expected: `ModuleNotFoundError: No module named 'db'`

- [ ] **Step 3: Write `article-scraper/db.py`**

```python
import os
from contextlib import contextmanager

import psycopg2


@contextmanager
def _get_cursor():
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_pending_items(batch_size=10):
    with _get_cursor() as cur:
        cur.execute(
            """
            SELECT id, url FROM inbox_items
            WHERE status = 'pending' AND scrape_attempts < 3
            ORDER BY created_at
            LIMIT %s
            """,
            (batch_size,),
        )
        return cur.fetchall()


def mark_scraped(item_id, full_content):
    with _get_cursor() as cur:
        cur.execute(
            """
            UPDATE inbox_items
            SET full_content = %s, status = 'scraped', scraped_at = now()
            WHERE id = %s
            """,
            (full_content, item_id),
        )


def mark_failed(item_id):
    with _get_cursor() as cur:
        cur.execute(
            """
            UPDATE inbox_items
            SET scrape_attempts = scrape_attempts + 1,
                status = CASE
                    WHEN scrape_attempts + 1 >= 3 THEN 'failed'
                    ELSE 'pending'
                END
            WHERE id = %s
            """,
            (item_id,),
        )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd article-scraper && python -m pytest tests/test_db.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add article-scraper/db.py article-scraper/tests/test_db.py
git commit -m "feat: add article-scraper DB module"
```

---

## Task 8: Article Scraper — Scraper Module

**Files:**
- Create: `article-scraper/scraper.py`
- Create: `article-scraper/tests/test_scraper.py`

- [ ] **Step 1: Write the failing tests**

`article-scraper/tests/test_scraper.py`:
```python
import pytest
from unittest.mock import patch, MagicMock

import httpx

from scraper import scrape_url


@patch("scraper.trafilatura.extract")
@patch("scraper.httpx.get")
def test_scrape_url_returns_content(mock_get, mock_extract):
    mock_resp = MagicMock()
    mock_resp.text = "<html><body><article>Article content</article></body></html>"
    mock_resp.raise_for_status.return_value = None
    mock_get.return_value = mock_resp
    mock_extract.return_value = "Article content"

    result = scrape_url("https://example.com/article")

    mock_get.assert_called_once_with(
        "https://example.com/article",
        timeout=30,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; crawler/1.0)"},
    )
    assert result == "Article content"


@patch("scraper.trafilatura.extract")
@patch("scraper.httpx.get")
def test_scrape_url_raises_when_no_content_extracted(mock_get, mock_extract):
    mock_resp = MagicMock()
    mock_resp.text = "<html></html>"
    mock_resp.raise_for_status.return_value = None
    mock_get.return_value = mock_resp
    mock_extract.return_value = None

    with pytest.raises(ValueError, match="No content extracted"):
        scrape_url("https://example.com/empty")


@patch("scraper.httpx.get")
def test_scrape_url_propagates_http_errors(mock_get):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
        "404 Not Found", request=MagicMock(), response=MagicMock()
    )
    mock_get.return_value = mock_resp

    with pytest.raises(httpx.HTTPStatusError):
        scrape_url("https://example.com/notfound")
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
cd article-scraper && python -m pytest tests/test_scraper.py -v
```
Expected: `ModuleNotFoundError: No module named 'scraper'`

- [ ] **Step 3: Write `article-scraper/scraper.py`**

```python
import httpx
import trafilatura

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; crawler/1.0)"}


def scrape_url(url):
    response = httpx.get(url, timeout=30, follow_redirects=True, headers=_HEADERS)
    response.raise_for_status()
    content = trafilatura.extract(response.text, include_comments=False, include_tables=False)
    if not content:
        raise ValueError(f"No content extracted from {url}")
    return content
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
cd article-scraper && python -m pytest tests/test_scraper.py -v
```
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add article-scraper/scraper.py article-scraper/tests/test_scraper.py
git commit -m "feat: add article-scraper content extraction module"
```

---

## Task 9: Article Scraper — Main Loop

**Files:**
- Create: `article-scraper/main.py`

- [ ] **Step 1: Write `article-scraper/main.py`**

```python
import time

from db import get_pending_items, mark_scraped, mark_failed
from scraper import scrape_url

_POLL_INTERVAL = 10  # seconds between cycles when queue is empty


def run_scrape_cycle():
    items = get_pending_items(batch_size=10)
    for item_id, url in items:
        try:
            content = scrape_url(url)
            mark_scraped(item_id, content)
            print(f"[{item_id}] scraped {url[:80]}")
        except Exception as exc:
            mark_failed(item_id)
            print(f"[{item_id}] failed ({url[:60]}): {exc}")
    return len(items)


def main():
    print("Article scraper started")
    while True:
        try:
            count = run_scrape_cycle()
            if count == 0:
                time.sleep(_POLL_INTERVAL)
        except Exception as exc:
            print(f"Cycle error: {exc}")
            time.sleep(_POLL_INTERVAL)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Verify it imports cleanly**

```bash
cd article-scraper && python -c "import main; print('OK')"
```
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add article-scraper/main.py
git commit -m "feat: add article-scraper polling loop"
```

---

## Task 10: End-to-End Smoke Test

Verify the full pipeline works: Docker builds succeed, Postgres schema is created, feeds are seeded, items appear in `inbox_items`, and the scraper processes them.

- [ ] **Step 1: Build and start all services**

```bash
docker compose up --build -d
```
Expected: all three containers start, no build errors

- [ ] **Step 2: Verify Postgres schema was created**

```bash
docker compose exec postgres psql -U crawler -d crawler -c "\dt"
```
Expected output includes both `feeds` and `inbox_items`

- [ ] **Step 3: Check feed-fetcher seeded feeds**

```bash
docker compose exec postgres psql -U crawler -d crawler -c "SELECT id, name, url FROM feeds;"
```
Expected: rows matching `feeds.yaml`

- [ ] **Step 4: Wait 2 minutes then check inbox_items**

```bash
sleep 120 && docker compose exec postgres psql -U crawler -d crawler \
  -c "SELECT count(*), status FROM inbox_items GROUP BY status;"
```
Expected: rows with `status = 'pending'` or `status = 'scraped'`

- [ ] **Step 5: Check feed-fetcher logs for activity**

```bash
docker compose logs feed-fetcher --tail 20
```
Expected: lines like `[The Pragmatic Engineer] N new items`

- [ ] **Step 6: Check article-scraper logs for activity**

```bash
docker compose logs article-scraper --tail 20
```
Expected: lines like `[42] scraped https://...`

- [ ] **Step 7: Tear down**

```bash
docker compose down
```

- [ ] **Step 8: Final commit**

```bash
git add .
git commit -m "feat: complete crawler ingestion layer — feed-fetcher + article-scraper"
```

---

## Running All Unit Tests

To run the full unit test suite for both services locally (no Docker needed):

```bash
cd feed-fetcher && pip install -r requirements.txt && python -m pytest tests/ -v
cd ../article-scraper && pip install -r requirements.txt && python -m pytest tests/ -v
```

Expected: 23 passed total (17 feed-fetcher, 6 article-scraper)
