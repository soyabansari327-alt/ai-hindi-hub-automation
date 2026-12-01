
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

MAX_ATTEMPTS = 4
TIMEOUT = (20, 150)
MAX_OUTPUT_TOKENS = 16384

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
Explain what the topic is, where it is being discussed,
why it matters and what is actually known.
Google Trends is only a discovery signal, never proof.
""",
    "science_space": """
Create a science and space documentary.
Explain difficult concepts in simple Hindi.
Clearly separate confirmed discoveries from theories.
Never invent scientific results, missions or measurements.
""",
    "world_history": """
Create a world-history documentary.
Use careful historical language.
Separate established historical facts from theories,
legends and disputed interpretations.
Never invent dates, people or archaeological discoveries.
""",
    "technology": """
Create a technology documentary.
Explain how the technology works, its real applications,
limitations and possible future impact.
Never invent product specifications or announcements.
""",
    "viral_stories": """
Create an engaging explainer about a globally discussed topic.
Clearly separate confirmed information, allegations,
unverified claims and speculation.
Never present rumours as established facts.
""",
}


class StoryError(Exception):
    pass


def read_json(path):
    if not path.is_file():
        raise StoryError(f"Required file not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise StoryError(
            f"Could not read {path.name}: {error}"
        ) from error


def load_plan():
    plan = read_json(PLAN_FILE)

    if not isinstance(plan, dict):
        raise StoryError("Content plan must be a JSON object.")

    category = plan.get("category")

    if not isinstance(category, dict):
        raise StoryError("Invalid category in content plan.")

    category_id = category.get("id")

    if category_id not in CATEGORY_NAMES:
        raise StoryError(f"Unsupported category: {category_id}")

    return plan, category_id


def load_research():
    research = read_json(RESEARCH_FILE)

    if not isinstance(research, dict):
        raise StoryError("Worldwide research data is invalid.")

    return research


def make_candidate(title, source, url="", region="", traffic=""):
    return {
        "id": "",
        "title": str(title or "").strip(),
        "source": str(source or "Unknown").strip(),
        "url": str(url or "").strip(),
        "region": str(region or "").strip(),
        "traffic": str(traffic or "").strip(),
    }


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

    def add(item):
        if not isinstance(item, dict):
            return

        title = str(item.get("title", "")).strip()

        if not title:
            return

        key = title.casefold()

        if key in seen:
            return

        seen.add(key)
        item["id"] = f"R{len(candidates) + 1:02d}"
        candidates.append(item)

    def add_trends():
        for item in trends:
            if not isinstance(item, dict):
                continue

            add(make_candidate(
                item.get("topic"),
                item.get("source", "Google Trends"),
                item.get("url", ""),
                item.get("region", ""),
                item.get("traffic", ""),
            ))

    def add_discoveries(keywords=None):
        for item in discoveries:
            if not isinstance(item, dict):
                continue

            title = str(item.get("topic", "")).strip()
            source = str(item.get("source", "")).strip()
            combined = f"{title} {source}".lower()

            if keywords and not any(
                keyword in combined for keyword in keywords
            ):
                continue

            add(make_candidate(
                title,
                source,
                item.get("url", ""),
            ))

    if category_id in ("world_trending", "viral_stories"):
        add_trends()

    if category_id == "science_space":
        add_discoveries(CATEGORY_KEYWORDS["science_space"])

    elif category_id == "world_history":
        add_discoveries(CATEGORY_KEYWORDS["world_history"])

    elif category_id == "technology":
        add_discoveries(CATEGORY_KEYWORDS["technology"])

    elif category_id == "viral_stories":
        add_discoveries()

    return candidates[:15]


def extract_json(text):
    if not isinstance(text, str) or not text.strip():
        raise StoryError("Gemini returned empty text.")

    text = text.strip()

    if text.startswith("```"):
        text = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            text,
            flags=re.IGNORECASE
        ).strip()

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1:
        raise StoryError("No JSON object found in Gemini response.")

    try:
        result = json.loads(text[start:end + 1])
    except json.JSONDecodeError as error:
        raise StoryError(
            f"Invalid generated JSON: {error}"
        ) from error

    if not isinstance(result, dict):
        raise StoryError("Generated response must be a JSON object.")

    return result


def spoken_word_count(story):
    words = []

    for scene in story.get("scenes", []):
        narration = scene.get("narration", "")
        words.extend(str(narration).split())

        for dialogue in scene.get("dialogue", []):
            words.extend(
                str(dialogue.get("text", "")).split()
            )

    words.extend(str(story.get("ending", "")).split())

    return len(words)


def validate_story(story, category_id, episode, candidates):
    required = [
        "title",
        "characters",
        "scenes",
        "ending",
        "selected_research_id",
    ]

    for field in required:
        if field not in story:
            raise StoryError(f"Missing story field: {field}")

    if not isinstance(story["title"], str) or not story["title"].strip():
        raise StoryError("Story title is missing.")

    valid_ids = {item["id"] for item in candidates}
    selected_id = story["selected_research_id"]

    if selected_id not in valid_ids:
        raise StoryError("Selected research ID does not exist.")

    characters = story["characters"]
    scenes = story["scenes"]

    if not isinstance(characters, list) or len(characters) < 2:
        raise StoryError("At least two characters are required.")

    if not isinstance(scenes, list) or len(scenes) != 7:
        raise StoryError("Story must contain exactly 7 scenes.")

    character_names = set()

    for character in characters:
        if not isinstance(character, dict):
            raise StoryError("Invalid character data.")

        for field in ("name", "personality", "description"):
            value = character.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(
                    f"Character field missing: {field}"
                )

        character_names.add(character["name"].strip())

    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise StoryError(f"Scene {index} is invalid.")

        if scene.get("scene_number") != index:
            raise StoryError(
                f"Scene {index} has an incorrect scene number."
            )

        for field in (
            "location",
            "visual_description",
            "narration",
        ):
            value = scene.get(field)

            if not isinstance(value, str) or not value.strip():
                raise StoryError(
                    f"Scene {index} is missing {field}."
                )

        dialogues = scene.get("dialogue")

        if not isinstance(dialogues, list) or len(dialogues) < 2:
            raise StoryError(
                f"Scene {index} needs at least two dialogues."
            )

        for dialogue in dialogues:
            if not isinstance(dialogue, dict):
                raise StoryError("Invalid dialogue format.")

            speaker = dialogue.get("speaker")
            text = dialogue.get("text")

            if speaker not in character_names:
                raise StoryError(
                    f"Unknown dialogue speaker: {speaker}"
                )

            if not isinstance(text, str) or not text.strip():
                raise StoryError("Dialogue text is empty.")

    if not isinstance(story["ending"], str) or not story["ending"].strip():
        raise StoryError("Story ending is missing.")

    total_words = spoken_word_count(story)

    if total_words < 750:
        raise StoryError(
            f"Script is too short ({total_words} words). "
            "At least 750 spoken words are required."
        )

    if total_words > 1600:
        raise StoryError(
            f"Script is too long ({total_words} words). "
            "Maximum allowed is 1600 spoken words."
        )

    selected_source = next(
        item for item in candidates
        if item["id"] == selected_id
    )

    story["genre"] = category_id
    story["episode"] = episode
    story["research_topic"] = selected_source["title"]
    story["research_sources"] = [selected_source]
    story["research_review_required"] = True
    story["fact_check_status"] = "unverified_headline_only"
    story["research_limitations"] = (
        "The research feed supplies topic headlines and source links. "
        "It does not independently verify every claim in the script. "
        "Human fact-checking is required before public publishing."
    )
    story["spoken_word_count"] = total_words

    return story


def build_prompt(category_id, episode, candidates):
    candidate_text = json.dumps(
        candidates,
        ensure_ascii=False,
        indent=2,
    )

    return f"""
You are the senior documentary writer for AI Hindi Hub.

Create a premium-quality Hindi documentary script.

CATEGORY: {CATEGORY_NAMES[category_id]}
EPISODE: {episode}

CATEGORY STYLE:
{CATEGORY_STYLE[category_id]}

AVAILABLE RESEARCH TOPICS:
{candidate_text}

RESEARCH INTEGRITY RULES:
1. Select exactly one supplied research candidate.
2. Return its exact ID as selected_research_id.
3. The candidate title is a topic lead, not proof of every claim.
4. Never invent facts, dates, statistics, quotes, people,
   scientific findings, historical discoveries or announcements.
5. Never invent source URLs or claim to have read a source
   whose contents were not supplied.
6. Clearly identify uncertainty, theories and disputed claims.
7. Do not turn a rumour into a confirmed fact.
8. Do not use unsupported dramatic claims as facts.
9. If details are unavailable, explain the subject generally
   without fabricating missing information.

SCRIPT LENGTH:
Create approximately 1000 to 1300 spoken Hindi words.
The combined narration, dialogue and ending should be suitable
for a long-form documentary of roughly 8 to 10 minutes.
Do not count headings, character names or scene labels as speech.

STORY STRUCTURE:
1. Exactly 7 scenes.
2. Scene 1 must begin with a powerful 5-second hook.
3. Scene 2 establishes the background and context.
4. Scenes 3 to 5 develop the subject with clear explanations.
5. Scene 6 explores implications, evidence or unanswered questions.
6. Scene 7 delivers the conclusion and emotional payoff.
7. End with a memorable closing line.
8. Each scene must have a specific real-world location or setting.
9. Each scene needs detailed, filmable visual descriptions.
10. Each scene needs substantial Hindi narration.
11. Each scene needs at least 2 meaningful dialogues.
12. Dialogue must add new information or perspective.
13. Do not repeat narration word-for-word in dialogue.
14. Use only characters listed in the characters array.
15. Use natural, conversational Hindi in Devanagari.
16. Avoid unnecessary filler, repeated hooks and fake suspense.
17. Do not copy copyrighted scripts or characters.

VISUAL DIRECTION:
Write visual_description as practical footage direction.
Mention the visible subject, environment, action,
time of day and camera framing where relevant.
Describe real scenes that can be represented using stock footage.
Do not request impossible or imaginary camera shots.

VOICEOVER:
Write narration and dialogue so they sound natural when spoken.
Avoid abbreviations that a Hindi voice engine may pronounce badly.
Do not include speaker labels inside the spoken text.

OUTPUT:
Return valid JSON only. No Markdown fences or explanations.

REQUIRED JSON STRUCTURE:

{{
  "title": "Hindi documentary title",
  "selected_research_id": "R01",
  "characters": [
    {{
      "name": "Narrator",
      "personality": "Clear, engaging and informative",
      "description": "Documentary narrator"
    }},
    {{
      "name": "Expert",
      "personality": "Curious and analytical",
      "description": "Subject matter explainer"
    }}
  ],
  "scenes": [
    {{
      "scene_number": 1,
      "location": "Specific location",
      "visual_description": "Detailed filmable visual direction",
      "narration": "Hindi narration",
      "dialogue": [
        {{
          "speaker": "Narrator",
          "text": "Hindi dialogue adding new information"
        }},
        {{
          "speaker": "Expert",
          "text": "Hindi dialogue adding a new perspective"
        }}
      ]
    }}
  ],
  "ending": "Hindi conclusion and closing line"
}}

Return exactly 7 scenes.
"""


def generate_story(category_id, episode, candidates):
    if not API_KEY:
        raise StoryError("GEMINI_API_KEY secret is missing.")

    if not candidates:
        raise StoryError(
            f"No research topics available for {category_id}. "
            "Check worldwide_research.json."
        )

    prompt = build_prompt(
        category_id,
        episode,
        candidates,
    )

    agent_instructions = get_agent_instructions("story")

    if agent_instructions:
        prompt += (
            "\n\nADDITIONAL STORY AGENT INSTRUCTIONS:\n"
            + str(agent_instructions)
        )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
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

    last_error = "Unknown generation error"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(
            f"Story generation attempt {attempt}/{MAX_ATTEMPTS}"
        )

        try:
            response = requests.post(
                URL,
                headers=headers,
                json=payload,
                timeout=TIMEOUT,
            )

            if response.status_code == 429 or response.status_code >= 500:
                last_error = (
                    f"Temporary Gemini HTTP {response.status_code}: "
                    f"{response.text[:400]}"
                )

                if attempt < MAX_ATTEMPTS:
                    delay = min(5 * (2 ** (attempt - 1)), 45)
                    print(f"Retrying after {delay} seconds.")
                    time.sleep(delay)
                    continue

                break

            if response.status_code >= 400:
                raise StoryError(
                    f"Gemini HTTP {response.status_code}: "
                    f"{response.text[:800]}"
                )

            result = response.json()
            response_candidates = result.get("candidates", [])

            if not response_candidates:
                raise StoryError(
                    "Gemini returned no candidates: "
                    + str(result.get("promptFeedback", {}))
                )

            candidate = response_candidates[0]
            finish_reason = candidate.get("finishReason", "")

            if finish_reason == "MAX_TOKENS":
                raise StoryError("Gemini response was truncated.")

            parts = candidate.get(
                "content", {}
            ).get("parts", [])

            generated_text = "".join(
                part.get("text", "")
                for part in parts
                if isinstance(part, dict)
            )

            story = extract_json(generated_text)

            return validate_story(
                story,
                category_id,
                episode,
                candidates,
            )

        except (
            requests.exceptions.RequestException,
            ValueError,
            StoryError,
        ) as error:
            last_error = str(error)
            print("Generation issue:", last_error)

            if attempt < MAX_ATTEMPTS:
                delay = min(4 * (2 ** (attempt - 1)), 30)
                time.sleep(delay)

    raise StoryError(
        f"Story generation failed after {MAX_ATTEMPTS} attempts. "
        f"Last error: {last_error}"
    )


def save_story(story):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    temporary = OUTPUT_FILE.with_suffix(".json.tmp")

    try:
        temporary.write_text(
            json.dumps(
                story,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        temporary.replace(OUTPUT_FILE)

    except OSError as error:
        if temporary.exists():
            temporary.unlink()

        raise StoryError(
            f"Could not save story: {error}"
        ) from error

    print("\nSUCCESS: Documentary story generated.")
    print("Title:", story["title"])
    print("Category:", story["genre"])
    print("Research topic:", story["research_topic"])
    print("Scenes:", len(story["scenes"]))
    print("Spoken words:", story["spoken_word_count"])
    print("Fact-check status:", story["fact_check_status"])
    print("Output:", OUTPUT_FILE)


def main():
    plan, category_id = load_plan()
    research = load_research()

    episode = int(
        os.environ.get(
            "STORY_EPISODE",
            plan.get("episode", 1),
        )
    )

    if episode < 1:
        raise StoryError("Episode must be a positive number.")

    candidates = collect_candidates(
        category_id,
        research,
    )

    print("Selected category:", CATEGORY_NAMES[category_id])
    print("Episode:", episode)
    print("Research candidates:", len(candidates))

    for item in candidates[:5]:
        print(
            "-",
            item["title"],
            "|",
            item["source"],
        )

    story = generate_story(
        category_id,
        episode,
        candidates,
    )

    save_story(story)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"STORY GENERATOR ERROR: {error}")
        raise SystemExit(1)
