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


class StoryError(Exception):
    pass


class PermanentGeminiError(StoryError):
    pass


def wait_before_retry(response, attempt):

    retry_after = response.headers.get("Retry-After")

    if retry_after and retry_after.isdigit():
        delay = min(int(retry_after), 60)
    else:
        delay = min(5 * (2 ** (attempt - 1)), 60)

    print(f"Retrying after {delay} seconds...")
    time.sleep(delay)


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
        raise StoryError("No JSON object found in Gemini response")

    return json.loads(text[start:end + 1])


def validate_story(story):

    if not isinstance(story, dict):
        raise StoryError("Story must be a JSON object")

    required = [
        "title",
        "genre",
        "characters",
        "scenes",
        "ending"
    ]

    for field in required:
        if field not in story:
            raise StoryError(f"Missing field: {field}")

    if not isinstance(story["title"], str) or not story["title"].strip():
        raise StoryError("Story title is empty")

    if not isinstance(story["characters"], list):
        raise StoryError("Characters must be a list")

    if len(story["characters"]) < 2:
        raise StoryError("At least 2 characters required")

    if not isinstance(story["scenes"], list):
        raise StoryError("Scenes must be a list")

    if len(story["scenes"]) < 3:
        raise StoryError("At least 3 scenes required")

    for character in story["characters"]:

        if not isinstance(character, dict):
            raise StoryError("Invalid character format")

        if not character.get("name") or not character.get("personality"):
            raise StoryError("Character name/personality missing")

    for scene in story["scenes"]:

        if not isinstance(scene, dict):
            raise StoryError("Invalid scene format")

        if not scene.get("visual_description"):
            raise StoryError("Scene visual description missing")

        dialogues = scene.get("dialogue")

        if not isinstance(dialogues, list) or not dialogues:
            raise StoryError("Scene dialogue must be a non-empty list")

        for dialogue in dialogues:

            if not isinstance(dialogue, dict):
                raise StoryError("Invalid dialogue format")

            if not dialogue.get("speaker") or not dialogue.get("text"):
                raise StoryError("Dialogue speaker/text missing")

    if not isinstance(story["ending"], str) or not story["ending"].strip():
        raise StoryError("Story ending is empty")

    return story


def generate_story(genre="comedy", episode=1):

    if not API_KEY:
        raise StoryError("GEMINI_API_KEY secret is missing")

    prompt = f"""
You are the lead writer of an original Hindi YouTube
entertainment series called AI Hindi Hub.

Create an original, engaging Hindi story.

GENRE: {genre}
EPISODE: {episode}

IMPORTANT RULES:

1. Write natural conversational Hindi.
2. Use original characters with consistent personalities.
3. Include at least 2 recurring characters.
4. Make the opening hook interesting.
5. Create 5 to 7 detailed scenes.
6. Every scene must contain visual descriptions and dialogues.
7. Dialogues must identify the speaker.
8. Include emotion, entertainment and a satisfying ending.
9. Avoid copyrighted characters and copied stories.
10. Make the story suitable for voice-over and video production.
11. Keep character names consistent throughout.
12. Return valid JSON only. No Markdown.

Required JSON structure:

{{
  "title": "Hindi story title",
  "genre": "{genre}",
  "episode": {episode},
  "characters": [
    {{
      "name": "Character name",
      "personality": "Personality description",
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
        }}
      ]
    }}
  ],
  "ending": "Ending and next episode hook"
}}
"""

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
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

        print(f"Story generation attempt {attempt}/{MAX_ATTEMPTS}")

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
                    f"No Gemini candidates returned: "
                    f"{result.get('promptFeedback', {})}"
                )

            candidate = candidates[0]

            finish_reason = candidate.get("finishReason", "UNKNOWN")
            print("Gemini finish reason:", finish_reason)

            if finish_reason == "MAX_TOKENS":
                raise StoryError(
                    "Gemini output was truncated because token limit was reached"
                )

            parts = candidate.get("content", {}).get("parts", [])

            generated_text = "".join(
                part.get("text", "")
                for part in parts
            )

            story = extract_json(generated_text)
            story = validate_story(story)

            return story

        except PermanentGeminiError:
            raise

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as error:

            last_error = str(error)
            print("Network problem:", last_error)

        except (
            json.JSONDecodeError,
            StoryError,
            KeyError,
            TypeError
        ) as error:

            last_error = str(error)
            print("Response validation problem:", last_error)

        except requests.exceptions.RequestException as error:

            last_error = str(error)
            print("Request problem:", last_error)

        if attempt < MAX_ATTEMPTS:
            delay = min(5 * (2 ** (attempt - 1)), 60)
            print(f"Retrying in {delay} seconds...")
            time.sleep(delay)

    raise StoryError(
        f"Story generation failed after {MAX_ATTEMPTS} attempts. "
        f"Last error: {last_error}"
    )


def save_story(story):

    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    final_path = output_dir / "story.json"
    temporary_path = output_dir / "story.tmp"

    with open(temporary_path, "w", encoding="utf-8") as file:

        json.dump(
            story,
            file,
            ensure_ascii=False,
            indent=2
        )

    temporary_path.replace(final_path)

    print("SUCCESS: Valid Hindi story saved.")
    print("Title:", story["title"])
    print("Scenes:", len(story["scenes"]))
    print("Output:", final_path)


if __name__ == "__main__":

    genre = os.environ.get("STORY_GENRE", "comedy")
    episode = int(os.environ.get("STORY_EPISODE", "1"))

    story = generate_story(
        genre=genre,
        episode=episode
    )

    save_story(story)

