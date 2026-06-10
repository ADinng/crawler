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
