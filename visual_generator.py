import argparse
import json
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"

DEFAULT_INPUT = OUTPUT_DIR / "story.json"
DEFAULT_OUTPUT = OUTPUT_DIR / "visual_plan.json"

VISUAL_STYLE = (
    "High-quality cinematic 3D animated film style, "
    "detailed environment, expressive characters, "
    "professional lighting, 16:9 composition, "
    "consistent character appearance"
)


def load_story(input_path):
    path = Path(input_path)

    if not path.exists():
        raise FileNotFoundError(f"Story file not found: {path}")

    if path.suffix.lower() == ".json":
        try:
            with path.open("r", encoding="utf-8") as file:
                story = json.load(file)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid story JSON: {error}")

        if not isinstance(story, dict):
            raise ValueError("Story JSON must contain an object.")

        scenes = story.get("scenes")

        if not isinstance(scenes, list) or not scenes:
            raise ValueError("Story JSON contains no valid scenes.")

        characters = story.get("characters", [])

        if not isinstance(characters, list):
            raise ValueError("Characters must be a list.")

        return {
            "title": str(story.get("title", "Untitled Story")),
            "characters": characters,
            "scenes": scenes,
        }

    text = path.read_text(encoding="utf-8").strip()

    if not text:
        raise ValueError("Story file is empty.")

    return {
        "title": path.stem,
        "characters": [],
        "scenes": [
            {
                "scene_number": index,
                "location": "As described in narration",
                "visual_description": sentence,
                "narration": sentence,
                "dialogue": [],
            }
            for index, sentence in enumerate(
                split_into_scenes(text), start=1
            )
        ],
    }


def split_into_scenes(text, max_sentences=3):
    import re

    sentences = re.split(r'(?<=[.!?।])\s+', text)

    sentences = [
        sentence.strip()
        for sentence in sentences
        if sentence.strip()
    ]

    scenes = []

    for index in range(0, len(sentences), max_sentences):
        scenes.append(
            " ".join(sentences[index:index + max_sentences])
        )

    return scenes


def build_character_reference(characters):
    references = []

    for character in characters:
        if not isinstance(character, dict):
            continue

        name = character.get("name", "")
        description = character.get("description", "")
        personality = character.get("personality", "")

        if name:
            references.append(
                f"{name}: {description}. Personality: {personality}"
            )

    return " | ".join(references)


def create_visual_prompt(
    scene,
    scene_number,
    character_reference=""
):
    location = scene.get("location", "")
    description = scene.get("visual_description", "")
    narration = scene.get("narration", "")

    if not isinstance(description, str) or not description.strip():
        raise ValueError(
            f"Scene {scene_number} has no visual description."
        )

    prompt_parts = [
        f"Scene {scene_number}.",
        f"Location: {location}.",
        f"Visual direction: {description}.",
        f"Story context: {narration}.",
    ]

    if character_reference:
        prompt_parts.append(
            f"Character reference: {character_reference}."
        )

    prompt_parts.extend([
        f"Visual style: {VISUAL_STYLE}.",
        "Maintain consistent character appearance, "
        "clothing, facial features and proportions across scenes.",
        "No text, subtitles, logos or watermarks.",
    ])

    return " ".join(prompt_parts)


def estimate_duration(scene):
    narration = scene.get("narration", "")
    dialogue = scene.get("dialogue", [])

    spoken_text = narration

    if isinstance(dialogue, list):
        for item in dialogue:
            if isinstance(item, dict):
                spoken_text += " " + str(item.get("text", ""))

    word_count = len(spoken_text.split())

    return max(5, min(30, round(word_count / 2.5)))


def generate_visual_plan(
    story,
    output_path=DEFAULT_OUTPUT
):
    if not isinstance(story, dict):
        raise ValueError("Invalid story data.")

    source_scenes = story.get("scenes", [])

    if not isinstance(source_scenes, list) or not source_scenes:
        raise ValueError("No scenes found in story.")

    character_reference = build_character_reference(
        story.get("characters", [])
    )

    visual_plan = {
        "project": "AI Hindi Hub",
        "title": story.get("title", "Untitled Story"),
        "format": "16:9",
        "visual_style": VISUAL_STYLE,
        "total_scenes": len(source_scenes),
        "image_generation_note": (
            "This file contains prompts only. "
            "Actual image files must be generated separately."
        ),
        "scenes": [],
    }

    for index, scene in enumerate(source_scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} has invalid format.")

        narration = scene.get("narration", "")

        if not isinstance(narration, str) or not narration.strip():
            raise ValueError(f"Scene {index} narration is missing.")

        scene_number = scene.get("scene_number", index)

        scene_data = {
            "scene_number": scene_number,
            "location": scene.get("location", ""),
            "narration": narration.strip(),
            "dialogue": scene.get("dialogue", []),
            "visual_description": scene.get(
                "visual_description", ""
            ),
            "visual_prompt": create_visual_prompt(
                scene,
                scene_number,
                character_reference
            ),
            "duration_seconds": estimate_duration(scene),
            "status": "pending",
            "image_path": None,
        }

        visual_plan["scenes"].append(scene_data)

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    temporary_output = output.with_suffix(
        output.suffix + ".tmp"
    )

    try:
        temporary_output.write_text(
            json.dumps(
                visual_plan,
                ensure_ascii=False,
                indent=4
            ),
            encoding="utf-8"
        )

        temporary_output.replace(output)

    except Exception:
        if temporary_output.exists():
            temporary_output.unlink()
        raise

    return visual_plan


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Visual Plan Generator"
    )

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help="Input story JSON or TXT file"
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output visual plan JSON file"
    )

    args = parser.parse_args()

    try:
        story = load_story(args.input)

        plan = generate_visual_plan(
            story,
            args.output
        )

        print("SUCCESS: Visual plan generated.")
        print(f"Story: {plan['title']}")
        print(f"Total scenes: {plan['total_scenes']}")
        print(f"Output: {args.output}")
        print(
            "NOTE: Actual images are not generated by this script."
        )

    except Exception as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
