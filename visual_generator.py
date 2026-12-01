
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"

DEFAULT_INPUT = OUTPUT_DIR / "story.json"
DEFAULT_OUTPUT = OUTPUT_DIR / "visual_plan.json"

MAX_SCENES = 7

STOPWORDS = {
    "the", "and", "with", "from", "into", "that", "this",
    "there", "their", "they", "were", "was", "are", "for",
    "his", "her", "she", "him", "then", "when", "where",
    "which", "while", "about", "after", "before", "over",
    "under", "through", "scene", "cinematic", "detailed",
    "visual", "description", "shot", "camera", "style",
    "high", "quality", "professional", "dramatic",
}

HINDI_MAP = {
    "जंगल": "forest",
    "पेड़": "trees",
    "गांव": "village",
    "गाँव": "village",
    "शहर": "city",
    "रात": "night",
    "दिन": "day",
    "बारिश": "rain",
    "आग": "fire",
    "पानी": "water",
    "समुद्र": "ocean",
    "पहाड़": "mountains",
    "घर": "house",
    "सड़क": "road",
    "कार": "car",
    "गाड़ी": "vehicle",
    "आसमान": "sky",
    "बादल": "clouds",
    "खेत": "farmland",
    "नदी": "river",
    "किला": "castle",
    "युद्ध": "war",
    "सैनिक": "soldier",
    "अंतरिक्ष": "space",
    "ग्रह": "planet",
    "चांद": "moon",
    "चाँद": "moon",
    "तारे": "stars",
    "रोबोट": "robot",
    "मशीन": "machine",
    "मंदिर": "temple",
    "बाजार": "market",
    "बाज़ार": "market",
    "अस्पताल": "hospital",
    "जानवर": "animal",
    "शेर": "lion",
    "हाथी": "elephant",
    "सांप": "snake",
    "साँप": "snake",
    "विमान": "airplane",
    "वैज्ञानिक": "scientist",
    "प्रयोगशाला": "laboratory",
    "कंप्यूटर": "computer",
    "मोबाइल": "smartphone",
    "उपग्रह": "satellite",
    "मंगल": "mars",
    "चंद्रमा": "moon",
    "भविष्य": "future technology",
}


def load_story(input_path):
    path = Path(input_path)

    if not path.is_absolute():
        path = ROOT / path

    if not path.is_file():
        raise FileNotFoundError(
            f"Story file not found: {path}"
        )

    if path.suffix.lower() == ".json":
        try:
            data = json.loads(
                path.read_text(encoding="utf-8")
            )
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid story JSON: {error}"
            ) from error

        if not isinstance(data, dict):
            raise ValueError("Story JSON must be an object.")

        scenes = data.get("scenes")

        if not isinstance(scenes, list) or not scenes:
            raise ValueError("Story contains no scenes.")

        return data

    text = path.read_text(encoding="utf-8").strip()

    if not text:
        raise ValueError("Story text is empty.")

    sentences = re.split(r"(?<=[.!?।])\s+", text)
    sentences = [s.strip() for s in sentences if s.strip()]

    scenes = []

    for index in range(0, len(sentences), 3):
        part = " ".join(sentences[index:index + 3])

        scenes.append({
            "scene_number": len(scenes) + 1,
            "location": "Real-world location related to narration",
            "visual_description": part,
            "narration": part,
            "dialogue": [],
        })

    return {
        "title": path.stem,
        "characters": [],
        "scenes": scenes,
    }


def clean_text(value):
    if not isinstance(value, str):
        return ""

    return re.sub(r"\s+", " ", value).strip()


def make_search_terms(scene):
    visual = clean_text(scene.get("visual_description"))
    location = clean_text(scene.get("location"))
    narration = clean_text(scene.get("narration"))

    source = f"{visual} {location}".strip()

    if not source:
        source = narration

    translated = []

    for hindi, english in HINDI_MAP.items():
        if hindi in source:
            translated.extend(english.split())

    english_words = re.findall(
        r"[a-zA-Z]{3,}",
        source.lower()
    )

    useful = [
        word for word in english_words
        if word not in STOPWORDS
    ]

    words = list(dict.fromkeys(translated + useful))

    if not words:
        words = ["documentary", "real", "world"]

    return " ".join(words[:7])


def estimate_duration(scene):
    narration = clean_text(scene.get("narration"))
    dialogue = scene.get("dialogue", [])

    spoken = narration

    if isinstance(dialogue, list):
        for item in dialogue:
            if isinstance(item, dict):
                spoken += " " + clean_text(item.get("text"))

    words = len(spoken.split())

    return max(5, min(35, round(words / 2.5)))


def build_visual_plan(story):
    scenes = story.get("scenes", [])

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("No scenes found.")

    if len(scenes) > MAX_SCENES:
        raise ValueError(
            f"Maximum supported scenes: {MAX_SCENES}."
        )

    result = {
        "project": "AI Hindi Hub",
        "title": clean_text(story.get("title")) or "Untitled",
        "format": "16:9",
        "resolution": "1920x1080",
        "fps": 30,
        "visual_source": "Pixabay stock footage",
        "total_scenes": len(scenes),
        "scenes": [],
    }

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} is invalid.")

        narration = clean_text(scene.get("narration"))
        description = clean_text(
            scene.get("visual_description")
        )
        location = clean_text(scene.get("location"))

        if not narration:
            raise ValueError(
                f"Scene {index} narration is missing."
            )

        if not description:
            raise ValueError(
                f"Scene {index} visual description is missing."
            )

        if not location:
            location = "Real-world documentary setting"

        search_query = make_search_terms(scene)

        result["scenes"].append({
            "scene_number": index,
            "location": location,
            "narration": narration,
            "dialogue": scene.get("dialogue", []),
            "visual_description": description,
            "visual_prompt": (
                f"Real-world documentary footage. "
                f"Subject: {description}. "
                f"Location: {location}. "
                "Natural realistic lighting, authentic environment, "
                "clear subject, cinematic camera framing, "
                "no text, no subtitles, no logos."
            ),
            "search_query": search_query,
            "camera_direction": (
                "Use natural camera movement where available: "
                "slow pan, tracking shot, aerial view or close-up."
            ),
            "duration_seconds": estimate_duration(scene),
            "status": "pending",
            "video_path": None,
            "video_source": None,
        })

    return result


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Visual Planner"
    )

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT)
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT)
    )

    args = parser.parse_args()

    try:
        story = load_story(args.input)
        plan = build_visual_plan(story)

        output = Path(args.output)

        if not output.is_absolute():
            output = ROOT / output

        output.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temporary = output.with_suffix(
            output.suffix + ".tmp"
        )

        temporary.write_text(
            json.dumps(
                plan,
                ensure_ascii=False,
                indent=4
            ),
            encoding="utf-8"
        )

        temporary.replace(output)

        print("SUCCESS: Visual plan created.")
        print("Title:", plan["title"])
        print("Scenes:", plan["total_scenes"])
        print("Source: Pixabay moving footage")
        print("Output:", output)

    except Exception as error:
        print("VISUAL GENERATOR ERROR:", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
