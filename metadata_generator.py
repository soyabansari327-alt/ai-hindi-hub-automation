import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORY = ROOT / "output" / "story.json"
OUTPUT = ROOT / "output" / "youtube_metadata.json"

def main():
    if not STORY.is_file():
        raise FileNotFoundError(f"Story not found: {STORY}")
    story = json.loads(STORY.read_text(encoding="utf-8"))
    title = str(story.get("title", "AI Hindi Hub Hindi Story")).strip()
    genre = str(story.get("genre", "Hindi story")).replace("_", " ")
    episode = story.get("episode", 1)
    description = (
        f"{title}\n\nAI Hindi Hub ki ek original Hindi {genre} kahani. "
        f"Episode {episode}.\n\n"
        "Aisi aur Hindi kahaniyon ke liye AI Hindi Hub ko subscribe karein.\n"
        "#AIHindiHub #HindiKahani #HindiStories #AIVideo"
    )
    words = re.findall(r"[\w]+", title.lower(), flags=re.UNICODE)
    tags = list(dict.fromkeys(
        ["AI Hindi Hub", "Hindi story", "Hindi kahani", genre, "Hindi animation"] + words
    ))[:20]
    metadata = {
        "title": title[:100],
        "description": description[:5000],
        "tags": tags,
        "category_id": "22"
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Metadata created: {OUTPUT}")

if __name__ == "__main__":
    main()
