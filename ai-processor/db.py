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
