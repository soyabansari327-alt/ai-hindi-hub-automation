
import os
import requests
import json
import time

API_KEY = os.environ["GEMINI_API_KEY"]

MODEL = "gemini-3.5-flash-lite"

URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

HEADERS = {
    "Content-Type": "application/json",
    "x-goog-api-key": API_KEY
}


def generate_story(genre="comedy", episode=1):

    prompt = f"""
You are a professional Hindi entertainment story writer.

Create an original Hindi story for AI Hindi Hub.

Genre: {genre}
Episode: {episode}

Requirements:
1. Write in natural conversational Hindi.
2. Create memorable recurring characters.
3. Give every character a consistent name and personality.
4. Include an engaging opening hook.
5. Write dialogues with character names.
6. Include emotional or entertaining moments.
7. End with a strong conclusion or next-episode hook.
8. Avoid copyrighted characters and copied stories.

Return valid JSON with these fields:
title, genre, characters, scenes, dialogues, ending.

Make the story suitable for a YouTube video.
"""

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json"
        }
    }

    for attempt in range(1, 4):
        try:
            response = requests.post(
                URL,
                headers=HEADERS,
                json=payload,
                timeout=(15, 90)
            )

            response.raise_for_status()

            result = response.json()
            text = result["candidates"][0]["content"]["parts"][0]["text"]

            return json.loads(text)

        except (requests.exceptions.Timeout,
                requests.exceptions.ConnectionError):

            if attempt == 3:
                raise

            time.sleep(5 * attempt)

    raise RuntimeError("Story generation failed")


if __name__ == "__main__":

    story = generate_story(
        genre="comedy",
        episode=1
    )

    os.makedirs("output", exist_ok=True)

    with open(
        "output/story.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            story,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("SUCCESS: Hindi story generated!")
    print("Title:", story.get("title"))
