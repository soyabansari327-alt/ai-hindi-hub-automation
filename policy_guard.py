
#!/usr/bin/env python3

"""Conservative YouTube upload policy and asset-rights gate."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
MANIFEST = ROOT / "rights_manifest.json"
REPORT = OUTPUT / "policy_review.json"


def load_json(path, default):
    if not path.is_file():
        return default

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Cannot read valid JSON from {path}: {error}"
        ) from error


def valid_https_url(value):
    if not isinstance(value, str):
        return False

    parsed = urlparse(value)

    return (
        parsed.scheme == "https"
        and bool(parsed.netloc)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--for-upload", action="store_true")
    args = parser.parse_args()

    errors = []
    warnings = []
    checks = []

    metadata = load_json(
        OUTPUT / "youtube_metadata.json",
        {},
    )

    manifest = load_json(
        MANIFEST,
        {},
    )

    if not isinstance(metadata, dict):
        metadata = {}

    if not isinstance(manifest, dict):
        manifest = {}

    # 1. Validate YouTube metadata.
    title = metadata.get("title", "")
    description = metadata.get("description", "")
    tags = metadata.get("tags", [])

    if not isinstance(title, str) or not title.strip():
        errors.append("Video title is missing.")
    elif len(title) > 100:
        errors.append("Video title exceeds 100 characters.")
    else:
        checks.append("Video title is present and valid.")

    if not isinstance(description, str):
        errors.append("Video description must be text.")

    if (
        not isinstance(tags, list)
        or not all(isinstance(tag, str) for tag in tags)
    ):
        errors.append("Video tags must be a list of text values.")

    suspicious = [
        r"\b100% guaranteed\b",
        r"\bguaranteed income\b",
        r"\bfree subscribers\b",
        r"\binstant monetization\b",
        r"\bno copyright ever\b",
        r"\bcopyright proof\b",
        r"\bcopyright free\b",
    ]

    combined_text = f"{title}\n{description}"

    for pattern in suspicious:
        if re.search(pattern, combined_text, re.I):
            warnings.append(
                "Review potentially misleading or absolute metadata claim."
            )

    # 2. Validate the rights manifest.
    assets = manifest.get("assets", [])

    if not isinstance(assets, list) or not assets:
        errors.append(
            "Rights manifest has no documented assets."
        )
        assets = []

    asset_types = set()

    for index, asset in enumerate(assets, start=1):
        if not isinstance(asset, dict):
            errors.append(
                f"Asset record {index} is not a JSON object."
            )
            continue

        name = asset.get("name", f"Asset {index}")
        asset_type = asset.get("type", "")

        if asset_type:
            asset_types.add(asset_type)

        if asset.get("rights_status") != "cleared":
            errors.append(
                f"{name}: rights_status is not cleared."
            )

        for field in ("source", "rights_basis", "evidence"):
            value = asset.get(field)

            if not isinstance(value, str) or not value.strip():
                errors.append(
                    f"{name}: missing verified {field}."
                )

        if asset.get("commercial_use_allowed") is not True:
            errors.append(
                f"{name}: commercial-use permission is not verified."
            )

        if asset_type == "visuals":
            source_urls = asset.get("source_urls", [])

            if not isinstance(source_urls, list) or not source_urls:
                errors.append(
                    f"{name}: add the exact source page URL for every used video."
                )
            else:
                for url in source_urls:
                    if not valid_https_url(url):
                        errors.append(
                            f"{name}: invalid source URL: {url}"
                        )

    for required_type in ("voice", "visuals"):
        if required_type not in asset_types:
            errors.append(
                f"Rights manifest is missing asset type: {required_type}."
            )

    # 3. Verify that every downloaded visual is documented.
    visual_plan_path = OUTPUT / "visual_plan.json"

    if visual_plan_path.is_file():
        visual_plan = load_json(visual_plan_path, {})
        scenes = (
            visual_plan.get("scenes", [])
            if isinstance(visual_plan, dict)
            else []
        )

        if not isinstance(scenes, list) or not scenes:
            errors.append(
                "Visual plan has no valid scenes."
            )
        else:
            visual_records = [
                asset for asset in assets
                if isinstance(asset, dict)
                and asset.get("type") == "visuals"
            ]

            documented_urls = set()

            for record in visual_records:
                urls = record.get("source_urls", [])

                if isinstance(urls, list):
                    documented_urls.update(
                        url for url in urls
                        if valid_https_url(url)
                    )

            for index, scene in enumerate(scenes, start=1):
                if not isinstance(scene, dict):
                    errors.append(
                        f"Visual scene {index} is invalid."
                    )
                    continue

                video_path = scene.get("video_path")
                page_url = scene.get("video_page_url")
                creator = scene.get("video_creator")
                video_id = scene.get("video_id")

                if not isinstance(video_path, str) or not video_path.strip():
                    errors.append(
                        f"Visual scene {index} has no video file."
                    )

                if not valid_https_url(page_url):
                    errors.append(
                        f"Visual scene {index} has no valid source page URL."
                    )
                elif page_url not in documented_urls:
                    errors.append(
                        f"Visual scene {index} source URL is not listed in rights_manifest.json."
                    )

                if not isinstance(creator, str) or not creator.strip():
                    errors.append(
                        f"Visual scene {index} has no creator information."
                    )

                if not video_id:
                    errors.append(
                        f"Visual scene {index} has no source video ID."
                    )

            if scenes:
                checks.append(
                    f"Checked source records for {len(scenes)} visual scene(s)."
                )
    else:
        warnings.append(
            "Visual plan is not present yet; scene source verification is pending."
        )

    # 4. Optional music must be documented if the file exists.
    music_path = OUTPUT / "background_music.mp3"

    if music_path.is_file():
        if "music" not in asset_types:
            errors.append(
                "Background music exists but has no music rights record."
            )
        else:
            checks.append(
                "Background music rights record is present."
            )
    else:
        checks.append(
            "No background music file found; voice-only audio is allowed."
        )

    # 5. Human review must be completed explicitly.
    review = manifest.get("human_review", {})

    if not isinstance(review, dict):
        review = {}

    required_review = [
        "originality_confirmed",
        "advertiser_friendly_checked",
        "community_guidelines_checked",
        "ai_disclosure_checked",
        "metadata_accurate",
        "approved",
    ]

    for key in required_review:
        if review.get(key) is not True:
            errors.append(
                f"Human review incomplete: {key} must be true."
            )

    # 6. Upload mode requires explicit workflow approval.
    if args.for_upload:
        if os.getenv(
            "YOUTUBE_POLICY_APPROVED",
            "false",
        ).lower() != "true":
            errors.append(
                "Manual workflow policy approval is not enabled."
            )

        if os.getenv(
            "UPLOAD_TO_YOUTUBE",
            "false",
        ).lower() != "true":
            errors.append(
                "YouTube upload flag is not enabled."
            )

    if warnings:
        checks.extend(
            ["WARNING: " + warning for warning in warnings]
        )

    report = {
        "status": "blocked" if errors else "passed",
        "for_upload": args.for_upload,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "limitations": [
            "This automated check cannot prove that a license is valid.",
            "A human must inspect the actual license and evidence for every asset.",
            "A passed report does not guarantee monetization eligibility.",
            "A passed report does not guarantee absence of Content ID claims.",
            "Channel-level reused-content and repetitiveness checks need human review.",
        ],
    }

    OUTPUT.mkdir(parents=True, exist_ok=True)

    REPORT.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2, ensure_ascii=False))

    if errors and args.for_upload:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
