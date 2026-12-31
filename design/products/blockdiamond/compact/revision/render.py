"""Render matched orthographic views of the two CAD assemblies with Mitsuba."""

import argparse

import numpy as np
from PIL import Image

from .model import OUT
from .specs import BLUE, STROKE

# Longitudinal center, width in mm, height in mm, yaw, pitch, page rotation.
VIEWS = {
    "whole": (85, 217, 71, -57, 5, 90),
    "head": (3.6, 72, 48, -53, 13, 0),
    "loop": (136, 112, 48, -60, 0, 90),
    "guide": (50, 69, 54, -50, 4, 90),
    "side": (122, 62, 25, -8, 0, 90),
    "top": (1, 66, 36, -81, 5, 0),
}


def view(pose, key, width, spp, output=OUT):
    from ... import render as rt

    center, field, high, yaw, pitch, roll = VIEWS[key]
    parts = rt.read_parts(output / f"{pose}.glb")
    rot = rt.rotate(roll, 2) @ rt.rotate(pitch, 0) @ rt.rotate(yaw, 1)
    for p in parts:
        p.shape.apply_translation([0, center, 0])
        p.shape.apply_transform(rot)
    keep = [
        p
        for p in parts
        if all(p.shape.bounds[0, :2] < np.array([field, high]) / 2)
        and all(p.shape.bounds[1, :2] > -np.array([field, high]) / 2)
    ]
    floor = min(p.shape.bounds[0, 2] for p in keep)
    for p in keep:
        p.shape.apply_translation([0, 0, 0.8 - floor])
    return trace(keep, field, width, round(width * high / field), spp)


def detail(key, width, spp):
    """Use the actual end faces. Inspection colors distinguish the dark parts."""
    from design.core.geometry import mesh

    from ... import model as colors
    from ... import render as rt
    from . import body, head, protector

    parts = []

    def add(g, color):
        parts.append(rt.Part("detail", 0, "detail", color, False, mesh(g)))

    if key == "cuffs":
        y, field, yaw, pitch = 49.3, 51, -65, -8
        add(protector.sleeve(), "37465c")
    elif key == "rest":
        y, field, yaw, pitch = body.REST, 57, -54, -37
        add(body.loop(), "33475e")
    else:
        assert key == "stop"
        stroke = STROKE
        y, field, yaw, pitch = body.CONTACT - 0.5, 35, -51, -12
        add(body.loop(), "176f79")
        add(body.rail(), colors.WHITE[1:])
        add(protector.trigger().translate((0, -stroke, 0)), "38495e")
        for part in head.build(1.0)[0]:
            if part.label == "16_splice":
                add(part.geom, "d37a21")
    rot = rt.rotate(90, 2) @ rt.rotate(pitch, 0) @ rt.rotate(yaw, 1)
    for item in parts:
        item.shape.apply_translation([0, y, 0])
        item.shape.apply_transform(rot)
        item.shape.apply_translation([0, 0, 110])
    return trace(parts, field, width, round(width * 0.69), spp)


def exploded(width, spp, spec=BLUE):
    """One screw-side pair, in insertion order. Omit wire and rings for clarity."""
    from design.core.geometry import mesh

    from ... import render as rt
    from . import body, head

    items, _ = head.build(0, spec=spec)
    parts = [
        rt.Part(
            "bridge",
            1,
            "bridge",
            "dde6f0",
            False,
            mesh(body.frame().trim_by_plane((0, 1, 0), -16)),
        )
    ]
    for item in items:
        if item.side != 1 or item.label[:2] not in ("06", "08", "11"):
            continue
        dz = {6: 7.0 if item.sign < 0 else 35.5, 8: 21.3, 11: 43.0}[int(item.label[:2])]
        shape = mesh(item.geom).apply_translation((0, 0, dz))
        parts.append(
            rt.Part(item.label, 0, "", item.color.removeprefix("#"), False, shape)
        )
    assert len(parts) == 6
    for item in parts:
        item.shape.apply_translation([0, 0.5, -34.5])
        item.shape.apply_transform(rt.rotate(9, 0) @ rt.rotate(66, 1))
        item.shape.apply_translation([0, 0, 65])
    return trace(parts, 85, width, round(width * 40 / 85), spp)


def trace(keep, field, width, height, spp):
    from ... import render as rt

    scene = rt.studio(keep, field, width, height, spp, "exploded")
    rgba = np.asarray(rt.mi.render(scene, seed=224))
    alpha = rgba[:, :, 3:4]
    rgb = rgba[:, :, :3] * 1.45 / np.maximum(alpha, 1e-6)
    rgb = np.minimum(rgb, 0.74) + 0.26 * (1 - np.exp(-np.maximum(rgb - 0.74, 0) / 0.26))
    rgb = np.where(
        rgb < 0.0031308, 12.92 * rgb, 1.055 * np.maximum(rgb, 0) ** (1 / 2.4) - 0.055
    )
    return Image.fromarray(
        np.uint8(np.clip(np.dstack((rgb, alpha)) * 255 + 0.5, 0, 255))
    )


def render(key, width, spp, dest):
    if key in ("cuffs", "stop", "rest"):
        detail(key, width, spp).save(dest / (key + ".webp"), quality=94, method=6)
        return
    if key == "pair":
        exploded(width, spp).save(dest / "pair.webp", quality=94, method=6)
        return
    for pose in ("open", "prior"):
        path = dest / f"{key}-{pose}.webp"
        view(pose, key, width, spp).save(path, quality=94, method=6)
        print(path, flush=True)


def family(output, specs, spp=9):
    """Render each head at a matching scale and the shared details only once."""
    from ... import render as rt

    rt.dr.set_thread_count(9)
    width = 1400 if spp >= 25 else 900
    details = output / "shared" / "art"
    details.mkdir(parents=True, exist_ok=True)
    for key in ("cuffs", "rest", "stop"):
        render(key, width, spp, details)
    for spec in specs:
        folder = output / spec.key
        dest = folder / "art"
        dest.mkdir(exist_ok=True)
        for key in ("whole", "guide", "loop", "head"):
            if key in ("guide", "loop"):
                path = details / f"{key}-open.webp"
                if spec != specs[0]:
                    continue
            else:
                path = dest / f"{key}-open.webp"
            view("open", key, width, spp, folder).save(path, quality=94, method=5)
        exploded(width, spp, spec).save(dest / "pair.webp", quality=94, method=5)
        print(f"Rendered {spec.label} {spec.size}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spp", type=int, default=64)
    ap.add_argument("--width", type=int, default=1500)
    ap.add_argument(
        "views",
        nargs="*",
        default=["whole", "head", "loop", "guide", "pair", "stop", "rest", "cuffs"],
    )
    args = ap.parse_args()
    from ... import render as rt

    rt.dr.set_thread_count(9)
    dest = OUT / "art"
    dest.mkdir(exist_ok=True)
    for key in args.views:
        render(key, args.width, args.spp, dest)
