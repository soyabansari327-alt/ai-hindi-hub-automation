
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PLAN = ROOT / "output" / "visual_plan.json"
AUDIO = ROOT / "output" / "shorts_voice.mp3"
SUBTITLES = ROOT / "output" / "shorts_subtitles.srt"
OUTPUT = ROOT / "output" / "shorts_video.mp4"

MAX_DURATION = 58.0


def escape_concat_path(path):
    return str(path).replace("'", "'\\''")


def load_scenes():
    for path in (PLAN, AUDIO, SUBTITLES):
        if not path.is_file():
            raise FileNotFoundError(f"Required file missing: {path}")

    data = json.loads(PLAN.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])

    if not isinstance(scenes, list) or not scenes:
        raise ValueError("No scenes found in visual_plan.json")

    selected = []
    remaining = MAX_DURATION

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Invalid scene format at scene {index}")

        image_value = scene.get("shorts_image_path")

        if not image_value:
            raise ValueError(
                f"Scene {index} has no shorts_image_path."
            )

        image = ROOT / image_value

        if not image.is_file():
            raise FileNotFoundError(
                f"Vertical Shorts image missing: {image}"
            )

        try:
            duration = float(scene.get("duration_seconds", 5))
        except (TypeError, ValueError):
            raise ValueError(
                f"Invalid duration_seconds in scene {index}"
            )

        if duration <= 0:
            raise ValueError(
                f"Scene {index} duration must be greater than zero."
            )

        duration = min(duration, remaining)
        selected.append((image.resolve(), duration))
        remaining -= duration

        if remaining <= 0:
            break

    return selected


def create_concat_file(selected, concat_path):
    lines = []

    for image, duration in selected:
        lines.append(f"file '{escape_concat_path(image)}'")
        lines.append(f"duration {duration:.3f}")

    last_image = escape_concat_path(selected[-1][0])
    lines.append(f"file '{last_image}'")

    concat_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )


def main():
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is missing or unavailable in PATH.")

    selected = load_scenes()

    if not selected:
        raise ValueError("No valid Shorts scenes were selected.")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as temp:
        concat_file = Path(temp) / "shorts_scenes.txt"
        create_concat_file(selected, concat_file)

        subtitle_path = (
            str(SUBTITLES.resolve())
            .replace("\\", "\\\\")
            .replace(":", "\\:")
            .replace("'", "\\'")
        )

        video_filter = (
            "scale=1080:1920:force_original_aspect_ratio=decrease,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,fps=30,"
            f"subtitles='{subtitle_path}':"
            "force_style='FontSize=17,Bold=1,Outline=3,"
            "Alignment=2,MarginV=240'"
        )

        command = [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-i", str(AUDIO.resolve()),
            "-t", str(MAX_DURATION),
            "-vf", video_filter,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(OUTPUT)
        ]

        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True
            )
        except subprocess.CalledProcessError as error:
            details = (error.stderr or str(error))[-3000:]
            raise RuntimeError(
                f"Shorts rendering failed:\n{details}"
            ) from error

    if not OUTPUT.is_file() or OUTPUT.stat().st_size == 0:
        raise RuntimeError("Shorts output was not created correctly.")

    print("SUCCESS: Separate vertical Shorts video created.")
    print("Format: 1080x1920 (9:16)")
    print(f"Scenes used: {len(selected)}")
    print(f"Duration limit: {MAX_DURATION} seconds")
    print(f"Audio: {AUDIO.name}")
    print(f"Subtitles: {SUBTITLES.name}")
    print(f"Output: {OUTPUT}")
    print(f"File size: {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
