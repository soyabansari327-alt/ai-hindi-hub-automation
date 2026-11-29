import json
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "output" / "visual_plan.json"
IMAGE_DIR = ROOT / "output" / "scene_images"
WIDTH, HEIGHT = 1920, 1080

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()

def make_card(scene, title, index):
    image = Image.new("RGB", (WIDTH, HEIGHT))
    pixels = image.load()
    for y in range(HEIGHT):
        t = y / HEIGHT
        top, bottom = (20, 27, 65), (116, 48, 82)
        color = tuple(int(top[c] * (1-t) + bottom[c] * t) for c in range(3))
        for x in range(WIDTH):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image, "RGBA")
    draw.ellipse((1300, 100, 1900, 700), fill=(255, 190, 100, 35))
    draw.ellipse((1450, 220, 1750, 520), fill=(255, 220, 160, 45))
    draw.rounded_rectangle((100, 100, 1820, 980), radius=55, outline=(255,255,255,65), width=4)
    draw.rounded_rectangle((150, 150, 1770, 930), radius=35, fill=(8, 12, 35, 105))

    draw.text((220, 210), "AI HINDI HUB", font=font(34, True), fill=(255, 205, 120, 255))
    draw.text((220, 300), title[:70], font=font(72, True), fill=(255,255,255,255))
    draw.text((220, 430), f"SCENE {index:02d}", font=font(34, True), fill=(255,205,120,255))

    location = str(scene.get("location", "")).strip()
    if location:
        draw.text((220, 510), location[:100], font=font(30), fill=(205,215,245,255))

    narration = str(scene.get("narration", scene.get("visual_description", ""))).strip()
    y = 600
    for line in textwrap.wrap(narration, width=48)[:5]:
        draw.text((220, y), line, font=font(48), fill=(245,245,250,255))
        y += 68

    draw.text((220, 865), "Original Hindi story", font=font(30), fill=(190,195,220,255))
    return image

def main():
    if not PLAN.is_file():
        raise FileNotFoundError(f"Visual plan not found: {PLAN}")
    data = json.loads(PLAN.read_text(encoding="utf-8"))
    scenes = data.get("scenes", [])
    if not scenes:
        raise ValueError("No scenes in visual plan")
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for index, scene in enumerate(scenes, 1):
        path = IMAGE_DIR / f"scene_{index:02d}.jpg"
        make_card(scene, str(data.get("title", "Hindi Story")), index).save(path, quality=92)
        scene["image_path"] = str(path.relative_to(ROOT))
        scene["status"] = "generated_fallback_visual"
    data["image_generation_note"] = "Zero-budget designed scene cards; these are not AI-generated photorealistic images."
    PLAN.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(scenes)} scene cards in {IMAGE_DIR}")

if __name__ == "__main__":
    main()
