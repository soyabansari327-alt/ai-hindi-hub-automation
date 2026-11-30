#!/usr/bin/env python3
"""Install the original nested PHN YouTube Agent skill archives into .github/skills."""
from pathlib import Path
from zipfile import ZipFile, BadZipFile
import io
import re
import sys

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "phn-yt-agent-skill-file.zip"
DEST = ROOT / ".github" / "skills"

def safe_extract(zf, destination):
    destination = destination.resolve()
    for item in zf.infolist():
        target = (destination / item.filename).resolve()
        if target != destination and destination not in target.parents:
            raise ValueError(f"Unsafe path in ZIP: {item.filename}")
    zf.extractall(destination)

def main():
    if not ARCHIVE.is_file():
        raise SystemExit(f"Missing original archive: {ARCHIVE}")
    DEST.mkdir(parents=True, exist_ok=True)
    extracted = []
    with ZipFile(ARCHIVE) as outer:
        for info in outer.infolist():
            if not info.filename.lower().endswith(".zip"):
                continue
            name = Path(info.filename).name
            match = re.match(r"(yt-[a-z0-9-]+)\.zip$", name, re.I)
            if not match:
                continue
            slug = match.group(1).lower()
            with ZipFile(io.BytesIO(outer.read(info))) as nested:
                # Inner archives contain sibling top-level folders (yt-edit, yt-chapters, etc.).
                # Extracting all of them to DEST preserves ../ sibling imports.
                safe_extract(nested, DEST)
                extracted.append(slug)
    expected = {
        "yt-audit","yt-plan","yt-viral","yt-script","yt-package","yt-seo",
        "yt-shorts","yt-edit","yt-chapters","yt-retention","yt-comment"
    }
    missing = sorted(expected - set(extracted))
    if missing:
        raise SystemExit("Skill archives missing: " + ", ".join(missing))
    print(f"Installed {len(extracted)} original skill archives under {DEST}")
    print("Original ZIP retained unchanged.")
    print("Check helper-script dependencies and read each SKILL.md before use.")

if __name__ == "__main__":
    main()
