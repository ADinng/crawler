# AI Processor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `ai-processor` microservice that picks up scraped articles, calls Claude Haiku to summarise and score them across three dimensions, and routes high-priority items as Obsidian `.md` files to configured vault paths.

**Architecture:** A new Python microservice (`ai-processor`) polls `inbox_items WHERE status='scraped'` using `FOR UPDATE SKIP LOCKED`, calls the Claude Haiku API with forced tool-use structured output, writes results to `processed_items`, and for high-priority items (total_score >= 11) writes Obsidian-compatible markdown files to env-configured vault paths. All coordination is through PostgreSQL — no direct service-to-service communication.

**Tech Stack:** Python 3.12, anthropic SDK (0.40.0), psycopg2-binary, PyYAML, pytest, Docker Compose.

---

## File Map

**New files:**
- `db/migrate_v2.sql` — Schema migration (status constraint + processed_items table)
- `ai-processor/Dockerfile`
- `ai-processor/requirements.txt`
- `ai-processor/requirements-dev.txt`
- `ai-processor/.dockerignore`
- `ai-processor/scoring.yaml` — Configurable thresholds and dimension descriptions
- `ai-processor/config.py` — Loads scoring.yaml + reads env vars into a config dict
- `ai-processor/db.py` — `get_scraped_items()`, `write_processed_item()`, `mark_ai_processed()`
- `ai-processor/processor.py` — Claude API call, prompt builder, routing logic
- `ai-processor/vault.py` — `slugify()`, `write_vault_file()`
- `ai-processor/main.py` — Polling loop that wires everything together
- `ai-processor/tests/__init__.py`
- `ai-processor/tests/test_config.py`
- `ai-processor/tests/test_db.py`
- `ai-processor/tests/test_vault.py`
- `ai-processor/tests/test_processor.py`

**Modified files:**
- `docker-compose.yml` — Add ai-processor service
- `.env.example` — Add ANTHROPIC_API_KEY, THINKING_VAULT_PATH, PROJECTS_PATH

---

### Task 1: Schema Migration

**Files:**
- Create: `db/migrate_v2.sql`

This migration adds `'ai_processed'` to the status constraint and creates the `processed_items` table. Apply it manually against the running database once before starting the new service.

- [ ] **Step 1: Create `db/migrate_v2.sql`**

```sql
-- Update status CHECK constraint to allow ai_processed
ALTER TABLE inbox_items DROP CONSTRAINT IF EXISTS inbox_items_status_check;
ALTER TABLE inbox_items ADD CONSTRAINT inbox_items_status_check
    CHECK (status IN ('pending', 'scraped', 'failed', 'ai_processed'));

-- Create processed_items table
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

- [ ] **Step 2: Commit**

```bash
git add db/migrate_v2.sql
git commit -m "feat: add migrate_v2.sql for ai_processed status and processed_items table"
```

---

### Task 2: Docker Infrastructure

**Files:**
- Create: `ai-processor/Dockerfile`
- Create: `ai-processor/requirements.txt`
- Create: `ai-processor/requirements-dev.txt`
- Create: `ai-processor/.dockerignore`
- Modify: `docker-compose.yml`
- Modify: `.env.example`

- [ ] **Step 1: Create `ai-processor/Dockerfile`**

```dockerfile
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN adduser --disabled-password --gecos '' appuser
USER appuser
CMD ["python", "main.py"]
```

- [ ] **Step 2: Create `ai-processor/requirements.txt`**

```
anthropic==0.40.0
psycopg2-binary==2.9.9
PyYAML==6.0.2
```

- [ ] **Step 3: Create `ai-processor/requirements-dev.txt`**

```
pytest==8.3.5
```

- [ ] **Step 4: Create `ai-processor/.dockerignore`**

```
__pycache__
*.pyc
.pytest_cache
venv
.venv
tests/
```

- [ ] **Step 5: Add ai-processor service to `docker-compose.yml`**

Open `docker-compose.yml` and insert this block after the `article-scraper:` service block and before the `networks:` key:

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

- [ ] **Step 6: Append new variables to `.env.example`**

```
ANTHROPIC_API_KEY=sk-ant-...
THINKING_VAULT_PATH=/path/to/obsidian/Thinking
PROJECTS_PATH=/path/to/obsidian/Projects
```

- [ ] **Step 7: Commit**

```bash
git add ai-processor/Dockerfile ai-processor/requirements.txt ai-processor/requirements-dev.txt ai-processor/.dockerignore docker-compose.yml .env.example
git commit -m "feat: add ai-processor docker infrastructure and compose service"
```

---

### Task 3: Scoring Config

**Files:**
- Create: `ai-processor/scoring.yaml`
- Create: `ai-processor/config.py`
- Create: `ai-processor/tests/__init__.py`
- Create: `ai-processor/tests/test_config.py`

- [ ] **Step 1: Write the failing tests**

Create `ai-processor/tests/__init__.py` (empty file).

Create `ai-processor/tests/test_config.py`:

```python
import os
from unittest.mock import patch

import config


SAMPLE_YAML = """\
scoring:
  thresholds:
    high_min: 11
    medium_min: 7
  dimensions:
    career_path:
      description: "DevOps, MLOps, SRE"
    life_fit:
      description: "remote work"
    curiosity:
      description: "novel ideas"
"""


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_returns_thresholds(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert cfg["thresholds"]["high_min"] == 11
    assert cfg["thresholds"]["medium_min"] == 7


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_returns_dimension_descriptions(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert "DevOps" in cfg["dimensions"]["career_path"]["description"]
    assert "remote work" in cfg["dimensions"]["life_fit"]["description"]


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_reads_env_vars(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert cfg["anthropic_api_key"] == "sk-test"
    assert cfg["thinking_vault_path"] == "/vault/thinking"
    assert cfg["projects_path"] == "/vault/projects"
```

- [ ] **Step 2: Set up venv and run tests — expect ImportError**

```bash
cd ai-processor
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest tests/test_config.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 3: Create `ai-processor/scoring.yaml`**

```yaml
scoring:
  thresholds:
    high_min: 11      # total_score >= 11 → High Priority → write .md file
    medium_min: 7     # 7 <= total_score < 11 → Medium → DB only
  dimensions:
    career_path:
      description: "Relevance to DevOps, MLOps, SRE, or AI infrastructure engineering"
    life_fit:
      description: "Relevance to remote work / freedom / mobility"
    curiosity:
      description: "Triggers deep thinking or novel ideas"
```

- [ ] **Step 4: Create `ai-processor/config.py`**

```python
import os
import yaml


def load_config(scoring_path="/app/scoring.yaml"):
    with open(scoring_path) as f:
        data = yaml.safe_load(f)
    s = data["scoring"]
    return {
        "thresholds": s["thresholds"],
        "dimensions": s["dimensions"],
        "anthropic_api_key": os.environ["ANTHROPIC_API_KEY"],
        "thinking_vault_path": os.environ["THINKING_VAULT_PATH"],
        "projects_path": os.environ["PROJECTS_PATH"],
    }
```

- [ ] **Step 5: Run tests — expect all pass**

```bash
python -m pytest tests/test_config.py -v
```

Expected: 3 tests PASS

- [ ] **Step 6: Commit**

```bash
git add ai-processor/scoring.yaml ai-processor/config.py ai-processor/tests/__init__.py ai-processor/tests/test_config.py
git commit -m "feat: add ai-processor config.py and scoring.yaml"
```

---

### Task 4: Database Layer

**Files:**
- Create: `ai-processor/db.py`
- Create: `ai-processor/tests/test_db.py`

- [ ] **Step 1: Write the failing tests**

Create `ai-processor/tests/test_db.py`:

```python
import os
from unittest.mock import patch, MagicMock

import db


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_scraped_items_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [
        (1, "Title", "https://example.com", "article content"),
    ]

    result = db.get_scraped_items(batch_size=5)

    assert result == [(1, "Title", "https://example.com", "article content")]
    mock_conn.commit.assert_called_once()


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_scraped_items_uses_for_update_skip_locked(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = []

    db.get_scraped_items(batch_size=5)

    sql = mock_cur.execute.call_args[0][0]
    assert "FOR UPDATE SKIP LOCKED" in sql


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_write_processed_item_inserts_row(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.write_processed_item(
        inbox_item_id=1,
        summary="Test summary",
        key_insights=["insight1"],
        tags=["devops"],
        career_score=4,
        life_fit_score=3,
        curiosity_score=5,
        routing="thinking_vault",
        vault_file_path="/vault/2026-06-11-test.md",
        llm_model="claude-haiku-4-5-20251001",
        llm_reasoning="Highly relevant",
    )

    mock_cur.execute.assert_called_once()
    sql, args = mock_cur.execute.call_args[0]
    assert "INSERT INTO processed_items" in sql
    assert args[0] == 1               # inbox_item_id
    assert args[4] == 4               # career_score
    assert args[7] == "thinking_vault"  # routing
    mock_conn.commit.assert_called_once()


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_mark_ai_processed_updates_status(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_ai_processed(item_id=7)

    mock_cur.execute.assert_called_once()
    sql, args = mock_cur.execute.call_args[0]
    assert "ai_processed" in sql
    assert args == (7,)
    mock_conn.commit.assert_called_once()
```

- [ ] **Step 2: Run tests — expect ImportError**

```bash
python -m pytest tests/test_db.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'db'`

- [ ] **Step 3: Create `ai-processor/db.py`**

```python
import json
import os
from contextlib import contextmanager

import psycopg2


@contextmanager
def _get_cursor(commit=True):
    conn = None
    cur = None
    try:
        conn = psycopg2.connect(os.environ["DATABASE_URL"])
        cur = conn.cursor()
        yield cur
        if commit:
            conn.commit()
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cur is not None:
            cur.close()
        if conn is not None:
            conn.close()


def get_scraped_items(batch_size=5):
    with _get_cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT id, title, url, full_content FROM inbox_items
            WHERE status = 'scraped'
            ORDER BY created_at
            LIMIT %s
            FOR UPDATE SKIP LOCKED
            """,
            (batch_size,),
        )
        return cur.fetchall()


def write_processed_item(
    inbox_item_id, summary, key_insights, tags,
    career_score, life_fit_score, curiosity_score,
    routing, vault_file_path, llm_model, llm_reasoning,
):
    with _get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO processed_items
                (inbox_item_id, summary, key_insights, tags,
                 career_score, life_fit_score, curiosity_score,
                 routing, vault_file_path, llm_model, llm_reasoning)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                inbox_item_id, summary,
                json.dumps(key_insights), json.dumps(tags),
                career_score, life_fit_score, curiosity_score,
                routing, vault_file_path, llm_model, llm_reasoning,
            ),
        )


def mark_ai_processed(item_id):
    with _get_cursor() as cur:
        cur.execute(
            "UPDATE inbox_items SET status = 'ai_processed' WHERE id = %s",
            (item_id,),
        )
```

- [ ] **Step 4: Run tests — expect all pass**

```bash
python -m pytest tests/test_db.py -v
```

Expected: 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ai-processor/db.py ai-processor/tests/test_db.py
git commit -m "feat: add ai-processor db.py with get_scraped_items, write_processed_item, mark_ai_processed"
```

---

### Task 5: Vault Writer

**Files:**
- Create: `ai-processor/vault.py`
- Create: `ai-processor/tests/test_vault.py`

- [ ] **Step 1: Write the failing tests**

Create `ai-processor/tests/test_vault.py`:

```python
import os

from vault import slugify, write_vault_file


def test_slugify_lowercases_and_hyphenates():
    assert slugify("Hello World") == "hello-world"


def test_slugify_removes_special_chars():
    assert slugify("Kubernetes: The Hard Way") == "kubernetes-the-hard-way"


def test_slugify_collapses_multiple_spaces():
    assert slugify("A  B   C") == "a-b-c"


def test_slugify_truncates_to_80_chars():
    long_title = "word " * 30
    assert len(slugify(long_title)) <= 80


def test_write_vault_file_creates_file(tmp_path):
    scores = {"career_score": 5, "life_fit_score": 3, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops", "kubernetes"], scores, "thinking_vault",
        "A great summary.", ["Insight one", "Insight two"],
    )
    assert os.path.isfile(path)
    assert path.endswith(".md")


def test_write_vault_file_has_yaml_frontmatter(tmp_path):
    scores = {"career_score": 5, "life_fit_score": 3, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops"], scores, "thinking_vault",
        "A great summary.", ["Insight one"],
    )
    content = open(path).read()
    assert 'title: "Test Article"' in content
    assert "date: 2026-06-11" in content
    assert "routing: thinking_vault" in content
    assert "career_path: 5" in content
    assert "total: 12" in content


def test_write_vault_file_has_body_sections(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 3, "curiosity_score": 4, "total_score": 11}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "Test Article", "https://example.com",
        ["devops"], scores, "projects",
        "Summary text.", ["First insight", "Second insight"],
    )
    content = open(path).read()
    assert "## Summary" in content
    assert "Summary text." in content
    assert "## Key Insights" in content
    assert "- First insight" in content
    assert "- Second insight" in content
    assert "## Source" in content


def test_write_vault_file_filename_uses_date_and_slug(tmp_path):
    scores = {"career_score": 4, "life_fit_score": 4, "curiosity_score": 4, "total_score": 12}
    path = write_vault_file(
        str(tmp_path), "2026-06-11", "My Great Post", "https://example.com",
        [], scores, "thinking_vault", "Summary.", ["Insight"],
    )
    assert os.path.basename(path) == "2026-06-11-my-great-post.md"
```

- [ ] **Step 2: Run tests — expect ImportError**

```bash
python -m pytest tests/test_vault.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'vault'`

- [ ] **Step 3: Create `ai-processor/vault.py`**

```python
import os
import re


def slugify(title):
    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")[:80]


def write_vault_file(vault_path, date_str, title, url, tags, scores, routing, summary, key_insights):
    slug = slugify(title)
    filename = f"{date_str}-{slug}.md"
    filepath = os.path.join(vault_path, filename)
    tags_str = "[" + ", ".join(tags) + "]"
    insights_str = "\n".join(f"- {i}" for i in key_insights)
    content = f"""---
title: "{title}"
date: {date_str}
source: {url}
tags: {tags_str}
scores:
  career_path: {scores['career_score']}
  life_fit: {scores['life_fit_score']}
  curiosity: {scores['curiosity_score']}
  total: {scores['total_score']}
routing: {routing}
---

## Summary

{summary}

## Key Insights

{insights_str}

## Source

[{title}]({url})
"""
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath
```

- [ ] **Step 4: Run tests — expect all pass**

```bash
python -m pytest tests/test_vault.py -v
```

Expected: 7 tests PASS

- [ ] **Step 5: Commit**

```bash
git add ai-processor/vault.py ai-processor/tests/test_vault.py
git commit -m "feat: add ai-processor vault.py with slugify and write_vault_file"
```

---

### Task 6: Processor (Claude API + Routing)

**Files:**
- Create: `ai-processor/processor.py`
- Create: `ai-processor/tests/test_processor.py`

- [ ] **Step 1: Write the failing tests**

Create `ai-processor/tests/test_processor.py`:

```python
import os
from unittest.mock import patch, MagicMock

import pytest

from processor import build_prompt, call_claude, route


SAMPLE_CONFIG = {
    "thresholds": {"high_min": 11, "medium_min": 7},
    "dimensions": {
        "career_path": {"description": "DevOps, MLOps, SRE"},
        "life_fit": {"description": "remote work"},
        "curiosity": {"description": "novel ideas"},
    },
    "anthropic_api_key": "sk-test",
    "thinking_vault_path": "/vault/thinking",
    "projects_path": "/vault/projects",
}


def test_build_prompt_injects_dimension_descriptions():
    prompt = build_prompt(SAMPLE_CONFIG, "Test Title", "https://example.com", "content")
    assert "DevOps, MLOps, SRE" in prompt
    assert "remote work" in prompt
    assert "novel ideas" in prompt
    assert "Test Title" in prompt


def test_build_prompt_truncates_content_to_4000_chars():
    long_content = "x" * 5000
    prompt = build_prompt(SAMPLE_CONFIG, "T", "https://x.com", long_content)
    assert "x" * 4000 in prompt
    assert "x" * 4001 not in prompt


def test_build_prompt_handles_none_content():
    prompt = build_prompt(SAMPLE_CONFIG, "T", "https://x.com", None)
    assert "Content:" in prompt


@patch("processor.anthropic.Anthropic")
def test_call_claude_returns_tool_input(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {
        "summary": "Summary text",
        "key_insights": ["insight1"],
        "tags": ["devops"],
        "career_score": 4,
        "life_fit_score": 3,
        "curiosity_score": 5,
        "output_type": "thinking_vault",
        "reasoning": "Highly relevant",
    }
    mock_client.messages.create.return_value.content = [mock_block]

    result = call_claude(SAMPLE_CONFIG, "Title", "https://example.com", "content")

    assert result["career_score"] == 4
    assert result["output_type"] == "thinking_vault"
    mock_client.messages.create.assert_called_once()


@patch("processor.anthropic.Anthropic")
def test_call_claude_uses_haiku_model(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {
        "summary": "s", "key_insights": [], "tags": [],
        "career_score": 1, "life_fit_score": 1, "curiosity_score": 1,
        "output_type": "thinking_vault", "reasoning": "r",
    }
    mock_client.messages.create.return_value.content = [mock_block]

    call_claude(SAMPLE_CONFIG, "T", "https://x.com", "c")

    call_kwargs = mock_client.messages.create.call_args[1]
    assert call_kwargs["model"] == "claude-haiku-4-5-20251001"


@patch("processor.anthropic.Anthropic")
def test_call_claude_raises_if_no_tool_use_block(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "text"
    mock_client.messages.create.return_value.content = [mock_block]

    with pytest.raises(ValueError, match="No tool_use block"):
        call_claude(SAMPLE_CONFIG, "T", "https://x.com", "content")


def test_route_high_priority_thinking_vault():
    assert route(SAMPLE_CONFIG, "thinking_vault", 12) == "thinking_vault"


def test_route_high_priority_projects():
    assert route(SAMPLE_CONFIG, "projects", 11) == "projects"


def test_route_medium_priority():
    assert route(SAMPLE_CONFIG, "thinking_vault", 9) == "medium"


def test_route_low_priority():
    assert route(SAMPLE_CONFIG, "thinking_vault", 5) == "ignore"


def test_route_boundary_exactly_high_min():
    assert route(SAMPLE_CONFIG, "projects", 11) == "projects"


def test_route_boundary_one_below_high_min():
    assert route(SAMPLE_CONFIG, "thinking_vault", 10) == "medium"
```

- [ ] **Step 2: Run tests — expect ImportError**

```bash
python -m pytest tests/test_processor.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'processor'`

- [ ] **Step 3: Create `ai-processor/processor.py`**

```python
import anthropic


_TOOL_NAME = "assess_article"
_TOOL_SCHEMA = {
    "name": _TOOL_NAME,
    "description": "Return structured assessment of an article",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "key_insights": {"type": "array", "items": {"type": "string"}},
            "tags": {"type": "array", "items": {"type": "string"}},
            "career_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "life_fit_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "curiosity_score": {"type": "integer", "minimum": 1, "maximum": 5},
            "output_type": {"type": "string", "enum": ["thinking_vault", "projects"]},
            "reasoning": {"type": "string"},
        },
        "required": [
            "summary", "key_insights", "tags",
            "career_score", "life_fit_score", "curiosity_score",
            "output_type", "reasoning",
        ],
    },
}


def build_prompt(config, title, url, full_content):
    career = config["dimensions"]["career_path"]["description"]
    life_fit = config["dimensions"]["life_fit"]["description"]
    curiosity = config["dimensions"]["curiosity"]["description"]
    content_excerpt = (full_content or "")[:4000]
    return (
        f"You are a personal knowledge curator for a {career} engineer\n"
        f"interested in {life_fit} and ideas that {curiosity}.\n\n"
        f"Analyse this article and return a structured assessment:\n\n"
        f"Title: {title}\n"
        f"Source: {url}\n"
        f"Content:\n{content_excerpt}\n\n"
        f"Score each dimension 1-5 where 5 = highly relevant:\n"
        f"- career_path: {career}\n"
        f"- life_fit: {life_fit}\n"
        f"- curiosity: {curiosity}\n\n"
        f'Also determine output_type:\n'
        f'- "thinking_vault": conceptual insight, mental model, reference knowledge\n'
        f'- "projects": actionable, something to build or implement'
    )


def call_claude(config, title, url, full_content):
    client = anthropic.Anthropic(api_key=config["anthropic_api_key"])
    prompt = build_prompt(config, title, url, full_content)
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        tools=[_TOOL_SCHEMA],
        tool_choice={"type": "tool", "name": _TOOL_NAME},
        messages=[{"role": "user", "content": prompt}],
    )
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise ValueError("No tool_use block in Claude response")


def route(config, output_type, total_score):
    high_min = config["thresholds"]["high_min"]
    medium_min = config["thresholds"]["medium_min"]
    if total_score >= high_min:
        return output_type
    if total_score >= medium_min:
        return "medium"
    return "ignore"
```

- [ ] **Step 4: Run tests — expect all pass**

```bash
python -m pytest tests/test_processor.py -v
```

Expected: 11 tests PASS

- [ ] **Step 5: Run full test suite**

```bash
python -m pytest tests/ -v
```

Expected: All ~25 tests PASS across all test files

- [ ] **Step 6: Commit**

```bash
git add ai-processor/processor.py ai-processor/tests/test_processor.py
git commit -m "feat: add ai-processor processor.py with Claude API call and routing logic"
```

---

### Task 7: Main Loop

**Files:**
- Create: `ai-processor/main.py`

- [ ] **Step 1: Create `ai-processor/main.py`**

```python
import os
import time
from datetime import date

from config import load_config
from db import get_scraped_items, mark_ai_processed, write_processed_item
from processor import call_claude, route
from vault import write_vault_file

_POLL_INTERVAL = 10  # seconds between cycles when queue is empty
_BATCH_SIZE = 5


def run_process_cycle(config):
    items = get_scraped_items(batch_size=_BATCH_SIZE)
    for item_id, title, url, full_content in items:
        try:
            result = call_claude(config, title, url, full_content)
            total_score = (
                result["career_score"] + result["life_fit_score"] + result["curiosity_score"]
            )
            routing = route(config, result["output_type"], total_score)

            vault_file_path = None
            if routing in ("thinking_vault", "projects"):
                vault_base = (
                    config["thinking_vault_path"]
                    if routing == "thinking_vault"
                    else config["projects_path"]
                )
                if os.path.isdir(vault_base):
                    date_str = date.today().isoformat()
                    scores = {
                        "career_score": result["career_score"],
                        "life_fit_score": result["life_fit_score"],
                        "curiosity_score": result["curiosity_score"],
                        "total_score": total_score,
                    }
                    vault_file_path = write_vault_file(
                        vault_base, date_str, title or url, url,
                        result["tags"], scores, routing,
                        result["summary"], result["key_insights"],
                    )
                else:
                    print(f"[{item_id}] vault path not found, skipping file write: {vault_base}")

            write_processed_item(
                inbox_item_id=item_id,
                summary=result["summary"],
                key_insights=result["key_insights"],
                tags=result["tags"],
                career_score=result["career_score"],
                life_fit_score=result["life_fit_score"],
                curiosity_score=result["curiosity_score"],
                routing=routing,
                vault_file_path=vault_file_path,
                llm_model="claude-haiku-4-5-20251001",
                llm_reasoning=result["reasoning"],
            )
            mark_ai_processed(item_id)
            print(f"[{item_id}] processed → {routing} (score={total_score})")
        except Exception as exc:
            print(f"[{item_id}] failed: {exc}")
    return len(items)


def main():
    config = load_config()
    print("AI processor started")
    while True:
        try:
            count = run_process_cycle(config)
            if count == 0:
                time.sleep(_POLL_INTERVAL)
        except Exception as exc:
            print(f"Cycle error: {exc}")
            time.sleep(_POLL_INTERVAL)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run full test suite — no regressions**

```bash
python -m pytest tests/ -v
```

Expected: All tests PASS

- [ ] **Step 3: Commit**

```bash
git add ai-processor/main.py
git commit -m "feat: add ai-processor main.py polling loop"
```

---

### Task 8: End-to-End Smoke Test

**Files:** None created — manual verification steps.

- [ ] **Step 1: Bring up ingestion services**

```bash
docker compose up -d postgres feed-fetcher article-scraper
```

Wait ~15 seconds for postgres to be healthy and feeds to populate `inbox_items`.

- [ ] **Step 2: Apply the schema migration**

```bash
docker compose exec -T postgres psql -U crawler -d crawler < db/migrate_v2.sql
```

Expected output:
```
ALTER TABLE
ALTER TABLE
CREATE TABLE
CREATE INDEX
CREATE INDEX
```

- [ ] **Step 3: Verify the migration**

```bash
docker compose exec postgres psql -U crawler -d crawler -c "\d inbox_items" | grep CHECK
docker compose exec postgres psql -U crawler -d crawler -c "\d processed_items"
```

Expected: the CHECK constraint includes `ai_processed`; `processed_items` table lists all columns including `total_score` as generated.

- [ ] **Step 4: Add real credentials to `.env`**

Edit the local `.env` file (not `.env.example`) and add:

```
ANTHROPIC_API_KEY=<your actual key from console.anthropic.com>
THINKING_VAULT_PATH=/absolute/path/to/obsidian/Thinking
PROJECTS_PATH=/absolute/path/to/obsidian/Projects
```

Create the vault directories if they don't exist:

```bash
mkdir -p "$THINKING_VAULT_PATH" "$PROJECTS_PATH"
```

- [ ] **Step 5: Build and start ai-processor**

```bash
docker compose up -d --build ai-processor
```

- [ ] **Step 6: Watch the logs**

```bash
docker compose logs -f ai-processor
```

Expected (once scraped items are available):
```
AI processor started
[42] processed → thinking_vault (score=12)
[43] processed → medium (score=8)
```

If the queue is empty, wait for the scraper to produce more items or check:
```bash
docker compose exec postgres psql -U crawler -d crawler -c "SELECT count(*) FROM inbox_items WHERE status='scraped';"
```

- [ ] **Step 7: Verify database records**

```bash
docker compose exec postgres psql -U crawler -d crawler \
  -c "SELECT id, routing, total_score, vault_file_path FROM processed_items LIMIT 5;"
```

Expected: rows with `routing` populated, `total_score` computed, `vault_file_path` non-NULL for high-priority items.

- [ ] **Step 8: Verify vault file content**

```bash
ls "$THINKING_VAULT_PATH" "$PROJECTS_PATH"
head -20 "$THINKING_VAULT_PATH"/*.md 2>/dev/null || echo "no high-priority items yet"
```

Expected: `.md` files with YAML frontmatter (`title`, `date`, `scores`, `routing`) and `## Summary`, `## Key Insights`, `## Source` sections.

- [ ] **Step 9: Final commit**

```bash
git add .
git status
git commit -m "feat: complete ai-processor — summarise, score, and route articles to Obsidian vault"
```
