
import os
import json
import time
import requests
from pathlib import Path

from yt_agent_prompt import get_agent_instructions

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-3.1-flash-lite"

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

MAX_ATTEMPTS = 5
TIMEOUT = (20, 120)
MAX_OUTPUT_TOKENS = 16384

RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"
PLAN_FILE = OUTPUT_DIR / "content_plan.json"
OUTPUT_FILE = OUTPUT_DIR / "story.json"


class StoryError(Exception):
    pass


class PermanentGeminiError(StoryError):
    pass


CATEGORY_INSTRUCTIONS = {
    "comedy": """
Create original Hindi comedy stories.

MANDATORY MAIN CHARACTERS:
1. Jignesh
2. Bablu

Their names MUST appear exactly as "Jignesh" and "Bablu"
in the characters array.

Do not translate, transliterate, rename or omit them.

Both characters must actively participate in the story.
Both must speak in the dialogues.

Keep their personalities and relationship consistent
across all episodes.

Introduce new supporting characters when useful.
Use natural conversational Hindi, funny situations,
clever jokes and entertaining twists.
""",

    "horror": """
Create original Hindi horror, mystery and thriller stories.
Build suspense gradually.
Use atmospheric descriptions, mysterious events
and a powerful climax.
Avoid unnecessary graphic violence.
""",

    "retro_animation": """
Create original stories inspired by the visual atmosphere
of 1980s animation.
Use original characters, expressive movements,
colorful backgrounds and cinematic scenes.
Never copy copyrighted cartoon characters.
""",

    "emotional": """
Create original emotionally engaging Hindi stories.
Use believable characters, meaningful conflicts,
natural conversations and satisfying emotional endings.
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
            "content_plan.json missing. "
            "Run content_planner.py first."
        )

    try:
        with PLAN_FILE.open("r", encoding="utf-8") as file:
            plan = json.load(file)

    except (json.JSONDecodeError, OSError) as error:
        raise StoryError(f"Cannot read content plan: {error}")

    if not isinstance(plan, dict):
        raise StoryError("Content plan must be a JSON object.")

    category = plan.get("category")

    if not isinstance(category, dict):
        raise StoryError("Invalid category in content plan.")

    category_id = category.get("id")

    if not isinstance(category_id, str) or not category_id.strip():
        raise StoryError("Category ID missing from content plan.")

    return plan, category_id.strip()


def extract_json(text):

    if not isinstance(text, str) or not text.strip():
        raise StoryError("Gemini returned empty text.")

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

    try:
        result = json.loads(text[start:end + 1])

    except json.JSONDecodeError as error:
        raise StoryError(f"Invalid generated JSON: {error}")

    if not isinstance(result, dict):
        raise StoryError("Generated JSON must be an object.")

    return result


def validate_story(story, category_id, episode):

    if not isinstance(story, dict):
        raise StoryError("Story must be a JSON object.")

    required_fields = [
        "title",
        "genre",
        "episode",
        "characters",
        "scenes",
        "ending",
    ]

    for field in required_fields:
        if field not in story:
            raise StoryError(f"Missing story field: {field}")

    if not isinstance(story["title"], str):
        raise StoryError("Invalid story title.")

    if not story["title"].strip():
        raise StoryError("Story title is empty.")

    if not isinstance(story["characters"], list):
        raise StoryError("Characters must be a list.")

    if len(story["characters"]) < 2:
        raise StoryError("At least two characters required.")

    if not isinstance(story["scenes"], list):
        raise StoryError("Scenes must be a list.")

    if not 5 <= len(story["scenes"]) <= 7:
        raise StoryError("Story must contain 5 to 7 scenes.")

    character_names = set()

    for character in story["characters"]:

        if not isinstance(character, dict):
            raise StoryError("Invalid character format.")

        for field in ("name", "personality", "description"):

            value = character.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(
                    f"Character field missing or empty: {field}"
                )

        character_names.add(character["name"].strip())

    if len(character_names) != len(story["characters"]):
        raise StoryError("Duplicate character names detected.")

    if category_id == "comedy":

        normalized_names = {
            name.casefold() for name in character_names
        }

        required_names = {"jignesh", "bablu"}

        missing_names = required_names - normalized_names

        if missing_names:
            raise StoryError(
                "Comedy stories must include Jignesh and Bablu. "
                f"Missing: {', '.join(sorted(missing_names))}"
            )

    dialogue_speakers = set()

    for index, scene in enumerate(story["scenes"], start=1):

        if not isinstance(scene, dict):
            raise StoryError("Invalid scene format.")

        if scene.get("scene_number") != index:
            raise StoryError(
                f"Incorrect scene number. Expected {index}."
            )

        for field in (
            "location",
            "visual_description",
            "narration",
        ):

            value = scene.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(
                    f"Scene {index}: invalid {field}."
                )

        dialogues = scene.get("dialogue")

        if not isinstance(dialogues, list) or len(dialogues) < 2:
            raise StoryError(
                f"Scene {index} must contain at least 2 dialogues."
            )

        for dialogue in dialogues:

            if not isinstance(dialogue, dict):
                raise StoryError("Invalid dialogue format.")

            speaker = dialogue.get("speaker")
            dialogue_text = dialogue.get("text")

            if not isinstance(speaker, str) or not speaker.strip():
                raise StoryError("Dialogue speaker is missing.")

            if not isinstance(dialogue_text, str) or not dialogue_text.strip():
                raise StoryError("Dialogue text is missing.")

            speaker = speaker.strip()

            if speaker not in character_names:
                raise StoryError(
                    f"Unknown dialogue speaker: {speaker}"
                )

            dialogue_speakers.add(speaker.casefold())

    if category_id == "comedy":

        required_speakers = {"jignesh", "bablu"}

        missing_speakers = required_speakers - dialogue_speakers

        if missing_speakers:
            raise StoryError(
                "Both Jignesh and Bablu must speak in the story. "
                f"Missing speakers: {', '.join(sorted(missing_speakers))}"
            )

    if not isinstance(story["ending"], str):
        raise StoryError("Invalid story ending.")

    if not story["ending"].strip():
        raise StoryError("Story ending is empty.")

    if story["episode"] != episode:
        raise StoryError("Episode number does not match content plan.")

    story["genre"] = category_id

    return story


def build_prompt(category_id, episode):

    if category_id in RESEARCH_CATEGORIES:
        raise StoryError(
            f"{category_id} requires a verified research "
            "and fact-checking system. Generation blocked safely."
        )

    instructions = CATEGORY_INSTRUCTIONS.get(category_id)

    if not instructions:
        raise StoryError(
            f"Unsupported category: {category_id}"
        )

    comedy_rules = ""

    if category_id == "comedy":

        comedy_rules = """
CRITICAL COMEDY REQUIREMENTS:

The characters array MUST contain these two exact objects:

{
  "name": "Jignesh",
  "personality": "Funny, clever and expressive",
  "description": "Original consistent visual appearance"
}

{
  "name": "Bablu",
  "personality": "Funny, innocent and entertaining",
  "description": "Original consistent visual appearance"
}

Both must be included before any other supporting characters.

IMPORTANT:
- Use exact English spellings Jignesh and Bablu.
- Both must appear in the actual scenes.
- Both must speak at least one dialogue.
- Use their exact names as dialogue speakers.
- Do not use Hindi transliteration in the name field.
- Never replace either character with another character.
"""

    return f"""
You are the professional lead writer of AI Hindi Hub.

Create a completely original, engaging Hindi story.

CHANNEL: AI Hindi Hub
CATEGORY: {category_id}
EPISODE: {episode}

CATEGORY INSTRUCTIONS:

{instructions}

{comedy_rules}

STORY RULES:

1. Write natural Hindi in Devanagari script.
2. Create original stories and supporting characters.
3. Keep character names and personalities consistent.
4. Start with a powerful opening hook.
5. Create exactly 5 to 7 detailed scenes.
6. Every scene must have at least 2 dialogues.
7. Every scene must have a location.
8. Every scene must have detailed visual descriptions.
9. Every scene must have Hindi narration.
10. Identify every dialogue speaker correctly.
11. Every dialogue speaker must exist in characters.
12. Maintain story continuity.
13. Make the story suitable for AI voice-over.
14. Make visual descriptions suitable for AI video generation.
15. Avoid copyrighted characters and copied stories.
16. Give the ending a meaningful conclusion.
17. Add an interesting next-episode hook.
18. Episode number must be exactly {episode}.
19. Do not include explanations outside JSON.

Return valid JSON only.

REQUIRED JSON STRUCTURE:

{{
  "title": "Hindi story title",
  "genre": "{category_id}",
  "episode": {episode},
  "characters": [
    {{
      "name": "Character name",
      "personality": "Character personality",
      "description": "Visual appearance"
    }}
  ],
  "scenes": [
    {{
      "scene_number": 1,
      "location": "Scene location",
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
  "ending": "Story ending and next episode hook"
}}

Remember: Follow every category-specific requirement.
Return the complete JSON, not a shortened example.
"""


def retry_delay(response, attempt):

    retry_after = response.headers.get("Retry-After", "")

    try:
        delay = int(retry_after)
        delay = max(1, min(delay, 60))

    except (ValueError, TypeError):
        delay = min(5 * (2 ** (attempt - 1)), 60)

    print(f"Waiting {delay} seconds before retry.")
    time.sleep(delay)


def generate_story(category_id, episode):

    if not API_KEY:
        raise StoryError("GEMINI_API_KEY secret is missing.")

    prompt = build_prompt(category_id, episode)
    prompt += "\n\nYOUTUBE AGENT STORY SKILL INSTRUCTIONS:\n"
    prompt += get_agent_instructions("story")

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "responseMimeType": "application/json",
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
        },
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY,
    }

    last_error = "Unknown generation error"

    for attempt in range(1, MAX_ATTEMPTS + 1):

        print(
            f"Generation attempt {attempt}/{MAX_ATTEMPTS}"
        )

        try:

            response = requests.post(
                URL,
                headers=headers,
                json=payload,
                timeout=TIMEOUT,
            )

            if response.status_code in RETRYABLE_STATUS:

                last_error = (
                    f"Temporary HTTP error "
                    f"{response.status_code}: "
                    f"{response.text[:500]}"
                )

                if attempt < MAX_ATTEMPTS:
                    retry_delay(response, attempt)
                    continue

                break

            if response.status_code >= 400:

                raise PermanentGeminiError(
                    f"Gemini HTTP {response.status_code}: "
                    f"{response.text[:1000]}"
                )

            try:
                result = response.json()

            except ValueError as error:
                raise StoryError(
                    f"Invalid API response JSON: {error}"
                )

            candidates = result.get("candidates", [])

            if not candidates:
                raise PermanentGeminiError(
                    "No Gemini candidates returned. "
                    f"Feedback: {result.get('promptFeedback', {})}"
                )

            candidate = candidates[0]

            finish_reason = candidate.get(
                "finishReason", "UNKNOWN"
            )

            print("Finish reason:", finish_reason)

            if finish_reason == "MAX_TOKENS":
                raise StoryError(
                    "Gemini output was truncated by token limit."
                )

            if finish_reason not in ("STOP", "UNKNOWN"):
                raise PermanentGeminiError(
                    f"Generation stopped: {finish_reason}"
                )

            parts = candidate.get(
                "content", {}
            ).get("parts", [])

            generated_text = "".join(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict)
            )

            story = extract_json(generated_text)

            validated_story = validate_story(
                story,
                category_id,
                episode,
            )

            return validated_story

        except PermanentGeminiError:
            raise

        except requests.exceptions.RequestException as error:

            last_error = f"Network error: {error}"

        except StoryError as error:

            last_error = str(error)

            # IMPORTANT:
            # Send validation feedback in the NEXT API request.
            if attempt < MAX_ATTEMPTS:

                prompt += f"""

PREVIOUS ATTEMPT FAILED VALIDATION.

EXACT ERROR:
{last_error}

MANDATORY CORRECTION:
Correct the exact error described above.
Return a completely new, complete and valid JSON story.

For comedy:
- Include exact character names "Jignesh" and "Bablu".
- Both must appear in the characters array.
- Both must speak in scene dialogues.
- Use exact names as dialogue speakers.
- Do not omit either character.

Do not return an explanation.
Return valid JSON only.
"""

                payload["contents"][0]["parts"][0]["text"] = prompt

                print("Updated correction instructions added to next request.")

        except (KeyError, TypeError, ValueError) as error:

            last_error = f"Response processing error: {error}"

        print("Generation problem:", last_error)

        if attempt < MAX_ATTEMPTS:

            delay = min(5 * (2 ** (attempt - 1)), 60)

            print(f"Retrying in {delay} seconds.")
            time.sleep(delay)

    raise StoryError(
        f"Generation failed after {MAX_ATTEMPTS} attempts. "
        f"Last error: {last_error}"
    )


def save_story(story):

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    temporary_path = OUTPUT_DIR / "story.tmp"

    try:

        with temporary_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                story,
                file,
                ensure_ascii=False,
                indent=2,
            )

            file.flush()
            os.fsync(file.fileno())

        temporary_path.replace(OUTPUT_FILE)

    except OSError as error:

        if temporary_path.exists():
            temporary_path.unlink()

        raise StoryError(
            f"Could not save story: {error}"
        )

    print("\nSUCCESS: Story generated and saved.")
    print("Title:", story["title"])
    print("Genre:", story["genre"])
    print("Episode:", story["episode"])
    print("Characters:", len(story["characters"]))
    print("Scenes:", len(story["scenes"]))
    print("Output:", OUTPUT_FILE)


if __name__ == "__main__":

    try:

        plan, category_id = load_plan()

        episode = int(
            os.environ.get(
                "STORY_EPISODE",
                plan.get("episode", 1),
            )
        )

        if episode < 1:
            raise StoryError(
                "Episode must be a positive number."
            )

        print("Selected category:", category_id)
        print("Selected episode:", episode)

        story = generate_story(
            category_id,
            episode,
        )

        save_story(story)

    except Exception as error:

        print(f"STORY GENERATOR ERROR: {error}")
        raise SystemExit(1)
