import os
import json
import time
import re
import requests
from pathlib import Path

from yt_agent_prompt import get_agent_instructions

API_KEY = os.environ.get("GEMINI_API_KEY")
MODEL = "gemini-3.1-flash-lite"

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent"
)

ROOT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT_DIR / "output"
PLAN_FILE = OUTPUT_DIR / "content_plan.json"
RESEARCH_FILE = OUTPUT_DIR / "worldwide_research.json"
OUTPUT_FILE = OUTPUT_DIR / "story.json"

MAX_ATTEMPTS = 6
TIMEOUT = (30, 240)
MAX_OUTPUT_TOKENS = 16384
MIN_WORDS = 750
MAX_WORDS = 1600

CATEGORY_NAMES = {
    "world_trending": "World Trending",
    "science_space": "Science & Space",
    "world_history": "World History",
    "technology": "Technology",
    "viral_stories": "Viral Stories",
}

CATEGORY_KEYWORDS = {
    "science_space": [
        "space", "nasa", "planet", "galaxy", "black hole",
        "universe", "telescope", "astronomy", "moon",
        "mars", "asteroid", "cosmic", "science"
    ],
    "world_history": [
        "history", "ancient", "archaeology", "civilization",
        "civilisation", "empire", "war", "kingdom",
        "historical", "excavation", "lost city"
    ],
    "technology": [
        "technology", "artificial intelligence", "robot",
        "robotics", "computer", "ai", "invention",
        "innovation", "digital", "machine", "tech"
    ],
}

CATEGORY_STYLE = {
    "world_trending": """
Create a globally relevant documentary-style explainer.
Explain what the topic is, why it matters and what is known.
Google Trends is a discovery signal, never proof.
""",
    "science_space": """
Create a science and space documentary.
Explain difficult concepts in simple Hindi.
Separate confirmed discoveries from theories.
Never invent scientific findings.
""",
    "world_history": """
Create a world-history documentary.
Separate established facts from theories and legends.
Never invent historical dates or discoveries.
""",
    "technology": """
Create a technology documentary.
Explain how technology works, its applications,
limitations and possible future impact.
Never invent announcements or specifications.
""",
    "viral_stories": """
Create an engaging global-topic explainer.
Separate confirmed information, allegations,
unverified claims and speculation.
Never present rumours as facts.
""",
}


class StoryError(Exception):
    pass


def read_json(path):
    if not path.is_file():
        raise StoryError(f"Required file missing: {path}")

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise StoryError(f"Could not read {path.name}: {error}") from error


def load_plan():
    plan = read_json(PLAN_FILE)

    if not isinstance(plan, dict):
        raise StoryError("Invalid content plan.")

    category = plan.get("category", {})
    category_id = category.get("id") if isinstance(category, dict) else None

    if category_id not in CATEGORY_NAMES:
        raise StoryError(f"Unsupported category: {category_id}")

    return plan, category_id


def collect_candidates(category_id, research):
    candidates = []
    seen = set()

    trends = research.get("world_trending", [])
    discoveries = research.get(
        "science_history_news_discoveries", []
    )

    if not isinstance(trends, list):
        trends = []

    if not isinstance(discoveries, list):
        discoveries = []

    def add(title, source="Unknown", url="", region="", traffic=""):
        title = str(title or "").strip()

        if not title or title.casefold() in seen:
            return

        seen.add(title.casefold())

        candidates.append({
            "id": f"R{len(candidates) + 1:02d}",
            "title": title,
            "source": str(source or "Unknown"),
            "url": str(url or ""),
            "region": str(region or ""),
            "traffic": str(traffic or ""),
        })

    if category_id in ("world_trending", "viral_stories"):
        for item in trends:
            if isinstance(item, dict):
                add(
                    item.get("topic"),
                    item.get("source", "Google Trends"),
                    item.get("url", ""),
                    item.get("region", ""),
                    item.get("traffic", ""),
                )

    if category_id in CATEGORY_KEYWORDS or category_id == "viral_stories":
        keywords = CATEGORY_KEYWORDS.get(category_id)

        for item in discoveries:
            if not isinstance(item, dict):
                continue

            title = str(item.get("topic", "")).strip()
            source = str(item.get("source", "")).strip()

            if keywords:
                combined = f"{title} {source}".lower()

                if not any(word in combined for word in keywords):
                    continue

            add(title, source, item.get("url", ""))

    return candidates[:15]


def extract_json(text):
    if not isinstance(text, str) or not text.strip():
        raise StoryError("Gemini returned empty text.")

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.IGNORECASE
    ).strip()

    start = text.find("{")
    end = text.rfind("}")

    if start < 0 or end < 0:
        raise StoryError("No JSON object in Gemini response.")

    try:
        result = json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise StoryError(f"Invalid JSON: {error}") from error

    if not isinstance(result, dict):
        raise StoryError("Generated response is not an object.")

    return result


def spoken_word_count(story):
    words = []

    for scene in story.get("scenes", []):
        if not isinstance(scene, dict):
            continue

        words.extend(str(scene.get("narration", "")).split())

        for dialogue in scene.get("dialogue", []):
            if isinstance(dialogue, dict):
                words.extend(str(dialogue.get("text", "")).split())

    words.extend(str(story.get("ending", "")).split())

    return len(words)


def validate_story(story, category_id, episode, candidates):
    required = [
        "title", "characters", "scenes",
        "ending", "selected_research_id"
    ]

    for field in required:
        if field not in story:
            raise StoryError(f"Missing story field: {field}")

    if not isinstance(story["title"], str) or not story["title"].strip():
        raise StoryError("Story title missing.")

    valid_ids = {item["id"] for item in candidates}

    if story["selected_research_id"] not in valid_ids:
        raise StoryError("Invalid research ID.")

    characters = story["characters"]
    scenes = story["scenes"]

    if not isinstance(characters, list) or len(characters) < 2:
        raise StoryError("At least two characters required.")

    if not isinstance(scenes, list) or len(scenes) != 7:
        raise StoryError("Exactly 7 scenes required.")

    names = set()

    for character in characters:
        if not isinstance(character, dict):
            raise StoryError("Invalid character.")

        for field in ("name", "personality", "description"):
            value = character.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(f"Character missing {field}.")

        names.add(character["name"].strip())

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise StoryError(f"Invalid scene {index}.")

        if scene.get("scene_number") != index:
            raise StoryError(f"Incorrect scene number: {index}.")

        for field in ("location", "visual_description", "narration"):
            value = scene.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(f"Scene {index} missing {field}.")

        dialogues = scene.get("dialogue")

        if not isinstance(dialogues, list) or len(dialogues) < 2:
            raise StoryError(f"Scene {index} needs two dialogues.")

        for dialogue in dialogues:
            if not isinstance(dialogue, dict):
                raise StoryError("Invalid dialogue.")

            if dialogue.get("speaker") not in names:
                raise StoryError("Unknown dialogue speaker.")

            if not isinstance(dialogue.get("text"), str):
                raise StoryError("Invalid dialogue text.")

            if not dialogue["text"].strip():
                raise StoryError("Empty dialogue.")

    if not isinstance(story["ending"], str) or not story["ending"].strip():
        raise StoryError("Story ending missing.")

    total = spoken_word_count(story)

    if total < MIN_WORDS:
        raise StoryError(
            f"SHORT_STORY:{total}"
        )

    if total > MAX_WORDS:
        raise StoryError(
            f"Script too long: {total} words."
        )

    selected = next(
        item for item in candidates
        if item["id"] == story["selected_research_id"]
    )

    story["genre"] = category_id
    story["episode"] = episode
    story["research_topic"] = selected["title"]
    story["research_sources"] = [selected]
    story["research_review_required"] = True
    story["fact_check_status"] = "unverified_headline_only"
    story["research_limitations"] = (
        "Research feed provides topic headlines and links. "
        "Human fact-checking is required before public publishing."
    )
    story["spoken_word_count"] = total

    return story


def build_prompt(category_id, episode, candidates):
    candidate_text = json.dumps(
        candidates,
        ensure_ascii=False,
        indent=2
    )

    return f"""
You are the senior documentary writer for AI Hindi Hub.

CATEGORY: {CATEGORY_NAMES[category_id]}
EPISODE: {episode}

STYLE:
{CATEGORY_STYLE[category_id]}

AVAILABLE RESEARCH:
{candidate_text}

RESEARCH RULES:
1. Select exactly one supplied research candidate.
2. Return its exact ID as selected_research_id.
3. Never invent facts, dates, statistics or quotes.
4. Never invent source URLs.
5. Separate confirmed information from theories.
6. Do not present rumours as facts.
7. Explain uncertainty honestly.

SCRIPT LENGTH:
Create 1000 to 1300 spoken Hindi words.
Minimum 750 words, maximum 1600 words.
Count narration, dialogue and ending as spoken words.

STRUCTURE:
1. Exactly 7 scenes.
2. Scene 1: powerful 5-second opening hook.
3. Scene 2: background and context.
4. Scenes 3-5: detailed explanation.
5. Scene 6: implications and unanswered questions.
6. Scene 7: conclusion and emotional payoff.
7. Each scene needs detailed filmable visual direction.
8. Each scene needs substantial Hindi narration.
9. Each scene needs at least 2 meaningful dialogues.
10. Use only characters in the characters array.
11. Natural conversational Hindi in Devanagari.
12. No repetitive filler.
13. Dialogue must add information, not repeat narration.

VISUALS:
Describe realistic stock-footage-friendly scenes,
visible subjects, actions, locations and camera framing.

VOICE:
Write natural Hindi suitable for voice generation.

Return valid JSON only.

REQUIRED FORMAT:
{{
  "title": "Hindi documentary title",
  "selected_research_id": "R01",
  "characters": [
    {{
      "name": "Narrator",
      "personality": "Informative",
      "description": "Documentary narrator"
    }},
    {{
      "name": "Expert",
      "personality": "Analytical",
      "description": "Subject matter explainer"
    }}
  ],
  "scenes": [
    {{
      "scene_number": 1,
      "location": "Specific location",
      "visual_description": "Detailed visual direction",
      "narration": "Hindi narration",
      "dialogue": [
        {{"speaker": "Narrator", "text": "Hindi dialogue"}},
        {{"speaker": "Expert", "text": "Hindi dialogue"}}
      ]
    }}
  ],
  "ending": "Hindi conclusion and closing line"
}}

Return exactly 7 scenes.
"""


def request_gemini(prompt):
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.45,
            "responseMimeType": "application/json",
            "maxOutputTokens": MAX_OUTPUT_TOKENS,
        },
    }

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": API_KEY,
    }

    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )

    if response.status_code == 429 or response.status_code >= 500:
        raise requests.exceptions.HTTPError(
            f"RETRYABLE_HTTP_{response.status_code}: "
            f"{response.text[:300]}"
        )

    if response.status_code >= 400:
        raise StoryError(
            f"Gemini HTTP {response.status_code}: "
            f"{response.text[:500]}"
        )

    data = response.json()
    candidates = data.get("candidates", [])

    if not candidates:
        raise StoryError(
            f"No Gemini candidates: {data.get('promptFeedback', {})}"
        )

    candidate = candidates[0]

    if candidate.get("finishReason") == "MAX_TOKENS":
        raise StoryError("Gemini response truncated by token limit.")

    parts = candidate.get("content", {}).get("parts", [])

    generated = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict)
    )

    return extract_json(generated)


def expand_short_story(story):
    existing = json.dumps(
        story,
        ensure_ascii=False
    )

    return f"""
You are repairing an incomplete Hindi documentary script.

The current script is below:
{existing}

TASK:
Expand this exact story to 1000-1200 spoken Hindi words.
It currently has only {spoken_word_count(story)} words.

IMPORTANT:
1. Preserve the same topic and selected_research_id.
2. Preserve exactly 7 scenes.
3. Preserve existing characters.
4. Expand narration and meaningful dialogue in every scene.
5. Do not add invented facts, statistics, dates or quotes.
6. Do not use filler or repeat the same information.
7. Keep natural Hindi in Devanagari.
8. Keep all required JSON fields.
9. Keep visual descriptions realistic.
10. The final combined narration, dialogue and ending
    must contain at least 750 and at most 1600 words.

Return the complete corrected JSON object only.
"""


def generate_with_retries(prompt):
    last_error = "Unknown error"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(
            f"Gemini generation attempt {attempt}/{MAX_ATTEMPTS}",
            flush=True
        )

        try:
            return request_gemini(prompt)

        except requests.exceptions.RequestException as error:
            last_error = str(error)
            print("Temporary API issue:", last_error, flush=True)

        except (ValueError, StoryError) as error:
            last_error = str(error)
            print("Generation issue:", last_error, flush=True)

            if not (
                "truncated" in last_error.lower()
                or "empty text" in last_error.lower()
                or "json" in last_error.lower()
            ):
                raise

        if attempt < MAX_ATTEMPTS:
            delay = min(10 * (2 ** (attempt - 1)), 90)
            print(f"Retrying after {delay} seconds.", flush=True)
            time.sleep(delay)

    raise StoryError(
        f"Gemini failed after {MAX_ATTEMPTS} attempts: {last_error}"
    )


def generate_story(category_id, episode, candidates):
    if not API_KEY:
        raise StoryError("GEMINI_API_KEY secret missing.")

    if not candidates:
        raise StoryError("No research topics available.")

    prompt = build_prompt(category_id, episode, candidates)

    instructions = get_agent_instructions("story")
    prompt += "\n\nADDITIONAL STORY AGENT INSTRUCTIONS:\n" + instructions

    story = generate_with_retries(prompt)

    try:
        story = validate_story(
            story, category_id, episode, candidates
        )
    except StoryError as error:
        if not str(error).startswith("SHORT_STORY:"):
            raise

        print(
            "Short script detected. Starting automatic expansion.",
            flush=True
        )

        expanded = False

        for attempt in range(1, 4):
            print(
                f"Story expansion attempt {attempt}/3",
                flush=True
            )

            repair_prompt = expand_short_story(story)

            try:
                story = generate_with_retries(repair_prompt)

                story = validate_story(
                    story, category_id, episode, candidates
                )

                expanded = True
                break

            except StoryError as repair_error:
                print(
                    "Expansion issue:",
                    repair_error,
                    flush=True
                )

                if not str(repair_error).startswith("SHORT_STORY:"):
                    raise

        if not expanded:
            raise StoryError(
                "Automatic expansion failed to reach minimum word count."
            )

    return story


def save_story(story):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    temporary = OUTPUT_FILE.with_suffix(".json.tmp")

    try:
        temporary.write_text(
            json.dumps(story, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        temporary.replace(OUTPUT_FILE)

    except OSError as error:
        if temporary.exists():
            temporary.unlink()

        raise StoryError(f"Could not save story: {error}") from error

    print("\nSUCCESS: Documentary story generated.")
    print("Title:", story["title"])
    print("Category:", story["genre"])
    print("Research topic:", story["research_topic"])
    print("Scenes:", len(story["scenes"]))
    print("Spoken words:", story["spoken_word_count"])
    print("Output:", OUTPUT_FILE)


def main():
    plan, category_id = load_plan()
    research = read_json(RESEARCH_FILE)

    if not isinstance(research, dict):
        raise StoryError("Invalid research data.")

    episode = int(
        os.environ.get(
            "STORY_EPISODE",
            plan.get("episode", 1)
        )
    )

    if episode < 1:
        raise StoryError("Episode must be positive.")

    candidates = collect_candidates(category_id, research)

    print("Selected category:", CATEGORY_NAMES[category_id])
    print("Episode:", episode)
    print("Research candidates:", len(candidates))

    for item in candidates[:5]:
        print("-", item["title"], "|", item["source"])

    story = generate_story(
        category_id,
        episode,
        candidates
    )

    save_story(story)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"STORY GENERATOR ERROR: {error}")
        raise SystemExit(1)
