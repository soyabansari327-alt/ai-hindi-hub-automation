import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = ROOT_DIR / "content_config.json"
OUTPUT_DIR = ROOT_DIR / "output"
PLAN_FILE = OUTPUT_DIR / "content_plan.json"


def load_config():
    if not CONFIG_FILE.exists():
        raise FileNotFoundError("content_config.json file nahi mili.")

    with CONFIG_FILE.open("r", encoding="utf-8") as file:
        config = json.load(file)

    if not isinstance(config.get("categories"), list):
        raise ValueError("Categories ki valid list nahi mili.")

    return config


def select_category(config):
    enabled = [
        item for item in config["categories"]
        if item.get("enabled") is True
    ]

    if not enabled:
        raise ValueError("Koi enabled category nahi hai.")

    requested = os.environ.get("CONTENT_CATEGORY", "").strip()

    if requested:
        for item in enabled:
            if item.get("id") == requested:
                return item
        raise ValueError(f"Category enabled nahi hai: {requested}")

    plan_date = os.environ.get("PLAN_DATE", "").strip()

    if plan_date:
        selected_date = datetime.strptime(
            plan_date, "%Y-%m-%d"
        ).date()
    else:
        selected_date = datetime.now(timezone.utc).date()

    return enabled[selected_date.toordinal() % len(enabled)]


def create_plan():
    config = load_config()
    category = select_category(config)

    episode = os.environ.get("STORY_EPISODE", "1")

    if not episode.isdigit() or int(episode) < 1:
        raise ValueError("STORY_EPISODE positive number hona chahiye.")

    plan_date = os.environ.get(
        "PLAN_DATE",
        datetime.now(timezone.utc).date().isoformat()
    )

    plan = {
        "channel_name": config.get("channel_name", "AI Hindi Hub"),
        "language": config.get("language", "Hindi"),
        "budget": config.get("budget", "zero"),
        "publishing_target": config.get("publishing", "public"),
        "plan_date": plan_date,
        "episode": int(episode),
        "category": category,
        "status": "planned"
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with PLAN_FILE.open("w", encoding="utf-8") as file:
        json.dump(plan, file, ensure_ascii=False, indent=2)

    print("Content plan successfully created.")
    print(f"Category: {category.get('name', category.get('id'))}")
    print(f"Episode: {episode}")
    print(f"Saved to: {PLAN_FILE}")


if __name__ == "__main__":
    try:
        create_plan()
    except Exception as error:
        print(f"CONTENT PLANNER ERROR: {error}", file=sys.stderr)
        sys.exit(1)
