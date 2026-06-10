# AI Processor — Design Spec

**Date:** 2026-06-11
**Scope:** AI processing layer — summarisation, 3D scoring, and Obsidian vault output
**Part of:** Personal knowledge pipeline (phase 2 of system in `1.png`)
**Depends on:** Ingestion layer (`inbox_items WHERE status = 'scraped'`)

---

## Overview

This spec covers the **AI Processing Layer**: a new `ai-processor` microservice that picks up scraped articles, calls Claude Haiku to summarise, extract insights, and score them across three dimensions, then routes high-priority items as Obsidian-compatible markdown files to configured vault paths.

---

## Architecture

```
┌──────────────┐   ┌──────────────────┐   ┌──────────────────┐   ┌────────────┐
│ feed-fetcher │   │ article-scraper  │   │  ai-processor    │   │  postgres  │
│              │──▶│                  │──▶│  (Python)        │──▶│            │
└──────────────┘   └──────────────────┘   └──────────────────┘   └────────────┘
                                                   │
                                    ┌──────────────┴──────────────┐
                                    ▼                             ▼
                           THINKING_VAULT_PATH            PROJECTS_PATH
                           (Obsidian .md files)           (Obsidian .md files)
```

`ai-processor` polls `inbox_items WHERE status = 'scraped'`, calls the Claude Haiku API with a single structured prompt, writes results to `processed_items`, and for High-priority items writes an Obsidian `.md` file. No direct service-to-service communication — all coordination through PostgreSQL.

**Status flow:** `scraped` → `ai_processed`

---

## Data Model

### `inbox_items.status` CHECK constraint update
Add `'ai_processed'` to the allowed values:
```sql
CHECK (status IN ('pending', 'scraped', 'failed', 'ai_processed'))
```

### New `processed_items` table
```sql
CREATE TABLE IF NOT EXISTS processed_items (
    id                SERIAL PRIMARY KEY,
    inbox_item_id     INT NOT NULL REFERENCES inbox_items(id) ON DELETE CASCADE,
    summary           TEXT NOT NULL,
    key_insights      JSONB,
    tags              JSONB,
    career_score      INT CHECK (career_score BETWEEN 1 AND 5),
    life_fit_score    INT CHECK (life_fit_score BETWEEN 1 AND 5),
    curiosity_score   INT CHECK (curiosity_score BETWEEN 1 AND 5),
    total_score       INT GENERATED ALWAYS AS (career_score + life_fit_score + curiosity_score) STORED,
    routing           TEXT CHECK (routing IN ('thinking_vault', 'projects', 'medium', 'ignore')),
    vault_file_path   TEXT,
    llm_model         TEXT,
    llm_reasoning     TEXT,
    processed_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_processed_items_routing ON processed_items(routing);
CREATE INDEX IF NOT EXISTS idx_processed_items_inbox_item ON processed_items(inbox_item_id);
```

A `db/migrate_v2.sql` file handles applying these changes to an already-running database.

---

## Scoring Configuration

**`ai-processor/scoring.yaml`** — mounted read-only into the container. Edit and restart to retune without code changes.

```yaml
scoring:
  thresholds:
    high_min: 11      # total_score >= 11 → High Priority → write .md file
    medium_min: 7     # 7 <= total_score < 11 → Medium → DB only
                      # total_score < 7 → Ignore → DB only
  dimensions:
    career_path:
      description: "Relevance to DevOps, MLOps, SRE, or AI infrastructure engineering"
    life_fit:
      description: "Relevance to remote work / freedom / mobility"
    curiosity:
      description: "Triggers deep thinking or novel ideas"
```

---

## Claude API Prompt Design

Single prompt using Claude Haiku with **tool use / structured output** (JSON schema enforced). Model: `claude-haiku-4-5-20251001`.

**Prompt template:**
```
You are a personal knowledge curator for a {career_path_description} engineer
interested in {life_fit_description} and ideas that {curiosity_description}.

Analyse this article and return a structured assessment:

Title: {title}
Source: {url}
Content:
{full_content[:4000]}

Score each dimension 1–5 where 5 = highly relevant:
- career_path: {career_path_description}
- life_fit: {life_fit_description}
- curiosity: {curiosity_description}

Also determine output_type:
- "thinking_vault": conceptual insight, mental model, reference knowledge
- "projects": actionable, something to build or implement
```

**Response schema (tool use):**
```json
{
  "summary": "string (2-3 sentences)",
  "key_insights": ["string", "string", "string"],
  "tags": ["string"],
  "career_score": 1-5,
  "life_fit_score": 1-5,
  "curiosity_score": 1-5,
  "output_type": "thinking_vault | projects",
  "reasoning": "string (1-2 sentences)"
}
```

---

## Vault Writer

For `routing IN ('thinking_vault', 'projects')`, writes an Obsidian-compatible markdown file.

**File naming:** `YYYY-MM-DD-<slugified-title>.md`

**File format:**
```markdown
---
title: "Article Title"
date: 2026-06-11
source: https://example.com/article
tags: [kubernetes, devops, autoscaling]
scores:
  career_path: 5
  life_fit: 3
  curiosity: 4
  total: 12
routing: thinking_vault
---

## Summary

2-3 sentence summary from Claude.

## Key Insights

- Insight one
- Insight two
- Insight three

## Source

[Article Title](https://example.com/article)
```

**Routing:**
- `output_type = 'thinking_vault'` AND `total_score >= high_min` → `THINKING_VAULT_PATH`
- `output_type = 'projects'` AND `total_score >= high_min` → `PROJECTS_PATH`
- `total_score < high_min` → no file written regardless of output_type

**Error handling:** If the configured path doesn't exist, log a warning and skip writing. The `processed_items` record is always written regardless of vault write success. `vault_file_path` is set to the written path on success, `NULL` otherwise.

---

## Project Structure

```
ai-processor/
├── Dockerfile
├── requirements.txt          # anthropic, psycopg2-binary
├── requirements-dev.txt      # pytest
├── scoring.yaml              # default scoring config
├── config.py                 # loads scoring.yaml + env vars, injects into prompt
├── db.py                     # get_scraped_items(), write_processed_item(), mark_ai_processed()
├── processor.py              # Claude API call + JSON response parsing + routing logic
├── vault.py                  # slugify title, write Obsidian .md file
├── main.py                   # polling loop (same pattern as article-scraper)
└── tests/
    ├── __init__.py
    ├── test_config.py        # loading scoring.yaml, threshold lookups
    ├── test_processor.py     # mock Anthropic API, test routing logic
    └── test_vault.py         # test .md generation, slugify, path handling
```

---

## Docker Compose Addition

```yaml
  ai-processor:
    build: ./ai-processor
    depends_on:
      postgres:
        condition: service_healthy
    volumes:
      - ./ai-processor/scoring.yaml:/app/scoring.yaml:ro
      - ${THINKING_VAULT_PATH}:${THINKING_VAULT_PATH}
      - ${PROJECTS_PATH}:${PROJECTS_PATH}
    environment:
      DATABASE_URL: postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/${POSTGRES_DB}
      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
      THINKING_VAULT_PATH: ${THINKING_VAULT_PATH}
      PROJECTS_PATH: ${PROJECTS_PATH}
    networks: [crawler-net]
    restart: unless-stopped
```

**`.env` additions:**
```
ANTHROPIC_API_KEY=sk-ant-...
THINKING_VAULT_PATH=/Users/dingxingmei/Documents/Obsidian/Thinking
PROJECTS_PATH=/Users/dingxingmei/Documents/Obsidian/Projects
```

---

## Schema Migration

`db/migrate_v2.sql` applied manually or via a startup script:
```sql
-- Update status CHECK constraint
ALTER TABLE inbox_items DROP CONSTRAINT IF EXISTS inbox_items_status_check;
ALTER TABLE inbox_items ADD CONSTRAINT inbox_items_status_check
    CHECK (status IN ('pending', 'scraped', 'failed', 'ai_processed'));

-- Add processed_items table
CREATE TABLE IF NOT EXISTS processed_items (
    id                SERIAL PRIMARY KEY,
    inbox_item_id     INT NOT NULL REFERENCES inbox_items(id) ON DELETE CASCADE,
    summary           TEXT NOT NULL,
    key_insights      JSONB,
    tags              JSONB,
    career_score      INT CHECK (career_score BETWEEN 1 AND 5),
    life_fit_score    INT CHECK (life_fit_score BETWEEN 1 AND 5),
    curiosity_score   INT CHECK (curiosity_score BETWEEN 1 AND 5),
    total_score       INT GENERATED ALWAYS AS (career_score + life_fit_score + curiosity_score) STORED,
    routing           TEXT CHECK (routing IN ('thinking_vault', 'projects', 'medium', 'ignore')),
    vault_file_path   TEXT,
    llm_model         TEXT,
    llm_reasoning     TEXT,
    processed_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_processed_items_routing ON processed_items(routing);
CREATE INDEX IF NOT EXISTS idx_processed_items_inbox_item ON processed_items(inbox_item_id);
```

---

## Out of Scope (this spec)

- Notion integration
- Weekly/monthly reflection system
- Iteration loop / rules optimisation
- Human interaction layer (low-frequency chat, trigger thinking)
- Twitter/X ingestion

---

## Upstream Seam

Reads from `inbox_items` where `status = 'scraped'`. No changes to the ingestion layer services or schema beyond the `status` CHECK constraint update.
