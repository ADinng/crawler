# Crawler Ingestion Layer — Design Spec

**Date:** 2026-06-10  
**Scope:** RSS feed polling + article scraping into a local PostgreSQL inbox  
**Part of:** Larger personal information processing pipeline (see `1.png` for full system diagram)

---

## Overview

This spec covers the **Inbox Layer** of the personal knowledge pipeline: collecting raw items from RSS feeds and tech articles into a local PostgreSQL database, ready for downstream AI processing.

Two Python microservices run in Docker containers on a shared network. They coordinate exclusively through the database — no direct service-to-service communication.

---

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌────────────┐
│  feed-fetcher   │────▶│  article-scraper │────▶│  postgres  │
│  (Python)       │     │  (Python)        │     │            │
└─────────────────┘     └──────────────────┘     └────────────┘
        │                        │                      ▲
        └────────────────────────┴──────────────────────┘
                           (shared DB, crawler-net)
```

- **`feed-fetcher`**: polls RSS feeds on a schedule, writes raw items to PostgreSQL
- **`article-scraper`**: picks up pending items, fetches full article content
- **`postgres`**: single source of truth; the seam where the future AI processing layer plugs in

---

## Data Model

### `feeds` table
Stores the list of RSS sources to poll.

| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| url | text unique | RSS feed URL |
| name | text | Human-readable label |
| interval_secs | int | Poll frequency, default 900 (15 min) |
| last_fetched | timestamptz | Updated after each successful poll |
| created_at | timestamptz | Default now() |

### `inbox_items` table
Every article/entry collected from feeds.

| Column | Type | Notes |
|---|---|---|
| id | serial PK | |
| feed_id | int FK → feeds | |
| guid | text unique | Dedup key — RSS guid or article URL |
| title | text | |
| url | text | |
| published_at | timestamptz | |
| raw_summary | text | RSS-provided excerpt |
| full_content | text | Populated by article-scraper |
| status | text | `pending` → `scraped` or `failed` |
| scrape_attempts | int | Default 0, max 3 |
| scraped_at | timestamptz | |
| created_at | timestamptz | Default now() |

**Status flow:** `pending` → `scraped` (ready for AI layer) → `failed` (after 3 attempts)

The future AI processing layer will reference `inbox_items.id` from its own table — no changes to this schema needed.

---

## Feed Fetcher Service

**Language:** Python  
**Key libraries:** `feedparser`, `apscheduler`, `psycopg2`, `pyyaml`

### Behaviour
1. On startup, reads `feeds.yaml` and upserts entries into the `feeds` table
2. APScheduler runs a poll job every 60 seconds
3. Each run queries `feeds` for sources where `last_fetched` is null or older than `interval_secs`
4. For each due feed: fetches with `feedparser`, iterates entries
5. Inserts new entries into `inbox_items` with `status = 'pending'` — skips if `guid` already exists
6. Updates `feeds.last_fetched` after each successful poll

### Feed configuration (`feeds.yaml`)
```yaml
feeds:
  - url: https://example.com/rss
    name: Example Blog
    interval_secs: 900
  - url: https://feeds.feedburner.com/example
    name: Another Source
```

Adding a new feed = add a line to `feeds.yaml` and restart the service.

---

## Article Scraper Service

**Language:** Python  
**Key libraries:** `httpx`, `newspaper3k`, `psycopg2`, `beautifulsoup4`

### Behaviour
1. Runs a continuous polling loop (10s sleep between cycles)
2. Each cycle: `SELECT ... FOR UPDATE SKIP LOCKED` on `inbox_items` where `status = 'pending'` and `scrape_attempts < 3`
3. For each item: fetches URL with `httpx`, extracts main content with `newspaper3k`
4. On success: sets `full_content`, `status = 'scraped'`, `scraped_at = now()`
5. On failure: increments `scrape_attempts`; sets `status = 'failed'` once limit reached

`SKIP LOCKED` allows safe horizontal scaling — multiple scraper replicas can run without double-processing.

---

## Docker Compose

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

  feed-fetcher:
    build: ./feed-fetcher
    depends_on: [postgres]
    volumes:
      - ./feeds.yaml:/app/feeds.yaml
    environment:
      DATABASE_URL: postgresql://crawler:crawler@postgres:5432/crawler
    networks: [crawler-net]

  article-scraper:
    build: ./article-scraper
    depends_on: [postgres]
    environment:
      DATABASE_URL: postgresql://crawler:crawler@postgres:5432/crawler
    networks: [crawler-net]

networks:
  crawler-net:
volumes:
  pgdata:
```

---

## Project Structure

```
crawler/
├── docker-compose.yml
├── feeds.yaml
├── feed-fetcher/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py
├── article-scraper/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── main.py
└── db/
    └── init.sql
```

---

## Out of Scope (this spec)

- Twitter/X ingestion
- AI processing (summarization, scoring, decision routing)
- Notion integration
- Admin UI for managing feeds
- Authentication / API layer

---

## Future Seam

The AI processing layer (next phase) will:
- Read from `inbox_items` where `status = 'scraped'`
- Write results to a separate `processed_items` table referencing `inbox_items.id`
- No changes to this spec's schema required
