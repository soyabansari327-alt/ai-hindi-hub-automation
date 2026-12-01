
import argparse
import asyncio
import json
import os
import re
import sys
from pathlib import Path

try:
    import edge_tts
except ImportError:
    print("ERROR: edge-tts is not installed.")
    sys.exit(1)


ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"

DEFAULT_INPUT = OUTPUT_DIR / "story.json"
DEFAULT_OUTPUT = OUTPUT_DIR / "voice.mp3"
DEFAULT_VOICE = "hi-IN-SwaraNeural"


def clean_spoken_text(value):
    if not isinstance(value, str):
        return ""

    value = re.sub(r"\s+", " ", value).strip()
    return value


def extract_story_text(data):
    if not isinstance(data, dict):
        raise ValueError("Story JSON must contain an object.")

    scenes = data.get("scenes")

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story JSON does not contain valid scenes.")

    spoken_parts = []

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} has invalid format.")

        narration = clean_spoken_text(
            scene.get("narration", "")
        )

        if not narration:
            raise ValueError(
                f"Scene {index} narration is missing."
            )

        spoken_parts.append(narration)

        dialogues = scene.get("dialogue", [])

        if not isinstance(dialogues, list):
            raise ValueError(
                f"Scene {index} dialogue must be a list."
            )

        for dialogue in dialogues:
            if not isinstance(dialogue, dict):
                raise ValueError("Invalid dialogue format.")

            text = clean_spoken_text(
                dialogue.get("text", "")
            )

            if text:
                # Speaker names are deliberately excluded.
                spoken_parts.append(text)

    ending = clean_spoken_text(
        data.get("ending", "")
    )

    if ending:
        spoken_parts.append(ending)

    result = "\n\n".join(spoken_parts).strip()

    if not result:
        raise ValueError("No spoken text found.")

    return result


def load_story_text(input_path):
    path = Path(input_path)

    if not path.is_absolute():
        path = ROOT_DIR / path

    if not path.is_file():
        raise FileNotFoundError(
            f"Story file not found: {path}"
        )

    if path.suffix.lower() == ".json":
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid story JSON: {error}"
            ) from error

        return extract_story_text(data)

    text = path.read_text(
        encoding="utf-8"
    ).strip()

    if not text:
        raise ValueError("Story text is empty.")

    return text


async def generate_voice_async(
    text,
    output_path=DEFAULT_OUTPUT,
    voice=DEFAULT_VOICE
):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Story text cannot be empty.")

    output = Path(output_path)

    if not output.is_absolute():
        output = ROOT_DIR / output

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    try:
        communicator = edge_tts.Communicate(
            text=text.strip(),
            voice=voice
        )

        await communicator.save(str(output))

        if not output.is_file() or output.stat().st_size == 0:
            raise RuntimeError(
                "Voice file was not generated."
            )

        return str(output)

    except Exception as error:
        if output.exists():
            output.unlink()

        raise RuntimeError(
            f"Voice generation failed: {error}"
        ) from error


def generate_voice(
    text,
    output_path=DEFAULT_OUTPUT,
    voice=DEFAULT_VOICE
):
    return asyncio.run(
        generate_voice_async(
            text,
            output_path,
            voice
        )
    )


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Voice Generator"
    )

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help="Input story JSON or TXT file"
    )

    parser.add_argument(
        "--text",
        default=os.getenv("STORY_TEXT"),
        help="Optional text override"
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output MP3 file path"
    )

    parser.add_argument(
        "--voice",
        default=os.getenv(
            "VOICE_NAME",
            DEFAULT_VOICE
        ),
        help="Microsoft Edge TTS voice name"
    )

    args = parser.parse_args()

    try:
        text = (
            args.text
            if args.text
            else load_story_text(args.input)
        )

        result = generate_voice(
            text,
            args.output,
            args.voice
        )

        print("SUCCESS: Voice generated.")
        print("Voice:", args.voice)
        print("Output:", result)

    except Exception as error:
        print(
            f"VOICE GENERATOR ERROR: {error}",
            file=sys.stderr
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
