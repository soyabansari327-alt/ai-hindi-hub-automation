
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output" / "worldwide_research.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; WorldwideResearchBot/1.0)"
}

# Worldwide Google Trends regions
REGIONS = {
    "United States": "US",
    "United Kingdom": "GB",
    "India": "IN",
    "Japan": "JP",
    "South Korea": "KR",
    "China": "CN",
    "Germany": "DE",
    "France": "FR",
    "Brazil": "BR",
    "Australia": "AU",
    "Canada": "CA"
}

# Topic discovery categories
CATEGORY_QUERIES = {
    "Science & Space": [
        "NASA latest discoveries",
        "black holes and galaxies",
        "planet discoveries",
        "universe mysteries",
        "alien life scientific discoveries",
        "James Webb telescope discoveries",
        "space exploration"
    ],
    "World History": [
        "ancient civilizations mysteries",
        "lost cities archaeological discoveries",
        "world history mysteries",
        "ancient wars and empires",
        "historical unexplained events"
    ],
    "Technology": [
        "latest artificial intelligence news",
        "robotics future technology",
        "future inventions",
        "space technology",
        "AI breakthroughs"
    ],
    "Viral Stories": [
        "world shocking discoveries",
        "unexplained mysteries",
        "strange events around the world",
        "global viral stories",
        "incredible real life stories"
    ]
}

# Additional RSS discovery sources
RSS_SOURCES = {
    "NASA": "https://www.nasa.gov/feed/",
    "NASA Image of the Day": "https://www.nasa.gov/feeds/iotd-feed/",
    "ScienceDaily Space": "https://www.sciencedaily.com/rss/space_time.xml",
    "ScienceDaily Technology": "https://www.sciencedaily.com/rss/top/technology.xml",
    "ScienceDaily Archaeology": "https://www.sciencedaily.com/rss/top/archaeology.xml"
}

YOUTUBE_LIMIT_PER_CATEGORY = 5
MAX_YOUTUBE_SEARCHES = 25
REQUEST_TIMEOUT = 25


def fetch_xml(url):
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return ET.fromstring(response.content)
    except Exception as error:
        print("RSS warning:", url, error)
        return None


def get_google_trends():
    results = []

    for region_name, region_code in REGIONS.items():
        url = (
            "https://trends.google.com/trending/rss"
            f"?geo={region_code}"
        )

        root = fetch_xml(url)

        if root is None:
            continue

        namespace = {
            "ht": "https://trends.google.com/trending/rss"
        }

        for item in root.findall(".//item")[:15]:
            title = (item.findtext("title") or "").strip()

            if not title:
                continue

            traffic = item.findtext(
                "ht:approx_traffic",
                default="",
                namespaces=namespace
            )

            results.append({
                "topic": title,
                "region": region_name,
                "region_code": region_code,
                "traffic": traffic,
                "source": "Google Trends"
            })

        print("Trends checked:", region_name)

    return results


def get_rss_discoveries():
    discoveries = []

    for source_name, url in RSS_SOURCES.items():
        root = fetch_xml(url)

        if root is None:
            continue

        # Standard RSS format
        items = root.findall(".//item")

        # Atom feed fallback
        if not items:
            items = root.findall(
                ".//{http://www.w3.org/2005/Atom}entry"
            )

        for item in items[:15]:
            title = (
                item.findtext("title")
                or item.findtext(
                    "{http://www.w3.org/2005/Atom}title"
                )
                or ""
            ).strip()

            link = (
                item.findtext("link")
                or ""
            ).strip()

            if not link:
                atom_link = item.find(
                    "{http://www.w3.org/2005/Atom}link"
                )
                if atom_link is not None:
                    link = atom_link.attrib.get("href", "")

            if title:
                discoveries.append({
                    "topic": title,
                    "source": source_name,
                    "url": link
                })

    return discoveries


def get_youtube_videos(query):
    videos = []

    try:
        command = [
            sys.executable,
            "-m",
            "yt_dlp",
            "--flat-playlist",
            "--dump-json",
            "--no-warnings",
            "--playlist-end",
            str(YOUTUBE_LIMIT_PER_CATEGORY),
            f"ytsearch{YOUTUBE_LIMIT_PER_CATEGORY}:{query}"
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            print("YouTube warning:", query)
            return []

        for line in result.stdout.splitlines():
            try:
                item = json.loads(line)

                title = item.get("title", "")
                video_id = item.get("id", "")

                if not title:
                    continue

                duration = item.get("duration")

                if duration is None:
                    video_format = "Duration unavailable"
                elif duration <= 60:
                    video_format = "Short-form candidate"
                else:
                    video_format = "Long-form candidate"

                videos.append({
                    "title": title,
                    "channel": item.get("channel", ""),
                    "channel_id": item.get("channel_id", ""),
                    "url": (
                        item.get("webpage_url")
                        or (
                            f"https://www.youtube.com/watch?v={video_id}"
                            if video_id else ""
                        )
                    ),
                    "views": item.get("view_count"),
                    "duration_seconds": duration,
                    "format": video_format
                })

            except json.JSONDecodeError:
                continue

    except Exception as error:
        print("YouTube research error:", query, error)

    return videos


def build_category_research():
    research = {}
    search_count = 0

    for category, queries in CATEGORY_QUERIES.items():
        research[category] = []

        for query in queries:
            if search_count >= MAX_YOUTUBE_SEARCHES:
                break

            videos = get_youtube_videos(query)
            search_count += 1

            research[category].append({
                "search_query": query,
                "youtube_examples": videos
            })

            print("YouTube researched:", query)

    return research


def build_global_topic_list(trends, discoveries):
    combined = []
    seen = set()

    for item in trends + discoveries:
        topic = item.get("topic", "").strip()
        key = topic.lower()

        if not topic or key in seen:
            continue

        seen.add(key)
        combined.append(item)

    return combined


def main():
    print("Starting Worldwide Research Agent...")

    print("1. Collecting global trends...")
    trends = get_google_trends()

    print("2. Collecting science and news discoveries...")
    discoveries = get_rss_discoveries()

    print("3. Researching YouTube formats and examples...")
    category_research = build_category_research()

    print("4. Combining worldwide topics...")
    global_topics = build_global_topic_list(
        trends,
        discoveries
    )

    data = {
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "research_type": "Worldwide and Universe Research",

        "regions_checked": REGIONS,

        "categories": [
            "World Trending",
            "Science & Space",
            "World History",
            "Technology",
            "Viral Stories",
            "YouTube Research"
        ],

        "world_trending": trends,

        "science_history_news_discoveries": discoveries,

        "category_research": category_research,

        "all_discovered_topics": global_topics,

        "research_notes": [
            "Google Trends are discovery signals, not verified viral rankings.",
            "YouTube search results are examples, not guaranteed popularity rankings.",
            "View counts may be unavailable in search results.",
            "RSS sources may occasionally be unavailable.",
            "Europe is represented through individual European countries."
        ]
    }

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("\nWORLDWIDE RESEARCH COMPLETED")
    print("Regions:", len(REGIONS))
    print("Global trend topics:", len(trends))
    print("RSS discoveries:", len(discoveries))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
