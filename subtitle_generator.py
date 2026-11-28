import argparse
import json
import re
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"

DEFAULT_INPUT = OUTPUT_DIR / "story.json"
DEFAULT_OUTPUT = OUTPUT_DIR / "subtitles.srt"

WORDS_PER_SECOND = 2.5
MAX_WORDS_PER_LINE = 8


def extract_story_text(data):
    """Extract spoken Hindi text from the generated story JSON."""

    if not isinstance(data, dict):
        raise ValueError("Story JSON must contain an object.")

    scenes = data.get("scenes")

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Story JSON does not contain valid scenes.")

    spoken_parts = []

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} has an invalid format.")

        narration = scene.get("narration", "")

        if not isinstance(narration, str) or not narration.strip():
            raise ValueError(f"Scene {index} has no valid narration.")

        spoken_parts.append(narration.strip())

        dialogues = scene.get("dialogue", [])

        if not isinstance(dialogues, list):
            raise ValueError(f"Scene {index} dialogues must be a list.")

        for dialogue in dialogues:
            if not isinstance(dialogue, dict):
                raise ValueError(f"Scene {index} has an invalid dialogue.")

            dialogue_text = dialogue.get("text", "")

            if not isinstance(dialogue_text, str) or not dialogue_text.strip():
                raise ValueError(f"Scene {index} contains empty dialogue.")

            spoken_parts.append(dialogue_text.strip())

    ending = data.get("ending", "")

    if isinstance(ending, str) and ending.strip():
        spoken_parts.append(ending.strip())

    return "\n".join(spoken_parts)


def load_story(input_path):
    path = Path(input_path)

    if not path.exists():
        raise FileNotFoundError(f"Story file not found: {path}")

    if path.suffix.lower() == ".json":
        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)

        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid story JSON: {error}")

        text = extract_story_text(data)

    else:
        text = path.read_text(encoding="utf-8").strip()

    if not text.strip():
        raise ValueError("Story text is empty.")

    return text


def format_timestamp(seconds):
    milliseconds = int(round(seconds * 1000))

    hours = milliseconds // 3600000
    milliseconds %= 3600000

    minutes = milliseconds // 60000
    milliseconds %= 60000

    secs = milliseconds // 1000
    milliseconds %= 1000

    return (
        f"{hours:02}:"
        f"{minutes:02}:"
        f"{secs:02},"
        f"{milliseconds:03}"
    )


def split_into_subtitles(text):
    sentences = re.split(r'(?<=[.!?।])\s+', text)

    subtitles = []

    for sentence in sentences:
        words = sentence.split()

        if not words:
            continue

        for index in range(0, len(words), MAX_WORDS_PER_LINE):
            subtitles.append(
                " ".join(words[index:index + MAX_WORDS_PER_LINE])
            )

    return subtitles


def generate_subtitles(
    text,
    output_path=DEFAULT_OUTPUT,
    words_per_second=WORDS_PER_SECOND
):
    if words_per_second <= 0:
        raise ValueError("Words per second must be greater than zero.")

    subtitle_lines = split_into_subtitles(text)

    if not subtitle_lines:
        raise ValueError("No subtitle lines could be generated.")

    srt_content = []
    current_time = 0.0

    for number, line in enumerate(subtitle_lines, start=1):
        word_count = len(line.split())

        duration = max(
            1.0,
            word_count / words_per_second
        )

        start_time = current_time
        end_time = start_time + duration

        srt_content.extend([
            str(number),
            (
                f"{format_timestamp(start_time)} --> "
                f"{format_timestamp(end_time)}"
            ),
            line,
            ""
        ])

        current_time = end_time

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    temporary_output = output.with_suffix(
        output.suffix + ".tmp"
    )

    try:
        temporary_output.write_text(
            "\n".join(srt_content),
            encoding="utf-8-sig"
        )

        temporary_output.replace(output)

    except Exception:
        if temporary_output.exists():
            temporary_output.unlink()
        raise

    return {
        "output": str(output),
        "total_subtitles": len(subtitle_lines),
        "estimated_duration": round(current_time, 2)
    }


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Subtitle Generator"
    )

    parser.add_argument(
        "--input",
        default=str(DEFAULT_INPUT),
        help="Input story JSON or TXT file"
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="Output SRT file"
    )

    parser.add_argument(
        "--speed",
        type=float,
        default=WORDS_PER_SECOND,
        help="Estimated narration words per second"
    )

    args = parser.parse_args()

    try:
        story = load_story(args.input)

        result = generate_subtitles(
            story,
            args.output,
            args.speed
        )

        print("SUCCESS: Subtitles generated.")
        print(f"Total subtitles: {result['total_subtitles']}")
        print(
            f"Estimated duration: "
            f"{result['estimated_duration']} seconds"
        )
        print(f"Output: {result['output']}")

    except Exception as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
