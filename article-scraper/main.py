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
