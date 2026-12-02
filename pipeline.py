
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"


def run_python(script, *args):
    path = ROOT / script

    if not path.is_file():
        raise FileNotFoundError(
            f"Required script missing: {path}"
        )

    command = [
        sys.executable,
        str(path),
        *args,
    ]

    print("\n==>", " ".join(command), flush=True)

    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
    )


def run_blender(audio, category, title):
    blender = shutil.which("blender")

    if not blender:
        raise RuntimeError(
            "Blender is not installed. Check daily.yml installation step."
        )

    script = ROOT / "blender_presenter.py"

    if not script.is_file():
        raise FileNotFoundError(script)

    command = [
        blender,
        "--background",
        "--factory-startup",
        "--python",
        str(script),
        "--",
        "--audio",
        str(audio),
        "--category",
        category,
        "--title",
        title,
    ]

    print("\n==> Rendering original 3D animation", flush=True)

    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
    )


def get_story_details():
    story_path = OUTPUT / "story.json"

    if not story_path.is_file():
        raise FileNotFoundError(story_path)

    story = json.loads(
        story_path.read_text(encoding="utf-8")
    )

    if not isinstance(story, dict):
        raise RuntimeError("Story JSON is invalid.")

    title = str(
        story.get("title", "AI Hindi Hub")
    ).strip()

    category = str(
        story.get("genre", "world_trending")
    ).strip()

    allowed = {
        "world_trending",
        "science_space",
        "world_history",
        "technology",
        "viral_stories",
    }

    if category not in allowed:
        category = "world_trending"

    if not title:
        title = "AI Hindi Hub"

    return title, category


def check_required_files():
    required = [
        OUTPUT / "shorts_voice.mp3",
        OUTPUT / "shorts_subtitles.srt",
        OUTPUT / "3d_presenter.mp4",
        OUTPUT / "shorts_video.mp4",
    ]

    for path in required:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(
                f"Required output missing or empty: {path}"
            )


def require_environment_variable(name):
    value = os.getenv(name, "").strip()

    if not value:
        raise RuntimeError(
            f"Missing required GitHub secret or variable: {name}"
        )


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("\n======================================")
    print(" AI HINDI HUB - 3D SHORTS PIPELINE")
    print("======================================\n")

    # 1. Prepare agents and topic plan.
    run_python("install_yt_agent_skills.py")
    run_python("yt_agent_orchestrator.py")
    run_python("content_planner.py")

    # 2. Research-based story and metadata.
    run_python("story_generator.py")
    title, category = get_story_details()

    run_python("metadata_generator.py")

    # 3. Create a short narration.
    run_python("shorts_content_generator.py")

    # 4. Generate the Hindi voice and subtitles.
    run_python(
        "voice_generator.py",
        "--input",
        "output/shorts_script.txt",
        "--output",
        "output/shorts_voice.mp3",
    )

    run_python(
        "subtitle_generator.py",
        "--input",
        "output/shorts_script.txt",
        "--output",
        "output/shorts_subtitles.srt",
    )

    # 5. Render a procedural 3D presenter animation.
    run_blender(
        "output/shorts_voice.mp3",
        category,
        title,
    )

    # 6. Compose vertical Shorts with narration and captions.
    run_python("shorts_video_editor.py")

    check_required_files()

    upload = (
        os.getenv("UPLOAD_TO_YOUTUBE", "false").lower()
        == "true"
    )

    if upload:
        run_python(
            "policy_guard.py",
            "--for-upload",
        )

        publish_at = os.getenv(
            "YOUTUBE_PUBLISH_AT",
            "",
        ).strip()

        if not publish_at:
            raise RuntimeError(
                "YOUTUBE_PUBLISH_AT is required for scheduled publishing."
            )

        privacy = os.getenv(
            "YOUTUBE_PRIVACY_STATUS",
            "private",
        ).strip().lower()

        if privacy != "private":
            raise RuntimeError(
                "Scheduled YouTube publishing requires private visibility."
            )

        require_environment_variable("YOUTUBE_CLIENT_ID")
        require_environment_variable("YOUTUBE_CLIENT_SECRET")
        require_environment_variable("YOUTUBE_REFRESH_TOKEN")

        run_python(
            "youtube_uploader.py",
            "--video",
            "output/shorts_video.mp4",
            "--metadata",
            "output/youtube_metadata.json",
            "--privacy",
            privacy,
            "--publish-at",
            publish_at,
        )
    else:
        run_python("policy_guard.py")

        print(
            "\nYouTube upload skipped. "
            "Generation-only mode is active."
        )

    print("\n======================================")
    print(" 3D SHORTS PIPELINE COMPLETED")
    print("======================================")
    print("Final video: output/shorts_video.mp4")
    print("3D render: output/3d_presenter.mp4")
    print("Voice: output/shorts_voice.mp3")
    print("Subtitles: output/shorts_subtitles.srt")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            f"\nPIPELINE FAILED: {error}",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)
