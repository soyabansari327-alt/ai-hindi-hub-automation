
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


DEFAULT_PLAN = Path("output/visual_plan.json")
DEFAULT_AUDIO = Path("output/voice.mp3")
DEFAULT_SUBTITLES = Path("output/subtitles.srt")
DEFAULT_OUTPUT = Path("output/final_video.mp4")


def check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise RuntimeError(
            "FFmpeg is not installed or not available in PATH."
        )


def load_visual_plan(plan_path):
    path = Path(plan_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Visual plan not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        plan = json.load(file)

    scenes = plan.get("scenes", [])

    if not scenes:
        raise ValueError("Visual plan contains no scenes.")

    return scenes


def validate_inputs(scenes, audio_path):
    audio = Path(audio_path)

    if not audio.is_file():
        raise FileNotFoundError(
            f"Audio file not found: {audio}"
        )

    validated_scenes = []

    for scene in scenes:
        image_path = scene.get("image_path")
        duration = float(scene.get("duration_seconds", 5))

        if not image_path:
            raise ValueError(
                f"Image missing for scene "
                f"{scene.get('scene_number', '?')}"
            )

        image = Path(image_path)

        if not image.is_file():
            raise FileNotFoundError(
                f"Scene image not found: {image}"
            )

        if duration <= 0:
            raise ValueError(
                "Scene duration must be greater than zero."
            )

        validated_scenes.append({
            "image": image.resolve(),
            "duration": duration
        })

    return audio.resolve(), validated_scenes


def escape_concat_path(path):
    return str(path).replace("'", "'\\''")


def create_concat_file(scenes, concat_path):
    lines = []

    for scene in scenes:
        image = escape_concat_path(scene["image"])

        lines.append(f"file '{image}'")
        lines.append(
            f"duration {scene['duration']:.3f}"
        )

    # Repeat last image so its duration is respected.
    last_image = escape_concat_path(
        scenes[-1]["image"]
    )

    lines.append(f"file '{last_image}'")

    concat_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )


def render_video(
    visual_plan=DEFAULT_PLAN,
    audio_path=DEFAULT_AUDIO,
    output_path=DEFAULT_OUTPUT,
    subtitles_path=None
):
    check_ffmpeg()

    scenes = load_visual_plan(visual_plan)

    audio, validated_scenes = validate_inputs(
        scenes,
        audio_path
    )

    output = Path(output_path)
    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    subtitles = None

    if subtitles_path:
        subtitles = Path(subtitles_path)

        if not subtitles.is_file():
            raise FileNotFoundError(
                f"Subtitle file not found: {subtitles}"
            )

        subtitles = subtitles.resolve()

    with tempfile.TemporaryDirectory() as temp_dir:

        concat_file = Path(temp_dir) / "scenes.txt"

        create_concat_file(
            validated_scenes,
            concat_file
        )

        command = [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-i", str(audio),
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-vf",
            "scale=1920:1080:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,fps=30",
        ]

        if subtitles:
            subtitle_filter = (
                str(subtitles)
                .replace("\\", "\\\\")
                .replace(":", "\\:")
                .replace("'", "\\'")
            )

            command[-1] += (
                f",subtitles='{subtitle_filter}'"
            )

        command.extend([
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(output)
        ])

        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True
            )

        except subprocess.CalledProcessError as error:
            raise RuntimeError(
                "Video rendering failed: "
                + error.stderr[-2000:]
            ) from error

    if not output.exists() or output.stat().st_size == 0:
        raise RuntimeError("Final video was not created.")

    return {
        "status": "success",
        "output": str(output),
        "size_bytes": output.stat().st_size,
        "total_scenes": len(validated_scenes)
    }


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Video Editor"
    )

    parser.add_argument(
        "--plan",
        default=str(DEFAULT_PLAN)
    )

    parser.add_argument(
        "--audio",
        default=str(DEFAULT_AUDIO)
    )

    parser.add_argument(
        "--subtitles",
        default=str(DEFAULT_SUBTITLES)
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT)
    )

    parser.add_argument(
        "--no-subtitles",
        action="store_true"
    )

    args = parser.parse_args()

    try:
        result = render_video(
            visual_plan=args.plan,
            audio_path=args.audio,
            output_path=args.output,
            subtitles_path=(
                None if args.no_subtitles
                else args.subtitles
            )
        )

        print("SUCCESS: Final video rendered.")
        print(f"Output: {result['output']}")
        print(f"Scenes: {result['total_scenes']}")
        print(f"Size: {result['size_bytes']} bytes")

    except Exception as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
