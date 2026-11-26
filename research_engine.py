
import json
import re
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from html.parser import HTMLParser

RESEARCH_DIR = Path("research")
RESEARCH_DIR.mkdir(exist_ok=True)

USER_AGENT = "AIHindiHubResearch/1.0"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text_parts = []
        self.skip_tags = {"script", "style", "noscript", "svg"}
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in self.skip_tags and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth:
            text = data.strip()
            if text:
                self.text_parts.append(text)


def clean_text(text):
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fetch_page(url, timeout=15):
    """Fetch readable text from a public webpage."""

    if not url.startswith(("http://", "https://")):
        raise ValueError("Only HTTP and HTTPS URLs are allowed")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT}
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")

            if "text/html" not in content_type.lower():
                raise ValueError("URL does not contain an HTML page")

            html = response.read(2_000_000).decode(
                "utf-8", errors="replace"
            )

        parser = TextExtractor()
        parser.feed(html)

        return clean_text(" ".join(parser.text_parts))

    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"Research request failed: {error}") from error


def save_research(topic, sources):
    """Save collected research for a topic."""

    if not topic or not topic.strip():
        raise ValueError("Research topic cannot be empty")

    safe_name = re.sub(
        r"[^a-zA-Z0-9_-]+", "_", topic.lower()
    ).strip("_")[:60] or "research"

    result = {
        "topic": topic,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources
    }

    output_file = RESEARCH_DIR / f"{safe_name}.json"
    temp_file = output_file.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    temp_file.replace(output_file)

    return str(output_file)


def research_topic(topic, urls):
    """Collect information from supplied public source URLs."""

    sources = []

    for url in urls:
        try:
            content = fetch_page(url)

            sources.append({
                "url": url,
                "content": content[:15000],
                "status": "success"
            })

        except Exception as error:
            sources.append({
                "url": url,
                "content": "",
                "status": "failed",
                "error": str(error)
            })

    saved_file = save_research(topic, sources)

    return {
        "topic": topic,
        "source_count": len(sources),
        "successful_sources": sum(
            1 for source in sources
            if source["status"] == "success"
        ),
        "saved_file": saved_file,
        "sources": sources
    }


if __name__ == "__main__":
    print("AI Hindi Hub Research Engine Ready")
