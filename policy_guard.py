#!/usr/bin/env python3
"""Conservative pre-upload gate. It cannot detect all copyright or policy violations."""
import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
MANIFEST = ROOT / "rights_manifest.json"
REPORT = OUTPUT / "policy_review.json"

def load_json(path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--for-upload", action="store_true")
    args = parser.parse_args()

    errors, warnings, checks = [], [], []
    metadata = load_json(OUTPUT / "youtube_metadata.json", {})
    manifest = load_json(MANIFEST, {"assets": [], "human_review": {}})

    title = metadata.get("title", "")
    description = metadata.get("description", "")
    tags = metadata.get("tags", [])

    if not isinstance(title, str) or not title.strip():
        errors.append("Video title is missing.")
    elif len(title) > 100:
        errors.append("Video title exceeds YouTube's 100-character limit.")
    else:
        checks.append("Title exists and is within the character limit.")

    if not isinstance(description, str):
        errors.append("Description must be text.")
    if not isinstance(tags, list) or not all(isinstance(x, str) for x in tags):
        errors.append("Tags must be a list of text values.")

    suspicious = [
        r"\b(100% guaranteed|guaranteed income|free subscribers|instant monetization)\b",
        r"\b(no copyright ever|copyright proof|copyright free)\b"
    ]
    text = f"{title}\n{description}"
    for pattern in suspicious:
        if re.search(pattern, text, re.I):
            warnings.append("Review potentially misleading or absolute claim in metadata.")

    assets = manifest.get("assets", [])
    if not isinstance(assets, list) or not assets:
        errors.append("rights_manifest.json has no documented assets. Add every music, voice, image, footage, and other third-party/generated asset.")
    else:
        for index, asset in enumerate(assets, 1):
            label = asset.get("asset", f"Asset {index}")
            if asset.get("rights_status") != "cleared":
                errors.append(f"{label}: rights_status must be 'cleared' only after human verification.")
            for field in ("source", "rights_basis", "evidence"):
                if not asset.get(field):
                    errors.append(f"{label}: missing {field}.")
        checks.append(f"Reviewed {len(assets)} asset record(s) in rights manifest.")

    review = manifest.get("human_review", {})
    required_review = [
        "originality_confirmed",
        "advertiser_friendly_checked",
        "community_guidelines_checked",
        "ai_disclosure_checked",
        "metadata_accurate",
        "approved"
    ]
    for key in required_review:
        if review.get(key) is not True:
            errors.append(f"Human review not completed: {key} must be true.")

    if args.for_upload:
        if os.getenv("YOUTUBE_POLICY_APPROVED", "false").lower() != "true":
            errors.append("Workflow manual policy approval is not enabled.")
        if os.getenv("UPLOAD_TO_YOUTUBE", "false").lower() != "true":
            errors.append("Upload flag is not enabled.")

    if warnings:
        checks.extend(["WARNING: " + item for item in warnings])

    report = {
        "status": "blocked" if errors else "passed",
        "for_upload": args.for_upload,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "limitations": [
            "This automated gate does not identify every copyright match, Content ID claim, trademark, privacy issue, or YouTube policy violation.",
            "A passed report is not a guarantee of monetization eligibility or copyright clearance.",
            "Channel-level repetitiveness and reused-content eligibility require human review across the channel."
        ]
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if errors and args.for_upload:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
