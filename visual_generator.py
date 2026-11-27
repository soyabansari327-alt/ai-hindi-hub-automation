
import argparse
import json
import re
import sys
from pathlib import Path


OUTPUT_DIR = Path("output")
DEFAULT_INPUT = OUTPUT_DIR / "story.txt"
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
        raise FileNotFoundError(
            f"Story file not found: {path}"
        )

    story = path.read_text(encoding="utf-8").strip()

    if not story:
        raise ValueError("Story file is empty.")

    return story


def split_into_scenes(story, max_sentences=3):
    sentences = re.split(
        r'(?<=[.!?।])\s+',
        story
    )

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


def create_visual_prompt(scene_text, scene_number):
    prompt = (
        f"Scene {scene_number}. "
        f"Create a cinematic visual representing: "
        f"{scene_text}. "
        f"Visual style: {VISUAL_STYLE}. "
        "Maintain consistent characters, clothing, "
        "facial features and environment across scenes. "
        "No text, subtitles, logos or watermarks."
    )

    return prompt


def generate_visual_plan(
    story,
    output_path=DEFAULT_OUTPUT,
    max_sentences=3
):
    scenes = split_into_scenes(
        story,
        max_sentences
    )

    if not scenes:
        raise ValueError("No scenes could be created.")

    visual_plan = {
        "project": "AI Hindi Hub",
        "format": "16:9",
        "visual_style": VISUAL_STYLE,
        "total_scenes": len(scenes),
        "scenes": []
    }

    for index, scene_text in enumerate(scenes, start=1):

        scene_data = {
            "scene_number": index,
            "narration": scene_text,
            "visual_prompt": create_visual_prompt(
                scene_text,
                index
            ),
            "duration_seconds": max(
                5,
                min(15, len(scene_text.split()) // 2)
            ),
            "status": "pending",
            "image_path": None
        }

        visual_plan["scenes"].append(scene_data)

    output = Path(output_path)
    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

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
        description="AI Hindi Hub Visual Generator"
    )

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help="Input story text file"
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output visual plan JSON file"
    )

    parser.add_argument(
        "--sentences-per-scene",
        type=int,
        default=3,
        help="Number of sentences per scene"
    )

    args = parser.parse_args()

    if args.sentences_per_scene < 1:
        parser.error(
            "Sentences per scene must be at least 1."
        )

    try:
        story = load_story(args.input)

        plan = generate_visual_plan(
            story,
            args.output,
            args.sentences_per_scene
        )

        print("SUCCESS: Visual plan generated.")
        print(f"Total scenes: {plan['total_scenes']}")
        print(f"Output: {args.output}")

    except Exception as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
