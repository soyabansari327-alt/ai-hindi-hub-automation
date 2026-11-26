
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = ROOT_DIR / "content_config.json"
PLAN_FILE = ROOT_DIR / "output" / "content_plan.json"
MEMORY_DIR = ROOT_DIR / "memory"
MEMORY_FILE = MEMORY_DIR / "character_memory.json"


def load_json(path, default=None):
    if not path.exists():
        return default

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = path.with_suffix(".tmp")

    try:
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=2
            )
            file.write("\n")

        temporary_file.replace(path)

    finally:
        if temporary_file.exists():
            temporary_file.unlink()


def create_empty_memory():
    return {
        "version": 1,
        "updated_at": None,
        "characters": {},
        "series": {},
        "episodes": []
    }


def load_memory():
    memory = load_json(MEMORY_FILE, create_empty_memory())

    if not isinstance(memory, dict):
        raise ValueError("Character memory format invalid hai.")

    memory.setdefault("version", 1)
    memory.setdefault("updated_at", None)
    memory.setdefault("characters", {})
    memory.setdefault("series", {})
    memory.setdefault("episodes", [])

    if not isinstance(memory["characters"], dict):
        raise ValueError("Characters memory invalid hai.")

    if not isinstance(memory["series"], dict):
        raise ValueError("Series memory invalid hai.")

    if not isinstance(memory["episodes"], list):
        raise ValueError("Episodes memory invalid hai.")

    return memory


def make_id(value):
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_")


def initialize_characters(memory, config):
    for category in config.get("categories", []):
        if not category.get("enabled", False):
            continue

        for character_name in category.get("series", []):
            character_id = make_id(character_name)

            if character_id not in memory["characters"]:
                memory["characters"][character_id] = {
                    "name": character_name,
                    "category": category["id"],
                    "personality": None,
                    "appearance": None,
                    "background": None,
                    "relationships": [],
                    "important_events": [],
                    "created_at": datetime.now(
                        timezone.utc
                    ).isoformat()
                }

        if category.get("recurring_characters"):
            memory["series"].setdefault(
                category["id"],
                {
                    "name": category["name"],
                    "characters": [],
                    "episodes": []
                }
            )

def get_character_context(category_id):k
    memory = load_memory()

    category_characters = [
        character
        for character in memory["characters"].values()
        if character.get("category") == category_id
    ]

    series = memory["series"].get(category_id, {})
    episodes = [
        episode
        for episode in memory["episodes"]
        if episode.get("category") == category_id
    ]

    return {
        "category": category_id,
        "characters": category_characters,
        "series": series,
        "previous_episodes": episodes[-5:]
    }


def save_character(
    name,
    category,
    personality=None,
    appearance=None,
    background=None
):
    if not name or not name.strip():
        raise ValueError("Character name required hai.")

    if not category or not category.strip():
        raise ValueError("Category required hai.")

    memory = load_memory()
    character_id = make_id(name)

    character = memory["characters"].get(
        character_id,
        {
            "name": name.strip(),
            "category": category,
            "personality": None,
            "appearance": None,
            "background": None,
            "relationships": [],
            "important_events": [],
            "created_at": datetime.now(
                timezone.utc
            ).isoformat()
        }
    )

    character["name"] = name.strip()
    character["category"] = category

    if personality is not None:
        character["personality"] = personality

    if appearance is not None:
        character["appearance"] = appearance

    if background is not None:
        character["background"] = background

    memory["characters"][character_id] = character
    memory["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_json(MEMORY_FILE, memory)

    return character


def record_episode(
    category,
    episode_number,
    title,
    summary,
    character_names=None,
    continuity_notes=None
):
    if not category:
        raise ValueError("Episode category required hai.")

    if not isinstance(episode_number, int) or episode_number < 1:
        raise ValueError("Valid episode number required hai.")

    if not title or not summary:
        raise ValueError("Episode title aur summary required hain.")

    memory = load_memory()

    episode = {
        "category": category,
        "episode": episode_number,
        "title": title,
        "summary": summary,
        "characters": character_names or [],
        "continuity_notes": continuity_notes or [],
        "recorded_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    existing_index = next(
        (
            index
            for index, item in enumerate(memory["episodes"])
            if item.get("category") == category
            and item.get("episode") == episode_number
        ),
        None
    )

    if existing_index is None:
        memory["episodes"].append(episode)
    else:
        memory["episodes"][existing_index] = episode

    memory["episodes"].sort(
        key=lambda item: (
            item.get("category", ""),
            item.get("episode", 0)
        )
    )

    if category in memory["series"]:
        memory["series"][category]["episodes"] = [
            item["episode"]
            for item in memory["episodes"]
            if item.get("category") == category
        ]

        memory["series"][category]["characters"] = (
            character_names or []
        )

    memory["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_json(MEMORY_FILE, memory)

    return episode


def initialize_memory():
    config = load_json(CONFIG_FILE)

    if not isinstance(config, dict):
        raise ValueError("content_config.json invalid hai.")

    memory = load_memory()

    initialize_characters(memory, config)

    memory["updated_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    save_json(MEMORY_FILE, memory)

    print("Character memory initialized successfully.")
    print(f"Characters: {len(memory['characters'])}")
    print(f"Series: {len(memory['series'])}")
    print(f"Memory file: {MEMORY_FILE}")

    if PLAN_FILE.exists():
        plan = load_json(PLAN_FILE)

        if isinstance(plan, dict):
            category = plan.get("category", {})
            category_id = category.get("id")

            if category_id:
                context = get_character_context(category_id)

                print(
                    "Current category: "
                    f"{category.get('name', category_id)}"
                )
                print(
                    "Previous episodes available: "
                    f"{len(context['previous_episodes'])}"
                )


if __name__ == "__main__":
    try:
        initialize_memory()

    except Exception as error:
        print(
            f"CHARACTER MEMORY ERROR: {error}",
            file=sys.stderr
        )
        sys.exit(1)
