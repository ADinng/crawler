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
    with _get_cursor(commit=False) as cur:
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
