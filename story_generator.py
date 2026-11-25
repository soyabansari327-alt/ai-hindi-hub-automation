import os
import json
import time
import requests
from pathlib import Path

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-3.1-flash-lite"

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

MAX_ATTEMPTS = 5
TIMEOUT = (20, 90)
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"
PLAN_FILE = OUTPUT_DIR / "content_plan.json"


class StoryError(Exception):
    pass


class PermanentGeminiError(StoryError):
    pass


CATEGORY_INSTRUCTIONS = {
    "comedy": """
Create an entertaining original Hindi comedy story.
Jignesh and Bablu must be recurring main characters.
Introduce supporting characters when useful.
Use natural conversational Hindi and funny situations.
""",
    "horror": """
Create an original Hindi horror, mystery or thriller story.
Build suspense gradually with an engaging opening.
Use atmospheric visual descriptions and a powerful ending.
Avoid unnecessary graphic violence.
""",
    "retro_animation": """
Create an original story suitable for 1980s-inspired
retro animation. Use original characters only.
Describe vintage animation aesthetics, expressive
movements, backgrounds and cinematic scenes.
Never copy copyrighted cartoon characters.
""",
    "emotional": """
Create an emotionally engaging original Hindi story.
Use believable characters, meaningful conflicts,
strong emotional development and a satisfying ending.
""",
}

RESEARCH_CATEGORIES = {
    "world_war",
    "biography",
    "animation_history",
}


def load_plan():
    if not PLAN_FILE.exists():
        raise StoryError(
            "content_plan.json missing. Run content_planner.py first."
        )

    with PLAN_FILE.open("r", encoding="utf-8") as file:
        plan = json.load(file)

    category = plan.get("category")

    if not isinstance(category, dict):
        raise StoryError("Invalid category in content plan.")

    category_id = category.get("id")

    if not isinstance(category_id, str):
        raise StoryError("Category ID missing from content plan.")

    return plan, category_id


def validate_story(story, category_id, episode):

    if not isinstance(story, dict):
        raise StoryError("Story must be a JSON object.")

    required = [
        "title", "genre", "episode",
        "characters", "scenes", "ending"
    ]

    for field in required:
        if field not in story:
            raise StoryError(f"Missing field: {field}")

    if not isinstance(story["title"], str) or not story["title"].strip():
        raise StoryError("Story title is empty.")

    if not isinstance(story["characters"], list):
        raise StoryError("Characters must be a list.")

    if len(story["characters"]) < 2:
        raise StoryError("At least two characters required.")

    if not isinstance(story["scenes"], list):
        raise StoryError("Scenes must be a list.")

    if not 5 <= len(story["scenes"]) <= 7:
        raise StoryError("Story must contain 5 to 7 scenes.")

    for character in story["characters"]:
        if not isinstance(character, dict):
            raise StoryError("Invalid character format.")

        for field in ("name", "personality", "description"):
            if not isinstance(character.get(field), str):
                raise StoryError(f"Character {field} missing.")

            if not character[field].strip():
                raise StoryError(f"Character {field} is empty.")

    for scene in story["scenes"]:
        if not isinstance(scene, dict):
            raise StoryError("Invalid scene format.")

        for field in ("location", "visual_description", "narration"):
            if not isinstance(scene.get(field), str):
                raise StoryError(f"Scene {field} missing.")

            if not scene[field].strip():
                raise StoryError(f"Scene {field} is empty.")

        dialogues = scene.get("dialogue")

        if not isinstance(dialogues, list) or not dialogues:
            raise StoryError("Scene dialogue must be non-empty.")

        for dialogue in dialogues:
            if not isinstance(dialogue, dict):
                raise StoryError("Invalid dialogue format.")

            if not dialogue.get("speaker") or not dialogue.get("text"):
                raise StoryError("Dialogue speaker/text missing.")

    if not isinstance(story["ending"], str) or not story["ending"].strip():
        raise StoryError("Story ending is empty.")

    if story.get("episode") != episode:
        raise StoryError("Generated episode number does not match plan.")

    story["genre"] = category_id

    return story


def extract_json(text):

    text = text.strip()

    if text.startswith("```"):
        lines = [
            line for line in text.splitlines()
            if not line.strip().startswith("```")
        ]
        text = "\n".join(lines).strip()

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise StoryError("No JSON object found in Gemini response.")

    return json.loads(text[start:end + 1])


def build_prompt(category_id, episode):

    if category_id in RESEARCH_CATEGORIES:
        raise StoryError(
            f"{category_id} requires a verified research and "
            "fact-checking system. Generation is safely blocked."
        )

    instructions = CATEGORY_INSTRUCTIONS.get(category_id)

    if not instructions:
        raise StoryError(f"Unsupported category: {category_id}")

    return f"""
You are the lead writer of AI Hindi Hub.

Create a completely original, engaging Hindi story.

CATEGORY: {category_id}
EPISODE: {episode}

CATEGORY INSTRUCTIONS:
{instructions}

GENERAL RULES:
1. Write natural Hindi, not excessive Hinglish.
2. Use consistent original character personalities.
3. Start with a strong opening hook.
4. Create 5 to 7 detailed scenes.
5. Every scene must have visual descriptions,
   Hindi narration and at least 2 dialogues.
6. Identify every dialogue speaker.
7. Maintain continuity throughout the story.
8. Make it suitable for voice-over and video production.
9. Avoid copied stories and copyrighted characters.
10. Give the ending an interesting next-episode hook.

Return valid JSON only, without Markdown.

Required structure:

{{
  "title": "Hindi title",
  "genre": "{category_id}",
  "episode": {episode},
  "characters": [
    {{
      "name": "Character name",
      "personality": "Personality",
      "description": "Visual appearance"
    }}
  ],
  "scenes": [
    {{
      "scene_number": 1,
      "location": "Location",
      "visual_description": "Detailed visual description",
      "narration": "Hindi narration",
      "dialogue": [
        {{
          "speaker": "Character name",
          "text": "Hindi dialogue"
        }},
        {{
          "speaker": "Character name",
          "text": "Hindi dialogue"
        }}
      ]
    }}
  ],
  "ending": "Ending and next episode hook"
}}
"""


def wait_before_retry(response, attempt):

    retry_after = response.headers.get("Retry-After")

    if retry_after and retry_after.isdigit():
        delay = min(int(retry_after), 60)
    else:
        delay = min(5 * (2 ** (attempt - 1)), 60)

    print(f"Retrying after {delay} seconds...")
    time.sleep(delay)


def generate_story(category_id, episode):

    if not API_KEY:
        raise StoryError("GEMINI_API_KEY secret is missing.")

    prompt = build_prompt(category_id, episode)

    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.8,
            "responseMimeType": "application/json",
            "maxOutputTokens": 8192
        }
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY
    }

    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):

        print(f"Generation attempt {attempt}/{MAX_ATTEMPTS}")

        try:
            response = requests.post(
                URL,
                headers=headers,
                json=payload,
                timeout=TIMEOUT
            )

            if response.status_code in RETRYABLE_STATUS:
                last_error = (
                    f"Temporary Gemini HTTP error: "
                    f"{response.status_code}: {response.text[:500]}"
                )

                if attempt < MAX_ATTEMPTS:
                    wait_before_retry(response, attempt)
                    continue

                break

            if response.status_code >= 400:
                raise PermanentGeminiError(
                    f"Gemini HTTP {response.status_code}: "
                    f"{response.text[:1000]}"
                )

            result = response.json()
            candidates = result.get("candidates", [])

            if not candidates:
                raise StoryError(
                    f"No Gemini candidates: "
                    f"{result.get('promptFeedback', {})}"
                )

            candidate = candidates[0]
            finish_reason = candidate.get("finishReason", "UNKNOWN")

            print("Finish reason:", finish_reason)

            if finish_reason == "MAX_TOKENS":
                raise StoryError("Gemini output was truncated.")

            parts = candidate.get("content", {}).get("parts", [])

            generated_text = "".join(
                part.get("text", "") for part in parts
            )

            story = extract_json(generated_text)
            return validate_story(story, category_id, episode)

        except PermanentGeminiError:
            raise

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
            requests.exceptions.RequestException,
            json.JSONDecodeError,
            StoryError,
            KeyError,
            TypeError
        ) as error:

            last_error = str(error)
            print("Generation problem:", last_error)

        if attempt < MAX_ATTEMPTS:
            delay = min(5 * (2 ** (attempt - 1)), 60)
            print(f"Retrying in {delay} seconds...")
            time.sleep(delay)

    raise StoryError(
        f"Generation failed after {MAX_ATTEMPTS} attempts. "
        f"Last error: {last_error}"
    )


def save_story(story):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    final_path = OUTPUT_DIR / "story.json"
    temporary_path = OUTPUT_DIR / "story.tmp"

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(story, file, ensure_ascii=False, indent=2)

    temporary_path.replace(final_path)

    print("SUCCESS: Story saved.")
    print("Title:", story["title"])
    print("Genre:", story["genre"])
    print("Scenes:", len(story["scenes"]))
    print("Output:", final_path)


if __name__ == "__main__":

    try:
        plan, category_id = load_plan()

        episode = int(
            os.environ.get("STORY_EPISODE", plan.get("episode", 1))
        )

        if episode < 1:
            raise StoryError("Episode must be a positive number.")

        print("Selected category:", category_id)

        story = generate_story(category_id, episode)
        save_story(story)

    except Exception as error:
        print(f"STORY GENERATOR ERROR: {error}")
        raise SystemExit(1)
