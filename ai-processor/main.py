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
                    try:
                        vault_file_path = write_vault_file(
                            vault_base, date_str, title or url, url,
                            result["tags"], scores, routing,
                            result["summary"], result["key_insights"],
                        )
                    except OSError as e:
                        print(f"[{item_id}] vault write failed: {e}, continuing without file")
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
