import base64
import io
import json
import os
import time
from pathlib import Path

import requests
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "output" / "visual_plan.json"
IMAGE_DIR = ROOT / "output" / "scene_images"

LANDSCAPE_SIZE = (1920, 1080)
SHORTS_SIZE = (1080, 1920)
MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MAX_ATTEMPTS = 3
TIMEOUT = (20, 180)


class ImageGenerationError(RuntimeError):
    pass


def build_prompt(scene, title, index, character_reference):
    visual = str(scene.get("visual_prompt") or scene.get("visual_description") or "").strip()
    location = str(scene.get("location", "")).strip()
    narration = str(scene.get("narration", "")).strip()

    if not visual:
        raise ImageGenerationError(f"Scene {index} has no visual prompt.")

    return f"""
Create ONE original, high-quality cinematic 3D animated film frame for the Hindi story "{title}".
Scene {index}. Location: {location}.
Visual direction: {visual}
Story context: {narration}
Character design bible (keep these exact designs consistent in every scene):
{character_reference}

Style: premium theatrical 3D animation, expressive but believable faces, detailed materials,
cinematic composition, physically based lighting, volumetric atmosphere, rich natural colors,
professional depth of field, polished feature-film render. Wide 16:9 landscape frame.
Show the action described, not a poster or title card. No text, captions, letters, logos,
watermarks, borders, split panels, collages, or extra fingers/limbs.
""".strip()


def request_image(prompt, index):
    if not API_KEY:
        raise ImageGenerationError("GEMINI_API_KEY is missing; cannot generate real scene images.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": API_KEY}
    last_error = "Unknown image-generation error"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=TIMEOUT)
            if response.status_code in (408, 429, 500, 502, 503, 504):
                last_error = f"Temporary Gemini HTTP {response.status_code}: {response.text[:500]}"
                if attempt < MAX_ATTEMPTS:
                    time.sleep(min(8 * attempt, 20))
                    continue
            elif response.status_code >= 400:
                raise ImageGenerationError(
                    f"Gemini image API HTTP {response.status_code}: {response.text[:1200]}"
                )
            else:
                data = response.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    raise ImageGenerationError(
                        f"Gemini returned no image candidate for scene {index}: "
                        f"{data.get('promptFeedback', {})}"
                    )
                for part in candidates[0].get("content", {}).get("parts", []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        raw = base64.b64decode(inline["data"])
                        image = Image.open(io.BytesIO(raw)).convert("RGB")
                        image.load()
                        return image
                raise ImageGenerationError(
                    f"Gemini returned text but no image bytes for scene {index}. "
                    "Check image-model access/quota."
                )
        except (requests.RequestException, ValueError) as error:
            last_error = str(error)
            if attempt < MAX_ATTEMPTS:
                time.sleep(min(5 * attempt, 15))

    raise ImageGenerationError(
        f"Could not generate scene {index} after {MAX_ATTEMPTS} attempts: {last_error}"
    )


def save_formats(image, index):
    landscape = ImageOps.fit(
        image, LANDSCAPE_SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
    )
    # Reframe the same generated artwork for vertical Shorts; no text/card fallback.
    vertical = ImageOps.fit(
        image, SHORTS_SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5)
    )
    landscape_path = IMAGE_DIR / f"scene_{index:02d}.jpg"
    shorts_path = IMAGE_DIR / f"scene_{index:02d}_shorts.jpg"
    landscape.save(landscape_path, "JPEG", quality=94, optimize=True)
    vertical.save(shorts_path, "JPEG", quality=94, optimize=True)
    return landscape_path, shorts_path


def main():
    if not PLAN.is_file():
        raise FileNotFoundError(f"Visual plan not found: {PLAN}")

    data = json.loads(PLAN.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])
    if not scenes:
        raise ImageGenerationError("Visual plan contains no scenes.")

    characters = data.get("characters", [])
    character_reference = "\n".join(
        f"- {c.get('name', 'Character')}: {c.get('description', '')}; personality: {c.get('personality', '')}"
        for c in characters if isinstance(c, dict)
    ) or "Use the consistent original character designs already specified in each scene prompt."

    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    generated = []

    for index, scene in enumerate(scenes, 1):
        prompt = build_prompt(scene, data.get("title", "Hindi Story"), index, character_reference)
        print(f"Generating cinematic AI image {index}/{len(scenes)}...", flush=True)
        image = request_image(prompt, index)
        landscape_path, shorts_path = save_formats(image, index)
        scene["image_path"] = str(landscape_path.relative_to(ROOT))
        scene["shorts_image_path"] = str(shorts_path.relative_to(ROOT))
        scene["status"] = "generated_ai_cinematic_image"
        generated.append(str(landscape_path))

    data["image_generation_note"] = (
        f"{len(generated)} original Gemini-generated cinematic scene images; "
        "vertical Shorts images are reframed crops of the same artwork. "
        "No placeholder cards are used."
    )
    PLAN.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUCCESS: {len(generated)} real AI scene images generated.")
    print("Landscape and vertical images saved in output/scene_images/.")


if __name__ == "__main__":
    main()
