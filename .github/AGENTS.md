
# AI Hindi Hub — YouTube Agent Skills

This repository includes the PHN YouTube Agent skill bundle in `phn-yt-agent-skill-file.zip`.

The nested skill archives are extracted by `install_yt_agent_skills.py` into `.github/skills/` at workflow runtime.

## Required Skill Map

- yt-audit: Channel and content audit.
- yt-plan: Content calendar and topic planning.
- yt-viral: Hooks and shareability ideas.
- yt-script: Original scripts and story structure.
- yt-package: Titles and thumbnail concepts.
- yt-seo: Metadata and discoverability.
- yt-shorts: Standalone vertical Shorts.
- yt-edit: Editing and scene direction.
- yt-chapters: Chapters and timestamps.
- yt-retention: Audience retention.
- yt-comment: Audience engagement.

## Project Rules

1. Long videos: landscape 1920x1080.
2. Shorts: vertical 1080x1920.
3. Create original stories, characters and scripts.
4. Track asset sources and usage rights.
5. Never promise guaranteed views or monetization.
6. YouTube upload stays disabled by default.
7. Zero-cash budget: no paid APIs or subscriptions.
8. Never describe placeholder graphics as AI-generated photographs or footage.

## Execution Note

SKILL.md files are agent instructions, not standalone Python programs. GitHub Actions does not automatically execute them. The Python pipeline must explicitly implement the relevant workflow logic.
