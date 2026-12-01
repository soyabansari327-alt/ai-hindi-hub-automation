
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
DEFAULT_MUSIC = ROOT / "output" / "background_music.mp3"

WIDTH = 1080
HEIGHT = 1920
FPS = 30
MAX_DURATION = 58.0
MAX_SCENES = 3
TRANSITION = 0.35
MUSIC_VOLUME = 0.10


def run_command(command):
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        details = (error.stderr or str(error))[-5000:]
        raise RuntimeError(
            f"FFmpeg failed:\n{details}"
        ) from error


def check_tools():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"{tool} is missing.")


def resolve_path(value):
    path = Path(value)

    if not path.is_absolute():
        path = ROOT / path

    return path.resolve()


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
    except (ValueError, TypeError) as error:
        raise RuntimeError(
            f"Cannot read duration: {path}"
        ) from error

    if duration <= 0:
        raise RuntimeError(f"Invalid duration: {path}")

    return duration


def load_scenes(plan_path, audio_duration):
    if not plan_path.is_file():
        raise FileNotFoundError(plan_path)

    plan = json.loads(
        plan_path.read_text(encoding="utf-8")
    )

    scenes = plan.get("scenes", [])

    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("No scenes found in visual plan.")

    selected = []

    for index, scene in enumerate(
        scenes[:MAX_SCENES],
        start=1,
    ):
        if not isinstance(scene, dict):
            raise RuntimeError(f"Scene {index} is invalid.")

        value = scene.get("video_path")

        if not isinstance(value, str) or not value.strip():
            raise RuntimeError(
                f"Moving video missing for Shorts scene {index}."
            )

        video = resolve_path(value)

        if not video.is_file():
            raise FileNotFoundError(video)

        duration = float(scene.get("duration_seconds", 5))

        if duration <= 0:
            raise RuntimeError(
                f"Invalid scene duration: {index}"
            )

        selected.append({
            "video": video,
            "duration": duration,
        })

    if not selected:
        raise RuntimeError("No Shorts scenes available.")

    total = sum(item["duration"] for item in selected)

    scale = audio_duration / total

    for item in selected:
        item["duration"] *= scale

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
    video_filter = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        "setsar=1,"
        f"fps={FPS},"
        "format=yuv420p"
    )

    run_command([
        "ffmpeg",
        "-y",
        "-stream_loop", "-1",
        "-i", str(scene["video"]),
        "-t", f"{scene['duration']:.3f}",
        "-an",
        "-vf", video_filter,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        str(output_path),
    ])

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(
            f"Shorts scene failed: {output_path}"
        )


def build_video_filter(scenes, subtitles):
    if len(scenes) == 1:
        filters = ["[0:v]null[vbase]"]
        current = "[vbase]"
    else:
        filters = []
        current = "[0:v]"
        total_duration = scenes[0]["duration"]

        for index in range(1, len(scenes)):
            transition = min(
                TRANSITION,
                scenes[index - 1]["duration"] / 3,
                scenes[index]["duration"] / 3,
            )

            offset = total_duration - transition
            output_label = f"[xf{index}]"

            filters.append(
                f"{current}[{index}:v]"
                f"xfade=transition=fade:"
                f"duration={transition:.3f}:"
                f"offset={offset:.3f}{output_label}"
            )

            current = output_label
            total_duration += (
                scenes[index]["duration"] - transition
            )

    if subtitles:
        subtitle_path = escape_filter_path(subtitles)

        filters.append(
            f"{current}"
            f"subtitles='{subtitle_path}':"
            "force_style='FontSize=17,Bold=1,"
            "Outline=3,Alignment=2,MarginV=240'"
            "[vfinal]"
        )
    else:
        filters.append(f"{current}null[vfinal]")

    return ";".join(filters)


def render_video(
    visual_plan=DEFAULT_PLAN,
    audio_path=DEFAULT_AUDIO,
    subtitles_path=DEFAULT_SUBTITLES,
    output_path=DEFAULT_OUTPUT,
    music_path=DEFAULT_MUSIC,
):
    check_tools()

    plan = resolve_path(visual_plan)
    audio = resolve_path(audio_path)
    output = resolve_path(output_path)

    if not audio.is_file():
        raise FileNotFoundError(
            f"Shorts voiceover not found: {audio}"
        )

    actual_duration = get_duration(audio)
    duration = min(actual_duration, MAX_DURATION)

    if actual_duration > MAX_DURATION:
        print(
            "WARNING: Audio exceeds 58 seconds. "
            "Shorts output will be limited to 58 seconds."
        )

    scenes = load_scenes(plan, duration)

    subtitles = None

    if subtitles_path:
        candidate = resolve_path(subtitles_path)

        if not candidate.is_file():
            raise FileNotFoundError(candidate)

        subtitles = candidate

    music = None

    if music_path:
        candidate = resolve_path(music_path)

        if candidate.is_file():
            music = candidate
            print("Optional background music found.")
        else:
            print("No background music. Voiceover only.")

    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with tempfile.TemporaryDirectory() as temporary:
        temp = Path(temporary)
        segments = []

        print("Preparing vertical scenes...")

        for index, scene in enumerate(scenes, start=1):
            segment = temp / f"short_scene_{index:02d}.mp4"

            print(
                f"Scene {index}/{len(scenes)} "
                f"{scene['duration']:.1f}s"
            )

            create_scene_segment(scene, segment)
            segments.append(segment)

        filter_graph = build_video_filter(
            scenes,
            subtitles
        )

        command = ["ffmpeg", "-y"]

        for segment in segments:
            command.extend(["-i", str(segment)])

        audio_index = len(segments)
        command.extend(["-i", str(audio)])

        music_index = None

        if music:
            music_index = audio_index + 1
            command.extend([
                "-stream_loop", "-1",
                "-i", str(music)
            ])

        command.extend([
            "-filter_complex",
            filter_graph,
            "-map", "[vfinal]",
        ])

        if music_index is not None:
            audio_filter = (
                f"[{audio_index}:a]volume=1.0[voice];"
                f"[{music_index}:a]volume={MUSIC_VOLUME},"
                "aresample=async=1[music];"
                "[voice][music]amix=inputs=2:"
                "duration=first:dropout_transition=2[aout]"
            )

            command.extend([
                "-filter_complex",
                audio_filter,
                "-map", "[aout]",
            ])
        else:
            command.extend([
                "-map", f"{audio_index}:a:0"
            ])

        command.extend([
            "-t", f"{duration:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "22",
            "-pix_fmt", "yuv420p",
            "-r", str(FPS),
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            str(output),
        ])

        print("Rendering Shorts transitions...")
        run_command(command)

    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("Shorts video was not created.")

    return {
        "output": str(output),
        "size_bytes": output.stat().st_size,
        "scenes": len(scenes),
        "duration": duration,
        "resolution": f"{WIDTH}x{HEIGHT}",
        "music_used": bool(music),
    }


def main():
    parser = argparse.ArgumentParser(
        description="AI Hindi Hub Cinematic Shorts Editor"
    )

    parser.add_argument("--plan", default=str(DEFAULT_PLAN))
    parser.add_argument("--audio", default=str(DEFAULT_AUDIO))
    parser.add_argument("--subtitles", default=str(DEFAULT_SUBTITLES))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--music", default=str(DEFAULT_MUSIC))
    parser.add_argument("--no-subtitles", action="store_true")
    parser.add_argument("--no-music", action="store_true")

    args = parser.parse_args()

    try:
        result = render_video(
            visual_plan=args.plan,
            audio_path=args.audio,
            subtitles_path=(
                None if args.no_subtitles else args.subtitles
            ),
            output_path=args.output,
            music_path=(
                None if args.no_music else args.music
            ),
        )

        print("\nSHORTS VIDEO SUCCESS")
        print("Output:", result["output"])
        print("Scenes:", result["scenes"])
        print("Duration:", result["duration"])
        print("Resolution:", result["resolution"])
        print("Music used:", result["music_used"])
        print("Size:", result["size_bytes"], "bytes")

    except Exception as error:
        print("SHORTS EDITOR ERROR:", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
