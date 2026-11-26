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

    if not isinstance(config, dict):
        raise ValueError("Configuration valid JSON object honi chahiye.")

    categories = config.get("categories")

    if not isinstance(categories, list) or not categories:
        raise ValueError("Categories ki valid list nahi mili.")

    category_ids = []

    for item in categories:
        if not isinstance(item, dict):
            raise ValueError("Har category ek valid object honi chahiye.")

        if not isinstance(item.get("id"), str) or not item["id"].strip():
            raise ValueError("Har category ka valid ID hona zaroori hai.")

        if not isinstance(item.get("enabled"), bool):
            raise ValueError(
                f"Category {item['id']} ka enabled field true/false hona chahiye."
            )

        if item["id"] in category_ids:
            raise ValueError(f"Duplicate category ID: {item['id']}")

        category_ids.append(item["id"])

    return config


def get_plan_date():
    requested_date = os.environ.get("PLAN_DATE", "").strip()

    if requested_date:
        try:
            return datetime.strptime(
                requested_date, "%Y-%m-%d"
            ).date()
        except ValueError as error:
            raise ValueError(
                "PLAN_DATE ka format YYYY-MM-DD hona chahiye."
            ) from error

    return datetime.now(timezone.utc).date()


def select_category(config, selected_date):
    enabled = [
        item for item in config["categories"]
        if item["enabled"] is True
    ]

    if not enabled:
        raise ValueError("Koi enabled category nahi hai.")

    requested = os.environ.get("CONTENT_CATEGORY", "").strip()

    if requested:
        for item in enabled:
            if item["id"] == requested:
                return item

        raise ValueError(
            f"Requested category enabled nahi hai: {requested}"
        )

    index = selected_date.toordinal() % len(enabled)

    return enabled[index]


def get_episode():
    episode = os.environ.get("STORY_EPISODE", "1").strip()

    try:
        episode_number = int(episode)
    except ValueError as error:
        raise ValueError(
            "STORY_EPISODE ek positive integer hona chahiye."
        ) from error

    if episode_number < 1:
        raise ValueError(
            "STORY_EPISODE minimum 1 hona chahiye."
        )

    return episode_number


def create_plan():
    config = load_config()

    selected_date = get_plan_date()
    category = select_category(config, selected_date)
    episode = get_episode()

    plan = {
        "channel_name": config.get("channel_name", "AI Hindi Hub"),
        "language": config.get("language", "Hindi"),
        "budget": config.get("budget", "zero"),
        "publishing_target": config.get("publishing", "public"),
        "plan_date": selected_date.isoformat(),
        "episode": episode,
        "category": category,
        "content_requirements": {
            "research_required": category.get(
                "research_required", False
            ),
            "fact_check_required": category.get(
                "fact_check_required", False
            ),
            "recurring_characters": category.get(
                "recurring_characters", False
            ),
            "original_characters_only": category.get(
                "original_characters_only", False
            ),
            "series": category.get("series", [])
        },
        "status": "planned"
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    temporary_file = PLAN_FILE.with_suffix(".tmp")

    try:
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(
                plan,
                file,
                ensure_ascii=False,
                indent=2
            )
            file.write("\n")

        temporary_file.replace(PLAN_FILE)

    finally:
        if temporary_file.exists():
            temporary_file.unlink()

    print("Content plan successfully created.")
    print(f"Channel: {plan['channel_name']}")
    print(f"Category: {category['name']}")
    print(f"Episode: {episode}")
    print(f"Research required: {plan['content_requirements']['research_required']}")
    print(f"Fact check required: {plan['content_requirements']['fact_check_required']}")
    print(f"Publishing target: {plan['publishing_target']}")
    print(f"Saved to: {PLAN_FILE}")


if __name__ == "__main__":
    try:
        create_plan()
    except Exception as error:
        print(
            f"CONTENT PLANNER ERROR: {error}",
            file=sys.stderr
        )
        sys.exit(1)
