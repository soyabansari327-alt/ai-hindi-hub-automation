import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def run(script, *args):
    command = [sys.executable, str(ROOT / script), *args]
    print("\n==>", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)

def main():
    run("content_planner.py")
    run("story_generator.py")
    run("voice_generator.py")
    run("subtitle_generator.py")
    run("visual_generator.py")
    run("scene_image_generator.py")
    run("metadata_generator.py")
    run("video_editor.py")

    if os.getenv("UPLOAD_TO_YOUTUBE", "false").lower() == "true":
        privacy = os.getenv("YOUTUBE_PRIVACY_STATUS", "unlisted").lower()
        if privacy not in {"private", "unlisted", "public"}:
            raise ValueError("YOUTUBE_PRIVACY_STATUS must be private, unlisted or public")
        run("youtube_uploader.py", "--privacy", privacy)
    else:
        print("\nVideo created. YouTube upload skipped.")

if __name__ == "__main__":
    main()
