
import json
import os
import re
import requests
from pathlib import Path

from yt_agent_prompt import get_agent_instructions

ROOT = Path(__file__).resolve().parent
STORY = ROOT / "output" / "story.json"
OUTPUT = ROOT / "output" / "youtube_metadata.json"

API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = "gemini-3.1-flash-lite"

API_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

CATEGORY_DATA = {
    "world_trending": {
        "name": "World Trending",
        "youtube_category": "25",
        "hashtags": "#WorldNews #GlobalNews #AIHindiHub",
        "tags": ["world news", "global trends", "international news"]
    },
    "science_space": {
        "name": "Science & Space",
        "youtube_category": "28",
        "hashtags": "#Science #Space #NASA #AIHindiHub",
        "tags": ["science", "space", "NASA", "universe", "astronomy"]
    },
    "world_history": {
        "name": "World History",
        "youtube_category": "27",
        "hashtags": "#WorldHistory #History #AIHindiHub",
        "tags": ["world history", "ancient history", "historical facts"]
    },
    "technology": {
        "name": "Technology",
        "youtube_category": "28",
        "hashtags": "#Technology #AI #Innovation #AIHindiHub",
        "tags": ["technology", "artificial intelligence", "innovation"]
    },
    "viral_stories": {
        "name": "Viral Stories",
        "youtube_category": "24",
        "hashtags": "#ViralStories #Trending #AIHindiHub",
        "tags": ["viral stories", "trending topics", "interesting facts"]
    },
}


def load_story():
    if not STORY.is_file():
        raise FileNotFoundError(f"Story not found: {STORY}")

    story = json.loads(
        STORY.read_text(encoding="utf-8")
    )

    if not isinstance(story, dict):
        raise ValueError("Story must be a JSON object.")

    if not story.get("title") or not story.get("scenes"):
        raise ValueError("Story title or scenes are missing.")

    return story


def get_category(story):
    category_id = str(story.get("genre", "viral_stories"))

    return CATEGORY_DATA.get(
        category_id,
        CATEGORY_DATA["viral_stories"]
    )


def get_sources(story):
    sources = story.get("research_sources", [])

    if not isinstance(sources, list):
        return []

    clean_sources = []

    for item in sources:
        if not isinstance(item, dict):
            continue

        title = str(item.get("title", "")).strip()
        source = str(item.get("source", "")).strip()
        url = str(item.get("url", "")).strip()

        if not title and not url:
            continue

        clean_sources.append({
            "title": title,
            "source": source,
            "url": url
        })

    return clean_sources


def make_source_section(sources):
    if not sources:
        return (
            "Research note: This video is an educational "
            "overview. Please verify important claims "
            "using reliable primary sources."
        )

    lines = ["Research sources:"]

    for item in sources[:5]:
        label = item["title"] or item["source"] or "Source"

        if item["url"].startswith("https://"):
            lines.append(f"- {label}: {item['url']}")
        elif item["source"]:
            lines.append(f"- {label} ({item['source']})")

    return "\n".join(lines)


def clean_tags(tags, category):
    result = []
    seen = set()

    if not isinstance(tags, list):
        tags = []

    for tag in tags + category["tags"] + ["AI Hindi Hub", "Hindi"]:
        if not isinstance(tag, str):
            continue

        tag = re.sub(r"\s+", " ", tag).strip()

        if not tag:
            continue

        key = tag.casefold()

        if key not in seen:
            seen.add(key)
            result.append(tag[:100])

        if len(result) >= 20:
            break

    return result


def fallback_metadata(story):
    title = str(story.get("title", "AI Hindi Hub")).strip()
    category = get_category(story)
    sources = get_sources(story)

    description_parts = [
        title,
        "",
        (
            f"AI Hindi Hub par dekhiye {category['name']} "
            "par ek informative Hindi video."
        ),
        "",
        (
            "Is video mein hum topic ko simple Hindi mein "
            "samajhne ki koshish karte hain."
        ),
        "",
        make_source_section(sources),
        "",
        "Aise informative videos ke liye AI Hindi Hub ko subscribe karein.",
        "",
        category["hashtags"],
    ]

    return {
        "title": title[:100],
        "description": "\n".join(description_parts)[:5000],
        "tags": clean_tags([], category),
        "category_id": category["youtube_category"],
    }


def extract_json(text):
    text = str(text or "").strip()

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text)
        text = re.sub(r"```$", "", text).strip()

    start = text.find("{")
    end = text.rfind("}")

    if start < 0 or end < 0:
        raise ValueError("No JSON object in Gemini response.")

    result = json.loads(text[start:end + 1])

    if not isinstance(result, dict):
        raise ValueError("Metadata response is not an object.")

    return result


def generate_metadata(story):
    category = get_category(story)
    sources = get_sources(story)

    if not API_KEY:
        print("Gemini key missing. Using safe fallback.")
        return fallback_metadata(story)

    prompt = f"""
You are the YouTube SEO specialist for AI Hindi Hub.

CATEGORY: {category['name']}

STORY:
{json.dumps(story, ensure_ascii=False, indent=2)}

RESEARCH SOURCES:
{json.dumps(sources, ensure_ascii=False, indent=2)}

TASK:
Create accurate YouTube metadata in natural Hindi.

RULES:
1. Write an engaging title under 100 characters.
2. Do not use misleading clickbait.
3. Explain the actual video topic in the description.
4. Use natural Hindi search keywords.
5. Add a clear subscribe invitation.
6. Add relevant hashtags.
7. Return up to 20 relevant tags.
8. Do not invent facts, dates, statistics or quotes.
9. Do not invent source URLs.
10. Never describe a real-world topic as fictional.
11. Never describe a fictional story as confirmed news.
12. Do not claim that a source confirms something unless
    that information is actually present in the supplied data.
13. Keep the description suitable for YouTube policies.
14. Do not change the category ID.

YOUTUBE CATEGORY ID: {category['youtube_category']}

Return valid JSON only:
{{
  "title": "Hindi video title",
  "description": "Complete Hindi description",
  "tags": ["tag one", "tag two"]
}}
"""

    try:
        prompt += (
            "\n\nYOUTUBE AGENT SEO INSTRUCTIONS:\n"
            + get_agent_instructions("metadata")
        )

        response = requests.post(
            API_URL,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": API_KEY,
            },
            json={
                "contents": [
                    {"parts": [{"text": prompt}]}
                ],
                "generationConfig": {
                    "temperature": 0.35,
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 4096,
                },
            },
            timeout=(20, 120),
        )

        response.raise_for_status()

        data = response.json()
        candidates = data.get("candidates", [])

        if not candidates:
            raise ValueError("Gemini returned no candidates.")

        parts = candidates[0].get(
            "content", {}
        ).get("parts", [])

        generated = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
        )

        metadata = extract_json(generated)

        title = metadata.get("title")
        description = metadata.get("description")
        tags = metadata.get("tags")

        if not isinstance(title, str) or not title.strip():
            raise ValueError("Generated title is invalid.")

        if not isinstance(description, str) or not description.strip():
            raise ValueError("Generated description is invalid.")

        if not isinstance(tags, list):
            tags = []

        # Always append actual source links from the story data.
        source_section = make_source_section(sources)

        if sources:
            description = (
                description.strip()
                + "\n\n"
                + source_section
            )

        if category["hashtags"] not in description:
            description += "\n\n" + category["hashtags"]

        return {
            "title": title.strip()[:100],
            "description": description.strip()[:5000],
            "tags": clean_tags(tags, category),
            "category_id": category["youtube_category"],
        }

    except Exception as error:
        print("Metadata generation issue:", str(error))
        print("Using fallback metadata.")
        return fallback_metadata(story)


def main():
    story = load_story()

    print("Preparing YouTube metadata...")
    print("Category:", get_category(story)["name"])

    metadata = generate_metadata(story)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    temporary = OUTPUT.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    temporary.replace(OUTPUT)

    print("SUCCESS: YouTube metadata created.")
    print("Title:", metadata["title"])
    print("Category ID:", metadata["category_id"])
    print("Tags:", len(metadata["tags"]))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
