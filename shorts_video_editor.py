
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"

VIDEO = OUTPUT / "3d_presenter.mp4"
AUDIO = OUTPUT / "shorts_voice.mp3"
SUBTITLES = OUTPUT / "shorts_subtitles.srt"
MUSIC = OUTPUT / "background_music.mp3"
FINAL = OUTPUT / "shorts_video.mp4"

WIDTH = 1080
HEIGHT = 1920
FPS = 30
MAX_DURATION = 58


def run(command):
    try:
        return subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        details = (error.stderr or str(error))[-6000:]
        raise RuntimeError(
            f"FFmpeg error:\n{details}"
        ) from error


def duration(path):
    result = run([
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ])

    value = float(result.stdout.strip())

    if value <= 0:
        raise RuntimeError(f"Invalid media duration: {path}")

    return value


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


def main():
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"{tool} is not installed.")

    for path in (VIDEO, AUDIO, SUBTITLES):
        if not path.is_file():
            raise FileNotFoundError(
                f"Required Shorts file missing: {path}"
            )

    OUTPUT.mkdir(parents=True, exist_ok=True)

    video_duration = duration(VIDEO)
    audio_duration = min(duration(AUDIO), MAX_DURATION)
    final_duration = min(video_duration, audio_duration, MAX_DURATION)

    subtitle_path = escape_filter_path(SUBTITLES)

    video_filter = (
        f"scale={WIDTH}:{HEIGHT}:"
        "force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},"
        "setsar=1,"
        f"fps={FPS},"
        "format=yuv420p,"
        f"subtitles='{subtitle_path}':"
        "force_style='FontName=Noto Sans Devanagari,"
        "FontSize=16,Bold=1,"
        "PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,"
        "BorderStyle=1,Outline=3,Shadow=1,"
        "Alignment=2,MarginV=250'"
    )

    command = [
        "ffmpeg",
        "-y",
        "-i", str(VIDEO),
        "-i", str(AUDIO),
    ]

    use_music = MUSIC.is_file()

    if use_music:
        command.extend([
            "-stream_loop", "-1",
            "-i", str(MUSIC),
        ])

        audio_filter = (
            "[1:a]volume=1.0[voice];"
            "[2:a]volume=0.08,aresample=async=1[music];"
            "[voice][music]amix=inputs=2:"
            "duration=first:dropout_transition=2[aout]"
        )

        command.extend([
            "-filter_complex",
            f"[0:v]{video_filter}[vout];{audio_filter}",
            "-map", "[vout]",
            "-map", "[aout]",
        ])
    else:
        command.extend([
            "-vf", video_filter,
            "-map", "0:v:0",
            "-map", "1:a:0",
        ])

    command.extend([
        "-t", f"{final_duration:.3f}",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-r", str(FPS),
        "-c:a", "aac",
        "-b:a", "160k",
        "-ar", "48000",
        "-movflags", "+faststart",
        str(FINAL),
    ])

    print("Combining 3D animation, voice and subtitles...")
    run(command)

    if not FINAL.is_file() or FINAL.stat().st_size < 10000:
        raise RuntimeError("Final Shorts video was not created.")

    final_seconds = duration(FINAL)

    print("\nSHORTS VIDEO CREATED")
    print("File:", FINAL)
    print("Resolution:", f"{WIDTH}x{HEIGHT}")
    print("FPS:", FPS)
    print("Duration:", round(final_seconds, 2))
    print("Background music:", "Yes" if use_music else "No")
    print("Size:", FINAL.stat().st_size, "bytes")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("SHORTS EDITOR FAILED:", error, file=sys.stderr)
        sys.exit(1)
