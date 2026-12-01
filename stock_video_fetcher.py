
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

# Basic Hindi-to-English visual search vocabulary.
HINDI_MAP = {
    "जंगल": "forest",
    "पेड़": "trees",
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
    "पहाड़": "mountains",
    "घर": "house",
    "सड़क": "road",
    "सड़क": "road",
    "कार": "car",
    "गाड़ी": "vehicle",
    "गाड़ी": "vehicle",
    "आसमान": "sky",
    "बादल": "clouds",
    "अंधेरा": "darkness",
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
    "समय": "time",
    "भविष्य": "future",
    "रोबोट": "robot",
    "मशीन": "machine",
    "मंदिर": "temple",
    "बाजार": "market",
    "बाज़ार": "market",
    "स्कूल": "school",
    "अस्पताल": "hospital",
    "लड़का": "boy",
    "लड़का": "boy",
    "लड़की": "girl",
    "लड़की": "girl",
    "आदमी": "man",
    "औरत": "woman",
    "बच्चा": "child",
    "बच्चे": "children",
    "जानवर": "animal",
    "शेर": "lion",
    "हाथी": "elephant",
    "सांप": "snake",
    "साँप": "snake",
    "भूत": "ghost",
    "डर": "fear",
    "खुशी": "happiness",
    "रोना": "crying",
    "हंसना": "laughing",
    "हँसना": "laughing",
}

STOPWORDS = {
    "और", "लेकिन", "क्योंकि", "था", "थी", "थे", "है", "हैं",
    "एक", "यह", "वह", "उस", "इस", "उन", "इन", "की", "के",
    "का", "को", "से", "पर", "में", "ही", "भी", "तो", "अब",
    "फिर", "जब", "तब", "तक", "बहुत", "सभी", "कुछ", "अपना",
    "अपने", "अपनी", "साथ", "लिए", "होकर", "करके", "उसका",
    "उसकी", "उनका", "उनकी", "जैसे", "जैसा", "जैसी",
    "the", "and", "with", "from", "into", "that", "this",
    "there", "their", "they", "were", "was", "are", "for",
    "his", "her", "she", "him", "then", "when", "where",
    "which", "while", "about", "after", "before", "over",
    "under", "through", "scene", "cinematic", "detailed",
    "visual", "description",
}


def clean(value):
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def build_query(scene):
    source = " ".join([
        clean(scene.get("location")),
        clean(scene.get("visual_description")),
        clean(scene.get("narration")),
    ])

    translated = []

    for hindi, english in HINDI_MAP.items():
        if hindi in source:
            translated.append(english)

    english_words = re.findall(
        r"[a-zA-Z]{3,}",
        source.lower()
    )

    for word in english_words:
        if word not in STOPWORDS and word not in translated:
            translated.append(word)

    # Keep search phrases short and relevant.
    unique = list(dict.fromkeys(translated))
    query = " ".join(unique[:5])

    if not query:
        query = "cinematic dramatic landscape"

    return query[:100]


def cache_path(query):
    digest = hashlib.sha256(
        query.encode("utf-8")
    ).hexdigest()

    return CACHE_DIR / f"{digest}.json"


def get_search_results(query, api_key):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    path = cache_path(query)

    if path.is_file():
        age = time.time() - path.stat().st_mtime

        if age < CACHE_HOURS * 3600:
            try:
                cached = json.loads(
                    path.read_text(encoding="utf-8")
                )
                if isinstance(cached, list):
                    print("Using cached Pixabay results.")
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
            "Pixabay rate limit reached. "
            "Wait before retrying; do not repeatedly request."
        )

    response.raise_for_status()

    data = response.json()
    hits = data.get("hits", [])

    if not isinstance(hits, list):
        raise RuntimeError("Invalid Pixabay API response.")

    path.write_text(
        json.dumps(hits, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return hits


def select_video(hits):
    candidates = []

    for hit in hits:
        if not isinstance(hit, dict):
            continue

        variants = hit.get("videos", {})

        if not isinstance(variants, dict):
            continue

        for quality in ("large", "medium", "small"):
            item = variants.get(quality)

            if not isinstance(item, dict):
                continue

            url = item.get("url")
            width = int(item.get("width", 0) or 0)
            height = int(item.get("height", 0) or 0)
            duration = float(hit.get("duration", 0) or 0)

            if not url or not url.startswith("https://"):
                continue

            if width < 640 or height < 360:
                continue

            if duration < 4:
                continue

            # Prefer larger footage without selecting tiny clips.
            score = (width * height) + min(duration, 60) * 1000

            candidates.append({
                "url": url,
                "width": width,
                "height": height,
                "duration": duration,
                "score": score,
            })

            break

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return candidates[0]


def download_video(url, destination):
    parsed = urlparse(url)

    if parsed.scheme != "https":
        raise RuntimeError("Unsafe video URL rejected.")

    with requests.get(
        url,
        stream=True,
        timeout=TIMEOUT,
    ) as response:
        response.raise_for_status()

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "video" not in content_type and "octet-stream" not in content_type:
            raise RuntimeError(
                "Pixabay returned a non-video download."
            )

        content_length = response.headers.get(
            "Content-Length"
        )

        if content_length:
            if int(content_length) > MAX_DOWNLOAD_MB * 1024 * 1024:
                raise RuntimeError(
                    "Video exceeds the configured download limit."
                )

        temporary = destination.with_suffix(".mp4.tmp")
        total = 0

        try:
            with temporary.open("wb") as file:
                for chunk in response.iter_content(
                    chunk_size=1024 * 256
                ):
                    if not chunk:
                        continue

                    total += len(chunk)

                    if total > MAX_DOWNLOAD_MB * 1024 * 1024:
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


def main():
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError(
            "PIXABAY_API_KEY secret is missing."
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
            f"Maximum supported scenes: {MAX_SCENES}. "
            "Reduce the scene count before downloading."
        )

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    successful = 0
    failures = []

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            failures.append(f"Scene {index}: invalid scene data")
            continue

        destination = (
            VIDEO_DIR / f"scene_{index:02d}.mp4"
        )

        query = build_query(scene)

        print(
            f"\nScene {index}/{len(scenes)}"
        )
        print("Search phrase:", query)

        try:
            hits = get_search_results(query, api_key)
            selected = select_video(hits)

            if not selected:
                raise RuntimeError(
                    "No suitable moving video found."
                )

            download_video(
                selected["url"],
                destination
            )

            relative_path = destination.relative_to(
                ROOT
            ).as_posix()

            scene["video_path"] = relative_path
            scene["video_source"] = "Pixabay"
            scene["video_width"] = selected["width"]
            scene["video_height"] = selected["height"]
            scene["video_duration"] = selected["duration"]
            scene["status"] = "video_ready"

            successful += 1

            print("Downloaded moving video:", relative_path)

        except Exception as error:
            scene["video_path"] = None
            scene["status"] = "video_failed"

            failures.append(
                f"Scene {index}: {error}"
            )

            print("Scene download failed:", error)

    temporary = PLAN_FILE.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(plan, ensure_ascii=False, indent=4),
        encoding="utf-8",
    )

    temporary.replace(PLAN_FILE)

    print("\nPIXABAY VIDEO FETCH SUMMARY")
    print("Successful videos:", successful)
    print("Failed scenes:", len(failures))
    print("Total scenes:", len(scenes))

    if failures:
        for failure in failures:
            print("-", failure)

    if successful == 0:
        raise RuntimeError(
            "No moving videos were downloaded. "
            "Video editing cannot continue."
        )

    if successful != len(scenes):
        raise RuntimeError(
            "Some scenes have no video. "
            "Pipeline stopped to prevent a broken slideshow."
        )

    print("SUCCESS: All scenes have moving video clips.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"PIXABAY FETCHER ERROR: {error}")
        sys.exit(1)
