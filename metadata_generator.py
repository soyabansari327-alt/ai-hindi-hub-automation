
import os
import json
import requests
from pathlib import Path

from yt_agent_prompt import get_agent_instructions

ROOT = Path(__file__).resolve().parent
STORY = ROOT / "output" / "story.json"
OUTPUT = ROOT / "output" / "youtube_metadata.json"

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-3.1-flash-lite"

API_URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)


def load_story():
    if not STORY.is_file():
        raise FileNotFoundError(f"Story not found: {STORY}")

    story = json.loads(STORY.read_text(encoding="utf-8"))

    if not isinstance(story, dict):
        raise ValueError("Story data must be a JSON object.")

    if not story.get("title") or not story.get("scenes"):
        raise ValueError("Story title or scenes are missing.")

    return story


def fallback_metadata(story):
    title = str(story.get("title", "AI Hindi Hub Hindi Story")).strip()
    genre = str(story.get("genre", "Hindi story")).replace("_", " ")
    episode = story.get("episode", 1)

    description = (
        f"{title}\n\n"
        f"AI Hindi Hub ki ek original Hindi {genre} kahani. "
        f"Episode {episode}.\n\n"
        "Aisi aur original Hindi kahaniyon ke liye "
        "AI Hindi Hub ko subscribe karein.\n\n"
        "#AIHindiHub #HindiKahani #HindiStories"
    )

    tags = [
        "AI Hindi Hub",
        "Hindi story",
        "Hindi kahani",
        genre,
        "Hindi animation",
    ]

    metadata = {
        "title": title[:100],
        "description": description[:5000],
        "tags": list(dict.fromkeys(tags))[:20],
        "category_id": "22",
    }

    return metadata


def generate_metadata(story):
    if not API_KEY:
        raise RuntimeError("GEMINI_API_KEY secret is missing.")

    agent_instructions = get_agent_instructions("metadata")

    story_text = json.dumps(
        story,
        ensure_ascii=False,
        indent=2,
    )

    prompt = f"""
You are the YouTube SEO and packaging specialist
for the Hindi entertainment channel AI Hindi Hub.

Use the following YouTube Agent skill instructions:

{agent_instructions}

YOUR TASK:
Create accurate, engaging YouTube metadata for this video.

STORY DATA:
{story_text}

STRICT REQUIREMENTS:

1. Create an attractive and truthful Hindi title.
2. Keep the title within 100 characters.
3. Do not use misleading clickbait.
4. Make the opening description engaging.
5. Naturally include relevant Hindi search phrases.
6. Explain what the actual story is about.
7. Add a clear but non-pushy subscribe invitation.
8. Use relevant hashtags only.
9. Generate up to 20 relevant tags.
10. Do not add unrelated trending keywords.
11. Never claim real events if the story is fictional.
12. Do not use another creator's name as a keyword.
13. Do not include copyrighted character names unless
    they genuinely belong to the supplied original story.
14. Keep metadata suitable for YouTube policies.

RETURN VALID JSON ONLY:

{{
  "title": "Video title",
  "description": "Full video description",
  "tags": ["tag one", "tag two"],
  "category_id": "22"
}}
"""

    response = requests.post(
        API_URL,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": API_KEY,
        },
        json={
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.4,
                "responseMimeType": "application/json",
                "maxOutputTokens": 4096,
            },
        },
        timeout=(20, 120),
    )

    if response.status_code >= 400:
        raise RuntimeError(
            f"Gemini metadata error {response.status_code}: "
            f"{response.text[:1000]}"
        )

    result = response.json()
    candidates = result.get("candidates", [])

    if not candidates:
        raise RuntimeError("Gemini returned no metadata candidate.")

    parts = candidates[0].get("content", {}).get("parts", [])

    generated_text = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
    )

    metadata = json.loads(generated_text)

    if not isinstance(metadata, dict):
        raise ValueError("Generated metadata is not a JSON object.")

    title = metadata.get("title")
    description = metadata.get("description")
    tags = metadata.get("tags")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("Generated title is missing.")

    if not isinstance(description, str) or not description.strip():
        raise ValueError("Generated description is missing.")

    if not isinstance(tags, list):
        raise ValueError("Generated tags must be a list.")

    clean_tags = []

    for tag in tags:
        if isinstance(tag, str) and tag.strip():
            clean_tags.append(tag.strip())

    return {
        "title": title.strip()[:100],
        "description": description.strip()[:5000],
        "tags": list(dict.fromkeys(clean_tags))[:20],
        "category_id": "22",
    }


def main():
    story = load_story()

    print("Generating YouTube Agent SEO metadata...")

    metadata = generate_metadata(story)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        json.dumps(
            metadata,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    print("SUCCESS: YouTube Agent metadata generated.")
    print("Title:", metadata["title"])
    print("Tags:", len(metadata["tags"]))
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()
