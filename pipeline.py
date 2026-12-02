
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

    command = [
        sys.executable,
        str(script_path),
        *args,
    ]

    print(
        "\n==>",
        " ".join(command),
        flush=True,
    )

    subprocess.run(
        command,
        cwd=ROOT,
        check=True,
    )


def require_environment_variable(name):
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Missing required GitHub Actions secret or variable: {name}"
        )


def main():
    print("\n========================================")
    print(" AI HINDI HUB - VIDEO AUTOMATION")
    print(" Pixabay Moving Video Pipeline")
    print("========================================\n")

    run("install_yt_agent_skills.py")
    run("yt_agent_orchestrator.py")

    run("content_planner.py")
    run("story_generator.py")
    run("voice_generator.py")
    run("subtitle_generator.py")

    run("visual_generator.py")

    require_environment_variable("PIXABAY_API_KEY")
    run("stock_video_fetcher.py")

    run("metadata_generator.py")
    run("video_editor.py")

    run("shorts_content_generator.py")

    run(
        "voice_generator.py",
        "--input",
        "output/shorts_script.txt",
        "--output",
        "output/shorts_voice.mp3",
    )

    run(
        "subtitle_generator.py",
        "--input",
        "output/shorts_script.txt",
        "--output",
        "output/shorts_subtitles.srt",
    )

    run("shorts_video_editor.py")

    upload = (
        os.getenv(
            "UPLOAD_TO_YOUTUBE",
            "false",
        ).lower() == "true"
    )

    if upload:
        run(
            "policy_guard.py",
            "--for-upload",
        )

        publish_at = os.getenv(
            "YOUTUBE_PUBLISH_AT",
            "",
        ).strip()

        if not publish_at:
            raise RuntimeError(
                "YOUTUBE_PUBLISH_AT is required for scheduled Shorts."
            )

        privacy_status = os.getenv(
            "YOUTUBE_PRIVACY_STATUS",
            "private",
        ).strip().lower()

        if privacy_status != "private":
            raise RuntimeError(
                "Scheduled YouTube publishing requires private visibility."
            )

        run(
            "youtube_uploader.py",
            "--video",
            "output/shorts_video.mp4",
            "--metadata",
            "output/youtube_metadata.json",
            "--privacy",
            privacy_status,
            "--publish-at",
            publish_at,
        )

    else:
        run("policy_guard.py")

        print(
            "\n========================================\n"
            "VIDEO GENERATION COMPLETED\n"
            "========================================\n"
            "Long-form video: output/final_video.mp4\n"
            "Shorts video: output/shorts_video.mp4\n"
            "YouTube upload: SKIPPED (safe default)\n"
        )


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
