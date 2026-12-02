
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests


ROOT = Path(__file__).resolve().parent
PLAN_FILE = ROOT / "output" / "visual_plan.json"
VIDEO_DIR = ROOT / "output" / "scene_videos"
CACHE_DIR = ROOT / "output" / "pixabay_cache"

API_URL = "https://pixabay.com/api/videos/"

MAX_SCENES = 7
MAX_DOWNLOAD_MB = 80
CACHE_HOURS = 24
TIMEOUT = (20, 120)

MAX_DOWNLOAD_BYTES = MAX_DOWNLOAD_MB * 1024 * 1024

HINDI_MAP = {
    "जंगल": "forest",
    "पेड़": "trees",
    "गांव": "village",
    "गाँव": "village",
    "शहर": "city",
    "रात": "night",
    "दिन": "day",
    "बारिश": "rain",
    "आग": "fire",
    "पानी": "water",
    "समुद्र": "ocean",
    "पहाड़": "mountains",
    "घर": "house",
    "सड़क": "road",
    "कार": "car",
    "गाड़ी": "vehicle",
    "आसमान": "sky",
    "बादल": "clouds",
    "खेत": "farmland",
    "नदी": "river",
    "किला": "castle",
    "युद्ध": "war",
    "सैनिक": "soldier",
    "अंतरिक्ष": "space",
    "ग्रह": "planet",
    "चांद": "moon",
    "चाँद": "moon",
    "तारे": "stars",
    "रोबोट": "robot",
    "मशीन": "machine",
    "मंदिर": "temple",
    "बाजार": "market",
    "बाज़ार": "market",
    "अस्पताल": "hospital",
    "जानवर": "animal",
    "शेर": "lion",
    "हाथी": "elephant",
    "सांप": "snake",
    "साँप": "snake",
    "भूत": "ghost",
    "विमान": "airplane",
    "हवाई": "airplane",
    "समाचार": "news",
    "वैज्ञानिक": "scientist",
    "प्रयोगशाला": "laboratory",
    "कंप्यूटर": "computer",
    "मोबाइल": "smartphone",
    "उपग्रह": "satellite",
    "मंगल": "mars",
    "चंद्रमा": "moon",
    "समय": "clock",
    "भविष्य": "futuristic technology",
}

STOPWORDS = {
    "the", "and", "with", "from", "into", "that", "this",
    "there", "their", "they", "were", "was", "are", "for",
    "his", "her", "she", "him", "then", "when", "where",
    "which", "while", "about", "after", "before", "over",
    "under", "through", "scene", "cinematic", "detailed",
    "visual", "description", "shot", "camera", "style",
    "high", "quality", "professional", "dramatic",
    "एक", "और", "लेकिन", "क्योंकि", "था", "थी", "थे",
    "है", "हैं", "यह", "वह", "उस", "इस", "की", "के",
    "का", "को", "से", "पर", "में", "ही", "भी", "तो",
    "अब", "फिर", "जब", "तब", "बहुत", "सभी", "कुछ",
}


def clean(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def make_query(scene):
    visual = clean(scene.get("visual_description"))
    location = clean(scene.get("location"))
    narration = clean(scene.get("narration"))

    source = f"{visual} {location}".strip()

    if not source:
        source = narration

    translated = []

    for hindi, english in HINDI_MAP.items():
        if hindi in source:
            translated.extend(english.split())

    english_words = re.findall(
        r"[a-zA-Z]{3,}",
        source.lower()
    )

    useful_words = [
        word for word in english_words
        if word not in STOPWORDS
    ]

    combined = translated + useful_words
    unique = list(dict.fromkeys(combined))

    query = " ".join(unique[:5])

    if not query:
        query = "cinematic nature landscape"

    return query[:90]


def get_cache_path(query):
    digest = hashlib.sha256(
        query.encode("utf-8")
    ).hexdigest()

    return CACHE_DIR / f"{digest}.json"


def get_results(query, api_key):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = get_cache_path(query)

    if path.is_file():
        age = time.time() - path.stat().st_mtime

        if age < CACHE_HOURS * 3600:
            try:
                cached = json.loads(
                    path.read_text(encoding="utf-8")
                )

                if isinstance(cached, list):
                    print("Using cached Pixabay search.")
                    return cached

            except (OSError, json.JSONDecodeError):
                pass

    response = requests.get(
        API_URL,
        params={
            "key": api_key,
            "q": query,
            "per_page": 20,
            "safesearch": "true",
            "order": "popular",
        },
        timeout=TIMEOUT,
    )

    if response.status_code == 429:
        raise RuntimeError(
            "Pixabay rate limit reached. Wait before retrying."
        )

    response.raise_for_status()

    hits = response.json().get("hits", [])

    if not isinstance(hits, list):
        raise RuntimeError("Invalid Pixabay response.")

    path.write_text(
        json.dumps(hits, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return hits


def tag_score(hit, query):
    tags = clean(hit.get("tags", "")).lower()
    query_words = set(query.lower().split())
    tag_words = set(re.findall(r"[a-zA-Z]{3,}", tags))

    if not query_words:
        return 0

    matches = query_words.intersection(tag_words)
    return len(matches)


def select_video(hits, query, used_ids):
    candidates = []

    for hit in hits:
        if not isinstance(hit, dict):
            continue

        video_id = str(hit.get("id", ""))

        if video_id and video_id in used_ids:
            continue

        variants = hit.get("videos", {})

        if not isinstance(variants, dict):
            continue

        duration = float(hit.get("duration", 0) or 0)

        if duration < 4:
            continue

        relevance = tag_score(hit, query)

        for quality in ("large", "medium", "small"):
            item = variants.get(quality)

            if not isinstance(item, dict):
                continue

            url = item.get("url", "")
            width = int(item.get("width", 0) or 0)
            height = int(item.get("height", 0) or 0)
            size = int(item.get("size", 0) or 0)

            if not isinstance(url, str):
                continue

            if not url.startswith("https://"):
                continue

            if width < 640 or height < 360:
                continue

            if size > MAX_DOWNLOAD_BYTES:
                print(
                    f"Skipping oversized {quality} video: "
                    f"{size / (1024 * 1024):.1f} MB"
                )
                continue

            resolution_score = width * height

            score = (
                relevance * 1000000
                + resolution_score
                + min(duration, 60) * 1000
            )

            candidates.append({
                "url": url,
                "width": width,
                "height": height,
                "duration": duration,
                "size": size,
                "quality": quality,
                "score": score,
                "id": video_id,
                "tags": clean(hit.get("tags", "")),
                "page_url": clean(hit.get("pageURL", "")),
                "creator": clean(hit.get("user", "")),
            })

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return candidates


def download_video(url, destination):
    if urlparse(url).scheme != "https":
        raise RuntimeError("Unsafe video URL rejected.")

    temporary = destination.with_suffix(".mp4.tmp")
    total = 0

    try:
        with requests.get(
            url,
            stream=True,
            timeout=TIMEOUT,
        ) as response:
            response.raise_for_status()

            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            if (
                "video" not in content_type
                and "octet-stream" not in content_type
            ):
                raise RuntimeError(
                    "Pixabay returned a non-video file."
                )

            content_length = response.headers.get(
                "Content-Length"
            )

            if content_length:
                if int(content_length) > MAX_DOWNLOAD_BYTES:
                    raise RuntimeError(
                        "Video exceeds the download size limit."
                    )

            with temporary.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=256 * 1024
                ):
                    if not chunk:
                        continue

                    total += len(chunk)

                    if total > MAX_DOWNLOAD_BYTES:
                        raise RuntimeError(
                            "Video exceeded the download size limit."
                        )

                    file.write(chunk)

        if total == 0:
            raise RuntimeError("Downloaded video is empty.")

        temporary.replace(destination)

    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise


def download_with_fallback(candidates, destination):
    errors = []

    for number, candidate in enumerate(candidates, start=1):
        quality = candidate["quality"]

        print(
            f"Trying video option {number}/{len(candidates)} "
            f"({quality}, {candidate['width']}x{candidate['height']})"
        )

        try:
            download_video(
                candidate["url"],
                destination
            )

            print(f"Download successful using {quality} quality.")
            return candidate

        except Exception as error:
            message = str(error)
            errors.append(f"{quality}: {message}")

            print(
                f"Download failed for {quality}: {message}"
            )

    if errors:
        raise RuntimeError(
            "All available video options failed. "
            + " | ".join(errors[-5:])
        )

    raise RuntimeError("No usable video candidates found.")


def main():
    api_key = os.environ.get(
        "PIXABAY_API_KEY", ""
    ).strip()

    if not api_key:
        raise RuntimeError(
            "PIXABAY_API_KEY GitHub secret is missing."
        )

    if not PLAN_FILE.is_file():
        raise FileNotFoundError(
            f"Visual plan not found: {PLAN_FILE}"
        )

    plan = json.loads(
        PLAN_FILE.read_text(encoding="utf-8")
    )

    scenes = plan.get("scenes", [])

    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("No scenes found in visual plan.")

    if len(scenes) > MAX_SCENES:
        raise RuntimeError(
            f"Maximum supported scenes: {MAX_SCENES}."
        )

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    used_ids = set()
    failures = []
    successful = 0

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            failures.append(f"Scene {index}: invalid data")
            continue

        destination = (
            VIDEO_DIR / f"scene_{index:02d}.mp4"
        )

        query = make_query(scene)

        print(f"\nScene {index}/{len(scenes)}")
        print("Visual search:", query)

        try:
            hits = get_results(query, api_key)

            candidates = select_video(
                hits,
                query,
                used_ids
            )

            if not candidates:
                raise RuntimeError(
                    "No relevant unused HD video found."
                )

            selected = download_with_fallback(
                candidates,
                destination
            )

            relative_path = destination.relative_to(
                ROOT
            ).as_posix()

            scene["video_path"] = relative_path
            scene["video_source"] = "Pixabay"
            scene["video_id"] = selected["id"]
            scene["video_tags"] = selected["tags"]
            scene["video_page_url"] = selected["page_url"]
            scene["video_creator"] = selected["creator"]
            scene["video_width"] = selected["width"]
            scene["video_height"] = selected["height"]
            scene["video_duration"] = selected["duration"]
            scene["video_quality"] = selected["quality"]
            scene["search_query"] = query
            scene["status"] = "video_ready"

            if selected["id"]:
                used_ids.add(selected["id"])

            successful += 1

            print("Video ready:", relative_path)
            print("Pixabay creator:", selected["creator"])
            print("Selected quality:", selected["quality"])

        except Exception as error:
            scene["video_path"] = None
            scene["status"] = "video_failed"

            failures.append(
                f"Scene {index}: {error}"
            )

            print("Scene failed:", error)

    temporary = PLAN_FILE.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(plan, ensure_ascii=False, indent=4),
        encoding="utf-8",
    )

    temporary.replace(PLAN_FILE)

    print("\nPIXABAY VIDEO REPORT")
    print("Successful:", successful)
    print("Failed:", len(failures))
    print("Total scenes:", len(scenes))

    for failure in failures:
        print("-", failure)

    if successful != len(scenes):
        raise RuntimeError(
            "Some scenes do not have moving footage. "
            "Pipeline stopped."
        )

    print("SUCCESS: Every scene has a selected video.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("PIXABAY FETCHER ERROR:", error)
        sys.exit(1)
