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


def get_pending_items(batch_size=10):
    with _get_cursor(commit=True) as cur:
        cur.execute(
            """
            SELECT id, url FROM inbox_items
            WHERE status = 'pending' AND scrape_attempts < 3
            ORDER BY created_at
            LIMIT %s
            FOR UPDATE SKIP LOCKED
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
