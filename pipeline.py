
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(script, *args):
    script_path = ROOT / script

    if not script_path.is_file():
        raise FileNotFoundError(
            f"Required script missing: {script_path}"
        )

    command = [sys.executable, str(script_path), *args]

    print("\n==>", " ".join(command), flush=True)

    subprocess.run(command, cwd=ROOT, check=True)


def main():
    run("install_yt_agent_skills.py")
    run("yt_agent_orchestrator.py")

    # Long-form video production
    run("content_planner.py")
    run("story_generator.py")
    run("voice_generator.py")
    run("subtitle_generator.py")
    run("visual_generator.py")
    run("scene_image_generator.py")
    run("metadata_generator.py")
    run("video_editor.py")

    # Separate Shorts production
    run("shorts_content_generator.py")
    run(
        "voice_generator.py",
        "--input", "output/shorts_script.txt",
        "--output", "output/shorts_voice.mp3"
    )
    run(
        "subtitle_generator.py",
        "--input", "output/shorts_script.txt",
        "--output", "output/shorts_subtitles.srt"
    )
    run("shorts_video_editor.py")

    # YouTube upload remains disabled by default.
    upload = os.getenv(
        "UPLOAD_TO_YOUTUBE", "false"
    ).lower() == "true"

    if upload:
        run("policy_guard.py", "--for-upload")

        privacy = os.getenv(
            "YOUTUBE_PRIVACY_STATUS", "unlisted"
        ).lower()

        if privacy not in {
            "private", "unlisted", "public"
        }:
            raise ValueError(
                "YOUTUBE_PRIVACY_STATUS must be private, unlisted or public"
            )

        run("youtube_uploader.py", "--privacy", privacy)

    else:
        run("policy_guard.py")
        print(
            "\nLong-form video and separate Shorts created. "
            "YouTube upload skipped (safe default)."
        )


if __name__ == "__main__":
    main()
