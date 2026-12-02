
import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
PLAN = OUTPUT / "visual_plan.json"

WIDTH = 540
HEIGHT = 960
FPS = 12


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def material(name, color, metallic=0.0, roughness=0.45):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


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


def cube(name, location, scale, mat, bevel=0.15):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(
        location=False,
        rotation=False,
        scale=True,
    )
    obj.data.materials.append(mat)

    modifier = obj.modifiers.new("Soft edges", "BEVEL")
    modifier.width = bevel
    modifier.segments = 4

    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def add_text(body, location, size, mat, name):
    bpy.ops.object.text_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.data.body = body
    obj.data.size = size
    obj.data.extrude = 0.012
    obj.data.bevel_depth = 0.003
    obj.data.materials.append(mat)
    return obj


def animate_object(obj, frames, rotations=None, locations=None):
    if rotations:
        for frame, rotation in rotations:
            obj.rotation_euler = rotation
            obj.keyframe_insert(
                data_path="rotation_euler",
                frame=frame,
            )

    if locations:
        for frame, location in locations:
            obj.location = location
            obj.keyframe_insert(
                data_path="location",
                frame=frame,
            )


def create_character(mats, total_frames):
    skin = mats["skin"]
    dark = mats["dark"]
    shirt = mats["shirt"]
    white = mats["white"]
    iris = mats["iris"]

    head = sphere(
        "3D Character Head",
        (0, 0, 3.4),
        (0.92, 0.82, 1.08),
        skin,
    )

    sphere(
        "Hair",
        (0, 0.02, 4.12),
        (0.94, 0.83, 0.40),
        dark,
    )

    # Ears
    sphere("Left ear", (-0.91, 0, 3.35), (0.18, 0.16, 0.27), skin)
    sphere("Right ear", (0.91, 0, 3.35), (0.18, 0.16, 0.27), skin)

    # Eyes
    for x in (-0.34, 0.34):
        sphere("Eye white", (x, -0.755, 3.62), (0.19, 0.09, 0.22), white)
        sphere("Eye iris", (x, -0.84, 3.61), (0.09, 0.045, 0.12), iris)
        sphere("Eye pupil", (x, -0.88, 3.61), (0.045, 0.025, 0.07), dark)

    # Nose
    sphere(
        "Nose",
        (0, -0.86, 3.35),
        (0.13, 0.15, 0.20),
        skin,
    )

    # Animated mouth
    mouth = sphere(
        "Talking mouth",
        (0, -0.835, 3.08),
        (0.23, 0.055, 0.035),
        dark,
    )

    for frame in range(1, total_frames + 1, 3):
        phase = (frame // 3) % 4
        mouth.scale.z = [0.035, 0.11, 0.055, 0.14][phase]
        mouth.keyframe_insert(
            data_path="scale",
            frame=frame,
        )

    # Smile at opening and ending
    mouth.scale.z = 0.035
    mouth.keyframe_insert(data_path="scale", frame=1)
    mouth.keyframe_insert(data_path="scale", frame=total_frames)

    # Eyebrows
    for x in (-0.34, 0.34):
        brow = sphere(
            "Eyebrow",
            (x, -0.77, 3.91),
            (0.23, 0.055, 0.055),
            dark,
        )
        brow.rotation_euler[1] = -0.12 if x < 0 else 0.12

    # Neck and torso
    cube(
        "Neck",
        (0, 0, 2.25),
        (0.42, 0.42, 0.48),
        skin,
    )

    torso = sphere(
        "Animated shirt",
        (0, 0.05, 1.55),
        (1.02, 0.58, 1.0),
        shirt,
    )

    # Arms
    left_arm = sphere(
        "Left moving arm",
        (-1.02, 0, 1.70),
        (0.30, 0.32, 0.82),
        shirt,
    )

    right_arm = sphere(
        "Right moving arm",
        (1.02, 0, 1.70),
        (0.30, 0.32, 0.82),
        shirt,
    )

    animate_object(
        left_arm,
        total_frames,
        rotations=[
            (1, (0, 0, -0.20)),
            (total_frames // 2, (0, 0, 0.32)),
            (total_frames, (0, 0, -0.20)),
        ],
    )

    animate_object(
        right_arm,
        total_frames,
        rotations=[
            (1, (0, 0, 0.20)),
            (total_frames // 2, (0, 0, -0.32)),
            (total_frames, (0, 0, 0.20)),
        ],
    )

    # Gentle head movement
    animate_object(
        head,
        total_frames,
        rotations=[
            (1, (0, 0, -0.04)),
            (total_frames // 2, (0, 0.06, 0.04)),
            (total_frames, (0, 0, -0.04)),
        ],
    )

    return torso


def setup_scene(title, total_frames):
    clear_scene()

    mats = {
        "skin": material("Warm skin", (0.72, 0.39, 0.22)),
        "dark": material("Dark hair and mouth", (0.035, 0.025, 0.035)),
        "shirt": material("Blue shirt", (0.035, 0.20, 0.65), 0.12),
        "white": material("Eye white", (0.95, 0.95, 0.95)),
        "iris": material("Eye color", (0.12, 0.35, 0.22)),
        "background": material("Deep blue background", (0.012, 0.025, 0.11)),
        "accent": material("Gold accent", (1.0, 0.52, 0.08), 0.25),
    }

    cube(
        "Background",
        (0, 2.0, 2.6),
        (12, 0.3, 12),
        mats["background"],
        0.05,
    )

    # Decorative floating graphics
    for index in range(7):
        angle = index * math.tau / 7
        x = math.cos(angle) * 2.2
        z = 2.6 + math.sin(angle) * 2.4

        orb = sphere(
            f"Floating 3D graphic {index}",
            (x, 0.9, z),
            (0.12, 0.12, 0.12),
            mats["accent"],
        )

        orb.keyframe_insert(data_path="location", frame=1)
        orb.location.z += 0.25
        orb.keyframe_insert(data_path="location", frame=total_frames)

    create_character(mats, total_frames)

    add_text(
        title[:42],
        (-2.2, -0.9, 5.3),
        0.30,
        mats["accent"],
        "3D Topic Title",
    )

    # Camera
    bpy.ops.object.camera_add(location=(0, -11, 2.65))
    camera = bpy.context.object
    camera.rotation_euler = (
        math.radians(90),
        0,
        0,
    )
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 7.6
    bpy.context.scene.camera = camera

    # Lighting
    bpy.ops.object.light_add(
        type="AREA",
        location=(-4, -5, 7),
    )
    key = bpy.context.object
    key.data.energy = 850
    key.data.shape = "DISK"
    key.data.size = 5

    bpy.ops.object.light_add(
        type="AREA",
        location=(4, -2, 3),
    )
    fill = bpy.context.object
    fill.data.energy = 450
    fill.data.size = 4

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.eevee.taa_render_samples = 16

    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = total_frames

    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = str(OUTPUT / "3d_presenter.mp4")

    scene.world.color = (0.025, 0.025, 0.025)


def get_audio_duration(audio):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    return float(result.stdout.strip())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--title", default="AI Hindi Hub")
    args = parser.parse_args()

    audio = Path(args.audio)
    if not audio.is_absolute():
        audio = ROOT / audio

    if not audio.is_file():
        raise FileNotFoundError(audio)

    if not shutil.which("ffprobe"):
        raise RuntimeError("FFprobe is required.")

    OUTPUT.mkdir(parents=True, exist_ok=True)

    duration = get_audio_duration(audio)
    total_frames = max(2, math.ceil(duration * FPS))

    setup_scene(args.title, total_frames)

    print("Rendering animated 3D presenter...")
    bpy.ops.render.render(animation=True)

    video = OUTPUT / "3d_presenter.mp4"

    if not video.is_file() or video.stat().st_size == 0:
        raise RuntimeError("3D presenter video was not generated.")

    if not PLAN.is_file():
        raise FileNotFoundError(PLAN)

    plan = json.loads(PLAN.read_text(encoding="utf-8"))

    plan["visual_source"] = "Blender 3D animated presenter"
    plan["format"] = "9:16"
    plan["resolution"] = "540x960"

    plan["scenes"] = [{
        "scene_number": 1,
        "duration_seconds": duration,
        "narration": args.title,
        "visual_description": "Animated 3D presenter with facial and hand movement",
        "video_path": str(video),
        "video_source": "Blender generated 3D animation",
    }]

    plan["total_scenes"] = 1

    PLAN.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("SUCCESS: 3D presenter generated.")
    print("Video:", video)
    print("Duration:", duration)


if __name__ == "__main__":
    main()
