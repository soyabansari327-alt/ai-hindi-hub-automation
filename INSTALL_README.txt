# YouTube Agent + policy integration patch

This patch is prepared for `soyabansari327-alt/ai-hindi-hub-automation`.

## Files
- `.github/skills/*/SKILL.md`: 11 workflow skill definitions.
- `install_yt_agent_skills.py`: extracts the original nested skill ZIPs already stored in the repository into `.github/skills/<skill-name>/`, preserving sibling folder layout.
- `policy_guard.py`: conservative metadata/rights/human-review upload gate.
- `rights_manifest.json`: asset-rights evidence template; intentionally starts unapproved.
- `POLICY_COMPLIANCE.md`: channel and video checklist.
- `pipeline.py`: installs skills, renders both formats, creates policy report, blocks upload until gate passes.
- `.github/workflows/daily.yml`: adds a separate manual policy approval input; upload remains false by default.

## Important
This gate is not a Content ID scanner and cannot guarantee copyright safety or monetization. It requires human verification and evidence for every asset. Do not set rights or review flags to true unless they have actually been checked.

## Install
Extract this ZIP locally, then upload/replace its folder contents in the repository using GitHub's web interface. Preserve the existing `phn-yt-agent-skill-file.zip`. Do not enable upload during the first test run.
