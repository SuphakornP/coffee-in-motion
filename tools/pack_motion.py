"""Pack Blender's four-pose groups into bounded RGBA WebP atlases (requires Pillow)."""

import argparse
import json
import math
import time
from pathlib import Path

from PIL import Image

PUBLIC = Path(__file__).resolve().parents[1] / "public"
POSTERS = {0: "beans", 22: "grind", 53: "prepare", 88: "drip", 117: "sip"}


def centered(size, width, height):
    return (size-width)/2, (size-height)/2, (size+width)/2, (size+height)/2


def desktop_center(t):
    def smooth(start, end):
        u = max(0, min(1, (t-start)/(end-start)))
        return u*u*(3-2*u)
    # Lower the desktop framing as the mill arrives to keep the entire glass foot visible.
    return round(500 + 24*smooth(4, 14)*(1-smooth(44, 51)), 4)


def save_webp(image, path):
    partial = path.with_suffix(".part")
    image.save(partial, format="WEBP", quality=90, alpha_quality=100, method=5, exact=True)
    partial.replace(path)


def black_glaze(image, point):
    x, y = point
    patch = image.crop((x-2, y-2, x+3, y+3)).getextrema()
    return patch[3][0] >= 240 and max(channel[1] for channel in patch[:3]) <= 16


def cached_glaze_ok(path, descriptor, group, step, probes):
    points = []
    for slot in range(descriptor["n"]):
        probe = probes.get(str(group * step + slot))
        if probe is not None:
            w, h = descriptor["w"], descriptor["h"]
            x, y = probe[0] - descriptor["x"], probe[1] - descriptor["y"]
            if 2 <= x < w-2 and 2 <= y < h-2:
                points.append((slot % 2 * w + x, slot // 2 * h + y))
    if not points:
        return True
    with Image.open(path) as atlas:
        return not any(black_glaze(atlas, point) for point in points)


def pack_group(staging, manifest, group, probes):
    size = manifest["size"]
    step = manifest["groupSize"]
    cells = []
    bounds = []
    for i in range(group*step, min(len(manifest["times"]), (group+1)*step)):
        phone_h = manifest["portraitHeights"][i]
        desktop_y = manifest["desktopCenterYs"][i]
        views = {
            "desktop": ((0, desktop_y-375, size, desktop_y+375), (1000, 750)),
            "portrait": (centered(size, phone_h*.9, phone_h), (702, 780)),
        }
        with Image.open(staging / f"{i:04}.png") as source:
            if source.size != (size, size) or source.mode != "RGBA":
                raise ValueError(f"Incorrect master dimensions or alpha in pose {i}: {source.size}, {source.mode}")
            point = probes.get(str(i))
            if point is not None and black_glaze(source, point):
                raise ValueError(f"Cup exterior rendered black in pose {i} at time {manifest['times'][i]}; re-render this master")
            cell = Image.new("RGBA", source.size)
            for name, (box, dimensions) in views.items():
                # Preserve enough border for continuous resampling at fractional crop edges.
                left, top, right, bottom = box
                expanded = (max(0, math.floor(left)-3), max(0, math.floor(top)-3),
                            min(size, math.ceil(right)+3), min(size, math.ceil(bottom)+3))
                cell.paste(source.crop(expanded), expanded[:2])
                chapter = POSTERS.get(manifest["times"][i])
                if chapter:
                    poster = source.resize(dimensions, Image.Resampling.LANCZOS, box=box)
                    save_webp(poster, PUBLIC / "posters" / f"{name}-{chapter}.webp")
            bbox = cell.getchannel("A").getbbox()
            if not bbox:
                raise ValueError(f"Pose {i} is empty in both views")
            cells.append(cell)
            bounds.append(bbox)
    left, top, right, bottom = zip(*bounds)
    # External gutters also protect objects that touch a master edge from neighboring cells.
    box = (min(left)-3, min(top)-3, max(right)+3, max(bottom)+3)
    w, h = box[2]-box[0], box[3]-box[1]
    atlas = Image.new("RGBA", (2*w, 2*h))
    for slot, cell in enumerate(cells):
        atlas.paste(cell.crop(box), (slot%2*w, slot//2*h))
    save_webp(atlas, PUBLIC / "motion" / f"{group:03}.webp")
    return {"x": box[0], "y": box[1], "w": w, "h": h, "n": len(cells)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging", type=Path)
    parser.add_argument("--watch", action="store_true", help="pack completed groups while Blender is running")
    parser.add_argument("--resume", action="store_true", help="reuse current atlas groups from this render")
    args = parser.parse_args()
    layout = args.staging / "layout.json"
    while args.watch and not layout.exists():
        time.sleep(1)
    manifest = json.loads(layout.read_text())
    probes = manifest.pop("cupGlazeProbes", None)
    if not probes:
        raise ValueError("Refresh the staging layout with render_poses.py --metadata-only before packing")
    manifest["desktopCenterYs"] = [desktop_center(t) for t in manifest["times"]]
    count = len(manifest["times"])
    step = manifest["groupSize"]
    groups = math.ceil(count/step)
    out = PUBLIC / "motion"
    out.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "posters").mkdir(exist_ok=True)
    manifest["groups"] = [None] * groups
    pending = set(range(groups))
    index = out / "index.json"
    if args.resume and index.exists():
        existing = json.loads(index.read_text())
        if any(existing.get(key) != manifest[key] for key in ("size", "groupSize", "times")):
            raise ValueError("Existing atlas layout differs; repack without --resume")
        for g, descriptor in enumerate(existing["groups"]):
            atlas = out / f"{g:03}.webp"
            poses = slice(g*step, min(count, (g+1)*step))
            if any(existing.get(key, [])[poses] != manifest[key][poses]
                   for key in ("desktopCenterYs", "portraitHeights")):
                continue
            sources = [args.staging / f"{i:04}.png"
                       for i in range(g*step, min(count, (g+1)*step))]
            if (descriptor and atlas.exists() and all(p.exists() for p in sources)
                    and atlas.stat().st_mtime >= max(p.stat().st_mtime for p in sources)
                    and cached_glaze_ok(atlas, descriptor, g, step, probes)):
                manifest["groups"][g] = descriptor
                pending.remove(g)
        if args.watch or not pending:
            partial = out / "index.part"
            partial.write_text(json.dumps(manifest, separators=(",", ":")))
            partial.replace(index)
    while pending:
        ready = [g for g in sorted(pending) if all(
            (args.staging / f"{i:04}.png").exists() for i in range(g*step, min(count, (g+1)*step))
        )]
        if len(ready) < len(pending) and not args.watch:
            raise FileNotFoundError("Render all poses before packing, or use --watch during rendering")
        for group in ready:
            manifest["groups"][group] = pack_group(args.staging, manifest, group, probes)
            pending.remove(group)
            if args.watch or not pending:
                # Watch mode exposes finished groups to development and browser verification.
                partial = out / "index.part"
                partial.write_text(json.dumps(manifest, separators=(",", ":")))
                partial.replace(out / "index.json")
        if ready:
            print(f"Packed {groups-len(pending)}/{groups} groups", flush=True)
        elif pending:
            time.sleep(1)


if __name__ == "__main__":
    main()
