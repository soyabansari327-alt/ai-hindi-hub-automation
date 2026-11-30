
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORY = ROOT / "output" / "story.json"
OUTPUT = ROOT / "output" / "shorts_script.txt"

MAX_WORDS = 105
MAX_SCENES = 3


def clean_text(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def words(text):
    return clean_text(text).split()


def shorten(text, limit):
    parts = words(text)
    if len(parts) <= limit:
        return " ".join(parts)

    shortened = " ".join(parts[:limit]).rstrip(" ,।.!?")
    return shortened + "..."


def build_shorts_script(story):
    title = clean_text(story.get("title"))
    scenes = story.get("scenes")

    if not title:
        raise ValueError("Story title is missing.")

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story scenes are missing.")

    selected = scenes[:MAX_SCENES]
    narration_parts = []

    for index, scene in enumerate(selected, start=1):
        if not isinstance(scene, dict):
            continue

        narration = clean_text(scene.get("narration"))
        if narration:
            narration_parts.append(narration)

        dialogues = scene.get("dialogue", [])
        if isinstance(dialogues, list):
            for dialogue in dialogues:
                if not isinstance(dialogue, dict):
                    continue

                line = clean_text(dialogue.get("text"))
                if line:
                    narration_parts.append(line)

    if not narration_parts:
        raise ValueError("No narration or dialogue found.")

    hook = f"एक पल सोचिए... {title} में आगे क्या हुआ?"
    body = " ".join(narration_parts)

    available_words = MAX_WORDS - len(words(hook)) - 9
    if available_words < 20:
        available_words = 20

    body = shorten(body, available_words)

    ending = "पूरी कहानी देखने के लिए AI Hindi Hub को सब्सक्राइब करें।"

    script = "\n\n".join(
        part for part in (hook, body, ending) if part
    )

    if len(words(script)) > MAX_WORDS:
        script = shorten(script, MAX_WORDS)

    return script


def main():
    if not STORY.is_file():
        raise FileNotFoundError(f"Story file missing: {STORY}")

    story = json.loads(STORY.read_text(encoding="utf-8"))

    if not isinstance(story, dict):
        raise ValueError("Story JSON must be an object.")

    script = build_shorts_script(story)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(script + "\n", encoding="utf-8")

    print("SUCCESS: Separate Shorts script created.")
    print(f"Words: {len(words(script))}")
    print(f"Output: {OUTPUT}")


if __name__ == "__main__":
    main()
