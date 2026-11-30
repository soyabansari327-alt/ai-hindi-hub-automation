
#!/usr/bin/env python3
"""AI Hindi Hub YouTube Agent skill orchestrator."""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS_ROOT = ROOT / ".github" / "skills"
OUTPUT = ROOT / "output" / "yt_agent_context.json"

EXPECTED = [
    "yt-audit", "yt-plan", "yt-viral", "yt-script",
    "yt-package", "yt-seo", "yt-shorts", "yt-edit",
    "yt-chapters", "yt-retention", "yt-comment"
]

ROLE_MAP = {
    "planning": ["yt-plan", "yt-audit"],
    "story": ["yt-script", "yt-viral", "yt-retention"],
    "metadata": ["yt-package", "yt-seo"],
    "shorts": ["yt-shorts", "yt-viral", "yt-retention"],
    "editing": ["yt-edit", "yt-chapters", "yt-retention"],
    "engagement": ["yt-comment"]
}


def find_skill(slug):
    for path in SKILLS_ROOT.rglob("*"):
        if not path.is_file() or path.name.lower() != "skill.md":
            continue

        parts = [
            re.sub(r"[^a-z0-9]+", "-", p.lower()).strip("-")
            for p in path.parts
        ]

        if slug in parts or any(slug in p for p in parts):
            return path

    return None


def main():
    if not SKILLS_ROOT.is_dir():
        raise RuntimeError("Extracted Agent skills folder missing.")

    loaded = {}

    for slug in EXPECTED:
        path = find_skill(slug)

        if path is None:
            raise RuntimeError(
                f"Missing required skill: {slug}"
            )

        instructions = path.read_text(
            encoding="utf-8"
        ).strip()

        if not instructions:
            raise RuntimeError(
                f"Empty skill instructions: {slug}"
            )

        loaded[slug] = {
            "path": str(path.relative_to(ROOT)),
            "instructions": instructions[:12000]
        }

    roles = {}

    for role, skills in ROLE_MAP.items():
        roles[role] = "\n\n".join(
            f"### {slug}\n{loaded[slug]['instructions']}"
            for slug in skills
        )

    context = {
        "version": 1,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "loaded",
        "skill_count": len(loaded),
        "skills": {
            slug: {"path": item["path"]}
            for slug, item in loaded.items()
        },
        "roles": roles,
        "execution_note": (
            "Skill instructions provide task guidance only. "
            "Project safety, originality, copyright checks "
            "and human approval requirements always take priority."
        )
    }

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = OUTPUT.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(
            context,
            ensure_ascii=False,
            indent=2
        ) + "\n",
        encoding="utf-8"
    )

    temporary.replace(OUTPUT)

    print(
        f"YT Agent integration loaded: "
        f"{len(loaded)}/{len(EXPECTED)} skills"
    )

    for role, skills in ROLE_MAP.items():
        print(f"{role}: {', '.join(skills)}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            f"YT AGENT ERROR: {error}",
            file=sys.stderr
        )
        raise SystemExit(1)
