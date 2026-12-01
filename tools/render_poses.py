"""Render genuine subframe poses. Run with Blender and pass -- staging-directory."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "studio"))
from sequence import enable_device

SIZE = 1000
GROUP = 4
CUP_ENTRY = 95
times = [i / 8 for i in range(176)]
times.extend(22 + i / 12 for i in range(240))
times.extend(42 + i / 8 for i in range(617))


def set_time(scene, t):
    f = math.floor(t)
    scene.frame_set(f, subframe=t - f)


def cup_glaze_probe(camera, cup):
    # A point just inside the camera-facing wall at mid-height, in master PNG coordinates.
    point = camera.matrix_world.normalized().inverted() @ cup.matrix_world @ Vector((0, -.4, .37))
    x = round(SIZE * (.5 + point.x / camera.data.ortho_scale))
    y = round(SIZE * (.5 - point.y / camera.data.ortho_scale))
    if 2 <= x < SIZE - 2 and 2 <= y < SIZE - 2:
        return [x, y]
    return None


def render_border(scene, camera, portrait_height):
    """Skip empty pixels, retaining both camera windows and room for denoising."""
    scale = camera.data.ortho_scale
    transform = camera.matrix_world.normalized().inverted()
    phone_width = portrait_height * .9
    half_width = phone_width / 2 + 4
    half_height = portrait_height / 2 + 4
    results = []
    graph = bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        if obj.type not in {"MESH", "CURVE", "SURFACE", "FONT"} or obj.hide_render:
            continue
        ob = obj.evaluated_get(graph)
        matrix = transform @ ob.matrix_world
        corners = [matrix @ Vector(p) for p in ob.bound_box]
        lo_x = SIZE * (.5 + min(p.x for p in corners) / scale)
        hi_x = SIZE * (.5 + max(p.x for p in corners) / scale)
        lo_y = SIZE * (.5 + min(p.y for p in corners) / scale)
        hi_y = SIZE * (.5 + max(p.y for p in corners) / scale)
        # Keep the extra vertical margin used to frame the grinder's glass foot.
        for l, b, r, t in [(0, 98, SIZE, 878),
                            (500-half_width, 500-half_height, 500+half_width, 500+half_height)]:
            x0, y0, x1, y1 = max(l, lo_x), max(b, lo_y), min(r, hi_x), min(t, hi_y)
            if x0 < x1 and y0 < y1:
                results.append((x0, y0, x1, y1))
    if not results:
        raise ValueError(f"No visible geometry at time {scene.frame_current_final}")
    l, b, r, t = zip(*results)
    render = scene.render
    render.border_min_x = max(0, math.floor(min(l) - 16)) / SIZE
    render.border_min_y = max(0, math.floor(min(b) - 16)) / SIZE
    render.border_max_x = min(SIZE, math.ceil(max(r) + 16)) / SIZE
    render.border_max_y = min(SIZE, math.ceil(max(t) + 16)) / SIZE


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    staging = Path(args[0]).resolve()
    staging.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.camera = cam = bpy.data.objects["Desktop camera"]
    phone = bpy.data.objects["Portrait camera"]
    pivot = bpy.data.objects["Mill | crank pivot"]
    cup = bpy.data.objects["06 | terracotta tasting cup"]
    set_time(scene, 22)
    start_angle = pivot.rotation_euler.z
    heights = []
    angles = []
    probes = {}
    for index, t in enumerate(times):
        set_time(scene, t)
        if max(abs(a-b) for x,y in zip(cam.matrix_world,phone.matrix_world) for a,b in zip(x,y)) > 1e-5:
            raise ValueError(f"Master and portrait cameras differ at {t}")
        heights.append(round(SIZE * phone.data.ortho_scale / cam.data.ortho_scale, 4))
        angles.append(round(math.degrees(pivot.rotation_euler.z-start_angle), 4))
        if t >= CUP_ENTRY:
            point = cup_glaze_probe(cam, cup)
            if point is not None:
                probes[str(index)] = point
    layout = dict(size=SIZE, groupSize=GROUP, times=times, portraitHeights=heights,
                  crankAngles=angles, cupGlazeProbes=probes)
    (staging / "layout.part").write_text(json.dumps(layout))
    (staging / "layout.part").replace(staging / "layout.json")
    if "--metadata-only" in args:
        return
    enable_device("--cpu" in args)
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 12
    scene.render.use_border = True
    scene.render.use_crop_to_border = False
    persistent = scene.render.use_persistent_data
    # The poster stops and full grinder revolution are available for review first.
    important = [0, 44, 77, 126, 196, 254, 258]
    groups = list(dict.fromkeys(important + list(range(43,105)) + list(range(math.ceil(len(times)/GROUP)))))
    for group in groups:
        for index in range(group*GROUP, min(len(times), (group+1)*GROUP)):
            path = staging / f"{index:04}.png"
            if path.exists():
                continue
            set_time(scene, times[index])
            # Reusing Cycles render data across poses can turn the shared wall/handle glaze black.
            scene.render.use_persistent_data = persistent and times[index] < CUP_ENTRY
            render_border(scene, cam, heights[index])
            partial = staging / f"{index:04}.part.png"
            scene.render.filepath = str(partial)
            bpy.ops.render.render(write_still=True)
            partial.replace(path)


if __name__ == "__main__":
    main()
