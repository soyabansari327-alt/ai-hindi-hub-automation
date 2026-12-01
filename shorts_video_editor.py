
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent

DEFAULT_PLAN = ROOT / "output" / "visual_plan.json"
DEFAULT_AUDIO = ROOT / "output" / "shorts_voice.mp3"
DEFAULT_SUBTITLES = ROOT / "output" / "shorts_subtitles.srt"
DEFAULT_OUTPUT = ROOT / "output" / "shorts_video.mp4"

WIDTH = 1080
HEIGHT = 1920
FPS = 30

MAX_DURATION = 58.0
MAX_SCENES = 3


def run_command(command):
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        details = (error.stderr or str(error))[-4000:]
        raise RuntimeError(
            f"FFmpeg command failed:\n{details}"
        ) from error


def check_tools():
    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            raise RuntimeError(
                f"{executable} is missing from PATH."
            )


def get_duration(path):
    result = run_command([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ])

    try:
        duration = float(result.stdout.strip())
    except (TypeError, ValueError):
        raise RuntimeError(
            f"Could not read media duration: {path}"
        )

    if duration <= 0:
        raise RuntimeError(
            f"Invalid media duration: {path}"
        )

    return duration


def load_scenes(plan_path, audio_duration):
    if not plan_path.is_file():
        raise FileNotFoundError(
            f"Visual plan not found: {plan_path}"
        )

    try:
        plan = json.loads(
            plan_path.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as error:
        raise RuntimeError(
            f"Invalid visual plan JSON: {error}"
        ) from error

    scenes = plan.get("scenes", [])

    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError(
            "Visual plan contains no scenes."
        )

    selected = []

    for index, scene in enumerate(
        scenes[:MAX_SCENES],
        start=1,
    ):
        if not isinstance(scene, dict):
            raise RuntimeError(
                f"Invalid scene data at scene {index}."
            )

        video_value = scene.get("video_path")

        if not isinstance(video_value, str) or not video_value.strip():
            raise RuntimeError(
                f"Moving video missing for Shorts scene {index}. "
                "Run stock_video_fetcher.py first."
            )

        video_path = Path(video_value)

        if not video_path.is_absolute():
            video_path = ROOT / video_path

        if not video_path.is_file():
            raise FileNotFoundError(
                f"Shorts scene video not found: {video_path}"
            )

        try:
            duration = float(
                scene.get("duration_seconds", 5)
            )
        except (TypeError, ValueError):
            raise RuntimeError(
                f"Invalid duration in Shorts scene {index}."
            )

        if duration <= 0:
            raise RuntimeError(
                f"Scene {index} duration must be positive."
            )

        selected.append({
            "video": video_path.resolve(),
            "duration": duration,
        })

    if not selected:
        raise RuntimeError(
            "No moving video scenes available for Shorts."
        )

    total = sum(
        scene["duration"] for scene in selected
    )

    scale_factor = audio_duration / total

    for scene in selected:
        scene["duration"] *= scale_factor

    return selected


def escape_filter_path(path):
    return (
        str(path.resolve())
        .replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def create_scene_segment(scene, output_path):
    video = scene["video"]
    duration = scene["duration"]

    video_filter = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        "setsar=1,"
        f"fps={FPS},"
        "format=yuv420p"
    )

    command = [
        "ffmpeg",
        "-y",
        "-stream_loop", "-1",
        "-i", str(video),
        "-t", f"{duration:.3f}",
        "-an",
        "-vf", video_filter,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-movflags", "+faststart",
        str(output_path),
    ]

    run_command(command)

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(
            f"Shorts scene segment not created: {output_path}"
        )


def create_concat_file(segment_paths, concat_path):
    lines = []

    for path in segment_paths:
        escaped = str(path.resolve()).replace("'", "'\\''")
        lines.append(f"file '{escaped}'")

    concat_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def render_video(
    visual_plan=DEFAULT_PLAN,
    audio_path=DEFAULT_AUDIO,
    subtitles_path=DEFAULT_SUBTITLES,
    output_path=DEFAULT_OUTPUT,
):
    check_tools()

    audio = Path(audio_path)

    if not audio.is_absolute():
        audio = ROOT / audio

    if not audio.is_file():
        raise FileNotFoundError(
            f"Shorts voiceover not found: {audio}"
        )

    audio = audio.resolve()
    actual_audio_duration = get_duration(audio)

    audio_duration = min(
        actual_audio_duration,
        MAX_DURATION,
    )

    if actual_audio_duration > MAX_DURATION:
        print(
            "WARNING: Shorts audio exceeds 58 seconds. "
            "Output will be limited to 58 seconds."
        )

    scenes = load_scenes(
        Path(visual_plan),
        audio_duration,
    )

    output = Path(output_path)

    if not output.is_absolute():
        output = ROOT / output

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    subtitles = None

    if subtitles_path:
        subtitles = Path(subtitles_path)

        if not subtitles.is_absolute():
            subtitles = ROOT / subtitles

        if not subtitles.is_file():
            raise FileNotFoundError(
                f"Shorts subtitles not found: {subtitles}"
            )

        subtitles = subtitles.resolve()

    with tempfile.TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        segment_paths = []

        print("\nPreparing vertical moving video scenes...")

        for index, scene in enumerate(scenes, start=1):
            segment = temp_dir / f"short_scene_{index:03d}.mp4"

            print(
                f"Rendering Shorts scene {index}/{len(scenes)} "
                f"({scene['duration']:.2f}s)"
            )

            create_scene_segment(
                scene,
                segment,
            )

            segment_paths.append(segment)

        concat_file = temp_dir / "shorts_segments.txt"

        create_concat_file(
            segment_paths,
            concat_file,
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
            "-t", f"{audio_duration:.3f}",
        ]

        if subtitles:
            subtitle_filter = escape_filter_path(subtitles)

            command.extend([
                "-vf",
                (
                    f"subtitles='{subtitle_filter}':"
                    "force_style='FontSize=17,Bold=1,"
                    "Outline=3,Alignment=2,MarginV=240'"
                ),
            ])

        command.extend([
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(output),
        ])

        print("\nCombining vertical scenes, voiceover and subtitles...")
        run_command(command)

    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError(
            "Shorts video was not created."
        )

    return {
        "status": "success",
        "output": str(output),
        "size_bytes": output.stat().st_size,
        "total_scenes": len(scenes),
        "duration": audio_duration,
        "resolution": f"{WIDTH}x{HEIGHT}",
    }


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Moving Shorts Editor"
    )

    parser.add_argument(
        "--plan",
        default=str(DEFAULT_PLAN),
    )

    parser.add_argument(
        "--audio",
        default=str(DEFAULT_AUDIO),
    )

    parser.add_argument(
        "--subtitles",
        default=str(DEFAULT_SUBTITLES),
    )

    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
    )

    parser.add_argument(
        "--no-subtitles",
        action="store_true",
    )

    args = parser.parse_args()

    try:
        result = render_video(
            visual_plan=Path(args.plan),
            audio_path=Path(args.audio),
            subtitles_path=(
                None if args.no_subtitles
                else Path(args.subtitles)
            ),
            output_path=Path(args.output),
        )

        print("\nSUCCESS: Moving Shorts video created.")
        print("Output:", result["output"])
        print("Scenes:", result["total_scenes"])
        print("Duration:", f"{result['duration']:.2f}s")
        print("Resolution:", result["resolution"])
        print("File size:", result["size_bytes"], "bytes")

    except Exception as error:
        print(f"SHORTS EDITOR ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
