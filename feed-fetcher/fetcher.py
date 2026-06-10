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
    if parsed.get("bozo") and not parsed.entries:
        raise ValueError(f"Feed parse error: {parsed.get('bozo_exception')}")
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
