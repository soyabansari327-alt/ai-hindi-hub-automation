
import json
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "output" / "visual_plan.json"
IMAGE_DIR = ROOT / "output" / "scene_images"

LANDSCAPE_SIZE = (1920, 1080)
SHORTS_SIZE = (1080, 1920)


def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_card(scene, title, index, size):
    width, height = size
    image = Image.new("RGB", size)
    pixels = image.load()

    top, bottom = (20, 27, 65), (116, 48, 82)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(int(top[c] * (1 - t) + bottom[c] * t) for c in range(3))
        for x in range(width):
            pixels[x, y] = color

    draw = ImageDraw.Draw(image, "RGBA")
    margin = int(min(width, height) * 0.055)

    draw.ellipse(
        (int(width * .60), int(height * .04),
         int(width * .98), int(height * .30)),
        fill=(255, 190, 100, 38)
    )

    draw.rounded_rectangle(
        (margin, margin, width - margin, height - margin),
        radius=max(18, int(margin * .45)),
        outline=(255, 255, 255, 75),
        width=4
    )

    vertical = height > width

    if vertical:
        pad = int(width * .105)
        brand_y, title_y = int(height * .13), int(height * .24)
        scene_y, location_y = int(height * .40), int(height * .49)
        narration_y, footer_y = int(height * .59), int(height * .88)
        brand_size, title_size = int(width * .045), int(width * .075)
        small_size, body_size = int(width * .038), int(width * .046)
        wrap_width, max_lines, line_gap = 25, 8, int(height * .043)
    else:
        pad = int(width * .115)
        brand_y, title_y = int(height * .20), int(height * .28)
        scene_y, location_y = int(height * .40), int(height * .48)
        narration_y, footer_y = int(height * .57), int(height * .84)
        brand_size, title_size = int(width * .018), int(width * .037)
        small_size, body_size = int(width * .016), int(width * .025)
        wrap_width, max_lines, line_gap = 48, 5, int(height * .063)

    draw.text(
        (pad, brand_y), "AI HINDI HUB",
        font=get_font(brand_size, True),
        fill=(255, 205, 120, 255)
    )

    title_lines = textwrap.wrap(str(title)[:90], width=18 if vertical else 38)[:2]
    for line_no, line in enumerate(title_lines):
        draw.text(
            (pad, title_y + line_no * int(title_size * 1.25)),
            line,
            font=get_font(title_size, True),
            fill=(255, 255, 255, 255)
        )

    draw.text(
        (pad, scene_y), f"SCENE {index:02d}",
        font=get_font(small_size, True),
        fill=(255, 205, 120, 255)
    )

    location = str(scene.get("location", "")).strip()
    for line_no, line in enumerate(textwrap.wrap(location, width=wrap_width)[:2]):
        draw.text(
            (pad, location_y + line_no * int(body_size * 1.35)),
            line,
            font=get_font(body_size),
            fill=(205, 215, 245, 255)
        )

    narration = str(scene.get("narration", scene.get("visual_description", ""))).strip()
    for line_no, line in enumerate(textwrap.wrap(narration, width=wrap_width)[:max_lines]):
        draw.text(
            (pad, narration_y + line_no * line_gap),
            line,
            font=get_font(body_size),
            fill=(245, 245, 250, 255)
        )

    draw.text(
        (pad, footer_y), "Original Hindi story",
        font=get_font(small_size),
        fill=(190, 195, 220, 255)
    )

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
        landscape_path = IMAGE_DIR / f"scene_{index:02d}.jpg"
        shorts_path = IMAGE_DIR / f"scene_{index:02d}_shorts.jpg"

        make_card(
            scene, data.get("title", "Hindi Story"),
            index, LANDSCAPE_SIZE
        ).save(landscape_path, quality=92)

        make_card(
            scene, data.get("title", "Hindi Story"),
            index, SHORTS_SIZE
        ).save(shorts_path, quality=92)

        scene["image_path"] = str(landscape_path.relative_to(ROOT))
        scene["shorts_image_path"] = str(shorts_path.relative_to(ROOT))
        scene["status"] = "generated_designed_placeholder_visual"

    data["image_generation_note"] = (
        "Separate 16:9 landscape and 9:16 vertical designed scene cards generated. "
        "These are designed graphics, not photorealistic AI-generated images."
    )

    PLAN.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print(f"Generated {len(scenes)} landscape and {len(scenes)} vertical scene cards.")


if __name__ == "__main__":
    main()
