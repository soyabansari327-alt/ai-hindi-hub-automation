
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "output/visual_plan.json"
AUDIO = ROOT / "output/voice.mp3"
SUBTITLES = ROOT / "output/subtitles.srt"
OUTPUT = ROOT / "output/shorts_video.mp4"


def main():
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg missing")

    for path in (PLAN, AUDIO, SUBTITLES):
        if not path.is_file():
            raise FileNotFoundError(str(path))

    data = json.loads(PLAN.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])

    if not scenes:
        raise ValueError("No scenes found")

    selected = []
    remaining = 58.0

    for scene in scenes:
        image = ROOT / scene["image_path"]
        duration = min(
            float(scene.get("duration_seconds", 5)),
            remaining
        )

        if not image.is_file():
            raise FileNotFoundError(str(image))

        if duration <= 0:
            break

        selected.append((image.resolve(), duration))
        remaining -= duration

        if remaining <= 0:
            break

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as temp:
        concat = Path(temp) / "scenes.txt"

        lines = []
        for image, duration in selected:
            path = str(image).replace("'", "'\\''")
            lines += [
                f"file '{path}'",
                f"duration {duration:.3f}"
            ]

        lines.append(f"file '{selected[-1][0]}'")
        concat.write_text("\n".join(lines) + "\n")

        subtitle = str(SUBTITLES.resolve())
        subtitle = subtitle.replace("\\", "\\\\").replace(":", "\\:")

        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,fps=30,"
            f"subtitles='{subtitle}':"
            "force_style='FontSize=17,Bold=1,Outline=3,"
            "Alignment=2,MarginV=240'"
        )

        command = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat),
            "-i", str(AUDIO.resolve()),
            "-t", "58",
            "-vf", vf,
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

        subprocess.run(command, check=True)

    if not OUTPUT.is_file() or OUTPUT.stat().st_size == 0:
        raise RuntimeError("Shorts rendering failed")

    print("SUCCESS: Shorts video created")
    print(f"Output: {OUTPUT}")


if __name__ == "__main__":
    main()
