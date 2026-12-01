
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

    return " ".join(parts[:limit]).rstrip(" ,।.!?") + "..."


def build_shorts_script(story):
    title = clean_text(story.get("title"))
    scenes = story.get("scenes", [])
    ending = clean_text(story.get("ending", ""))

    if not title:
        raise ValueError("Story title is missing.")

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story scenes are missing.")

    selected = scenes[:MAX_SCENES]
    narration_parts = []

    for scene in selected:
        if not isinstance(scene, dict):
            continue

        narration = clean_text(scene.get("narration", ""))

        if narration:
            narration_parts.append(narration)

        dialogues = scene.get("dialogue", [])

        if isinstance(dialogues, list):
            for dialogue in dialogues:
                if isinstance(dialogue, dict):
                    line = clean_text(dialogue.get("text", ""))
                    if line:
                        narration_parts.append(line)

    if not narration_parts:
        raise ValueError("No narration or dialogue found.")

    first_line = narration_parts[0]

    hook = shorten(first_line, 14)

    if len(words(hook)) < 5:
        hook = f"एक ऐसी कहानी, जिसका जवाब जानकर आप हैरान रह जाएंगे: {title}"

    body_parts = narration_parts[1:]

    body = " ".join(body_parts)

    if not body:
        body = "लेकिन इस कहानी का सबसे दिलचस्प हिस्सा अभी बाकी है।"

    closing = ending if ending else (
        "आपके हिसाब से इस कहानी का सबसे हैरान करने वाला हिस्सा क्या था?"
    )

    subscribe = "ऐसी और कहानियों के लिए AI Hindi Hub को सब्सक्राइब करें।"

    fixed_words = (
        len(words(hook))
        + len(words(closing))
        + len(words(subscribe))
    )

    body_limit = max(15, MAX_WORDS - fixed_words)

    body = shorten(body, body_limit)
    closing = shorten(closing, 18)

    script = "\n\n".join([
        hook,
        body,
        closing,
        subscribe,
    ])

    if len(words(script)) > MAX_WORDS:
        script = shorten(script, MAX_WORDS)

    return script


def main():
    if not STORY.is_file():
        raise FileNotFoundError(
            f"Story file missing: {STORY}"
        )

    try:
        story = json.loads(
            STORY.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid story JSON: {error}"
        ) from error

    if not isinstance(story, dict):
        raise ValueError("Story JSON must be an object.")

    script = build_shorts_script(story)

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        script + "\n",
        encoding="utf-8"
    )

    print("SUCCESS: Improved Shorts script created.")
    print("Words:", len(words(script)))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
