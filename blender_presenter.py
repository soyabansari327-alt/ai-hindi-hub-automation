
import argparse
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"

WIDTH = 540
HEIGHT = 960
FPS = 12
MAX_DURATION = 58


def run(command):
    return subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
    )


def audio_duration(audio):
    result = run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio),
    ])
    return min(float(result.stdout.strip()), MAX_DURATION)


def get_voice_energy(audio, frames):
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / "voice.raw"

        run([
            "ffmpeg", "-y", "-v", "error",
            "-i", str(audio),
            "-ac", "1",
            "-ar", "8000",
            "-f", "s16le",
            str(raw),
        ])

        data = raw.read_bytes()

    count = len(data) // 2
    if count == 0:
        return [0.2] * frames

    samples = struct.unpack("<" + "h" * count, data[:count * 2])
    per_frame = max(1, 8000 // FPS)
    result = []

    for frame in range(frames):
        chunk = samples[
            frame * per_frame:
            min((frame + 1) * per_frame, count)
        ]

        if not chunk:
            result.append(0.15)
            continue

        rms = math.sqrt(
            sum(x * x for x in chunk) / len(chunk)
        )

        result.append(max(0.08, min(1.0, rms / 7000)))

    return result


def material(name, color):
    obj = bpy.data.materials.new(name)
    obj.diffuse_color = (*color, 1)
    return obj


def sphere(name, location, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=20,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj


def cube(name, location, dimensions, mat):
    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions

    bpy.ops.object.transform_apply(
        location=False,
        rotation=False,
        scale=True,
    )

    obj.data.materials.append(mat)

    bevel = obj.modifiers.new("Rounded edges", "BEVEL")
    bevel.width = 0.12
    bevel.segments = 3
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")

    return obj


def add_text(body, location, size, mat):
    bpy.ops.object.text_add(location=location)
    obj = bpy.context.object
    obj.name = "Category title"
    obj.data.body = body[:36]
    obj.data.size = size
    obj.rotation_euler = (math.radians(90), 0, 0)
    obj.data.materials.append(mat)
    return obj


def animate_rotation(obj, total_frames, middle):
    obj.rotation_euler = (0, 0, 0)
    obj.keyframe_insert(data_path="rotation_euler", frame=1)

    obj.rotation_euler = middle
    obj.keyframe_insert(
        data_path="rotation_euler",
        frame=max(2, total_frames // 2),
    )

    obj.rotation_euler = (0, 0, 0)
    obj.keyframe_insert(
        data_path="rotation_euler",
        frame=total_frames,
    )


def make_presenter(m, energy, total_frames):
    skin = m["skin"]
    hair = m["hair"]
    shirt = m["shirt"]

    head = sphere(
        "3D presenter head",
        (0, 0, 4.05),
        (0.88, 0.72, 1.0),
        skin,
    )

    sphere(
        "Hair",
        (0, 0.04, 4.72),
        (0.90, 0.74, 0.38),
        hair,
    )

    sphere("Left ear", (-0.86, 0, 4.0), (0.16, 0.15, 0.25), skin)
    sphere("Right ear", (0.86, 0, 4.0), (0.16, 0.15, 0.25), skin)

    eyes = []

    for x in (-0.32, 0.32):
        eye = sphere(
            "Eye",
            (x, -0.67, 4.25),
            (0.17, 0.075, 0.19),
            m["white"],
        )
        eyes.append(eye)

        sphere(
            "Iris",
            (x, -0.735, 4.24),
            (0.085, 0.035, 0.105),
            m["iris"],
        )

        sphere(
            "Pupil",
            (x, -0.765, 4.24),
            (0.042, 0.025, 0.065),
            hair,
        )

        brow = sphere(
            "Eyebrow",
            (x, -0.68, 4.53),
            (0.21, 0.055, 0.055),
            hair,
        )
        brow.rotation_euler.y = -0.1 if x < 0 else 0.1

    sphere(
        "Nose",
        (0, -0.74, 4.02),
        (0.12, 0.12, 0.18),
        skin,
    )

    mouth = sphere(
        "Animated mouth",
        (0, -0.70, 3.78),
        (0.22, 0.045, 0.035),
        hair,
    )

    # Voice-energy-based mouth opening.
    for frame in range(1, total_frames + 1):
        value = energy[min(frame - 1, len(energy) - 1)]
        mouth.scale.z = 0.025 + value * 0.13
        mouth.keyframe_insert(data_path="scale", frame=frame)

    # Smiling expression at the beginning and end.
    for frame in (1, total_frames):
        mouth.scale.z = 0.035
        mouth.keyframe_insert(data_path="scale", frame=frame)

    # Eye blinking.
    for eye in eyes:
        for frame in range(35, total_frames - 2, 65):
            eye.scale.z = 0.025
            eye.keyframe_insert(data_path="scale", frame=frame)
            eye.scale.z = 0.19
            eye.keyframe_insert(data_path="scale", frame=frame + 2)

    cube("Neck", (0, 0.02, 2.95), (0.38, 0.38, 0.52), skin)

    sphere(
        "Presenter body",
        (0, 0.08, 2.15),
        (0.95, 0.57, 0.95),
        shirt,
    )

    left_arm = sphere(
        "Left gesturing arm",
        (-1.0, 0, 2.35),
        (0.27, 0.28, 0.78),
        shirt,
    )

    right_arm = sphere(
        "Right gesturing arm",
        (1.0, 0, 2.35),
        (0.27, 0.28, 0.78),
        shirt,
    )

    sphere("Left hand", (-1.05, -0.02, 1.62), (0.20, 0.18, 0.20), skin)
    sphere("Right hand", (1.05, -0.02, 1.62), (0.20, 0.18, 0.20), skin)

    animate_rotation(left_arm, total_frames, (0, 0, 0.42))
    animate_rotation(right_arm, total_frames, (0, 0, -0.42))
    animate_rotation(head, total_frames, (0.05, 0.04, 0.04))


def make_topic_graphics(category, m, total_frames):
    accent = m["accent"]
    blue = m["blue"]

    if category == "science_space":
        planet = sphere(
            "3D planet",
            (-1.8, 0.5, 4.0),
            (0.48, 0.48, 0.48),
            blue,
        )

        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.68,
            minor_radius=0.045,
            location=(-1.8, 0.5, 4.0),
        )
        ring = bpy.context.object
        ring.name = "Planet ring"
        ring.data.materials.append(accent)
        ring.rotation_euler.x = math.radians(65)

        animate_rotation(ring, total_frames, (0.3, 0, 0.5))
        animate_rotation(planet, total_frames, (0, 0.5, 0))

    elif category == "technology":
        robot = cube(
            "3D robot",
            (1.8, 0.3, 4.0),
            (0.75, 0.55, 0.75),
            blue,
        )

        sphere("Robot eye left", (1.62, -0.02, 4.1), (0.08, 0.06, 0.08), accent)
        sphere("Robot eye right", (1.98, -0.02, 4.1), (0.08, 0.06, 0.08), accent)

        animate_rotation(robot, total_frames, (0, 0.15, 0.15))

    elif category == "world_history":
        for x in (-1.8, 1.8):
            column = cube(
                "Ancient pillar",
                (x, 0.5, 3.5),
                (0.35, 0.40, 2.1),
                accent,
            )
            animate_rotation(column, total_frames, (0, 0.05, 0))

    elif category == "world_trending":
        globe = sphere(
            "3D world globe",
            (-1.8, 0.5, 4.0),
            (0.48, 0.48, 0.48),
            blue,
        )
        animate_rotation(globe, total_frames, (0, 0.7, 0.5))

    else:
        for index in range(5):
            angle = index * math.tau / 5
            x = math.cos(angle) * 1.8
            z = 4.0 + math.sin(angle) * 1.1

            obj = sphere(
                f"Floating 3D object {index}",
                (x, 0.5, z),
                (0.13, 0.13, 0.13),
                accent,
            )

            obj.keyframe_insert(data_path="location", frame=1)
            obj.location.z += 0.3
            obj.keyframe_insert(
                data_path="location",
                frame=total_frames,
            )


def setup_scene(category, title, energy, total_frames):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    m = {
        "skin": material("Skin", (0.68, 0.36, 0.22)),
        "hair": material("Hair", (0.025, 0.018, 0.025)),
        "shirt": material("Blue shirt", (0.025, 0.12, 0.55)),
        "white": material("Eye white", (0.95, 0.95, 0.95)),
        "iris": material("Green eyes", (0.08, 0.30, 0.18)),
        "accent": material("Gold graphics", (1.0, 0.48, 0.04)),
        "blue": material("Graphic blue", (0.03, 0.35, 0.85)),
        "background": material("Background", (0.008, 0.025, 0.09)),
    }

    cube(
        "Studio background",
        (0, 2, 3),
        (12, 0.35, 14),
        m["background"],
    )

    make_topic_graphics(category, m, total_frames)
    make_presenter(m, energy, total_frames)

    labels = {
        "world_trending": "WORLD TRENDING",
        "science_space": "SCIENCE AND SPACE",
        "world_history": "WORLD HISTORY",
        "technology": "TECHNOLOGY",
        "viral_stories": "VIRAL STORIES",
    }

    add_text(
        labels.get(category, "AI HINDI HUB"),
        (-2.0, -1.0, 6.15),
        0.28,
        m["accent"],
    )

    bpy.ops.object.camera_add(location=(0, -13, 3.25))
    camera = bpy.context.object

    target = Vector((0, 0, 3.25))
    camera.rotation_euler = (
        target - camera.location
    ).to_track_quat("-Z", "Y").to_euler()

    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 7.8
    bpy.context.scene.camera = camera

    # Workbench is used for reliable headless rendering on GitHub runners.
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Blender 5.0: select video media type before FFMPEG output.
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = str(OUTPUT / "3d_presenter.mp4")
    scene.render.use_file_extension = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--category", default="world_trending")
    parser.add_argument("--title", default="AI Hindi Hub")
    args = parser.parse_args()

    audio = Path(args.audio)
    if not audio.is_absolute():
        audio = ROOT / audio

    if not audio.is_file():
        raise FileNotFoundError(f"Voiceover missing: {audio}")

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and FFprobe are required.")

    OUTPUT.mkdir(parents=True, exist_ok=True)

    duration = audio_duration(audio)
    frames = max(2, math.ceil(duration * FPS))
    energy = get_voice_energy(audio, frames)

    setup_scene(
        args.category,
        args.title,
        energy,
        frames,
    )

    video = OUTPUT / "3d_presenter.mp4"
    if video.exists():
        video.unlink()

    print("Rendering original 3D presenter...")
    bpy.ops.render.render(animation=True)

    if not video.is_file() or video.stat().st_size < 1000:
        raise RuntimeError("Blender did not produce a valid video.")

    report = {
        "title": args.title,
        "category": args.category,
        "duration_seconds": duration,
        "fps": FPS,
        "resolution": f"{WIDTH}x{HEIGHT}",
        "visual_source": "Original procedural Blender 3D",
        "audio_driven_mouth_animation": True,
        "video_path": str(video),
    }

    (OUTPUT / "3d_animation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("3D RENDER SUCCESS:", video)


if __name__ == "__main__":
    blender_args = (
        sys.argv[sys.argv.index("--") + 1:]
        if "--" in sys.argv
        else []
    )
    sys.argv = [sys.argv[0]] + blender_args
    main()
