"""Studio renders of the oxide geometry. Run from repository root."""

import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mitsuba as mi
import numpy as np

from cams.MildcountryV2.src import render as base
from shared.cams import model as geometry

from . import VIEWS, snap
from .model import frame, meshes, ribbon

T = mi.ScalarTransform4f
COLORS = {
    "ink": "#eeeeea",
    "red": "#c61421",
    "body": "#272b31",
    "white": "#d5d9da",
    "steel": "#bfc6ca",
    "nut": "#a9b0b5",
    "ribbon": "#c6172c",
    "ribbon2": "#f12d39",
    "band": "#e9b55e",
}


def finish(key, obj, mat, silver):
    obj2 = base.surface(key, obj, COLORS[mat])
    if mat in ("steel", "nut"):
        bsdf = {
            "type": "roughconductor",
            "material": "Al",
            "specular_reflectance": {
                "type": "rgb",
                "value": [0.38, 0.42, 0.46] if silver else [0.035, 0.040, 0.050],
            },
            "alpha": 0.225 if silver else 0.30,
            "distribution": "ggx",
        }
    elif mat in ("ribbon", "ribbon2"):
        bsdf = {
            "type": "roughplastic",
            "alpha": 0.33,
            "int_ior": 1.48,
            "diffuse_reflectance": {"type": "rgb", "value": base.rgb(COLORS[mat])},
        }
    else:
        return obj2
    obj2.set_bsdf(mi.load_dict(bsdf))
    return obj2


def rotation(yaw=0, pitch=0, roll=0):
    a, b, c = np.radians([yaw, pitch, roll])
    ca, sa, cb, sb, cc, sc = (
        np.cos(a),
        np.sin(a),
        np.cos(b),
        np.sin(b),
        np.cos(c),
        np.sin(c),
    )
    return (
        np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]])
        @ np.array([[1, 0, 0], [0, cb, -sb], [0, sb, cb]])
        @ np.array([[ca, 0, -sa], [0, 1, 0], [sa, 0, ca]])
    )


def get(name):
    if name in ("silver", "black", "matched"):
        return [(67, 67, (10, 6, 0), 0, ([0, -31, 5], 89))], 0.81, 1
    if name == "full":
        return [(64, 64, (-30, 11, -59), 0, None)], 1.32, 1.11
    if name == "pair":
        return (
            [(64, 64, (7, 7, 0), 0, None), (82, 82, (-53, -9, 0), 0, None)],
            1.09,
            1.075,
        )
    if name == "explode":
        return [(64, 64, (-60, 13, -2), 0.86, None)], 1.34, 1.11
    if name == "anchor":
        return [(75, 75, (43, -17, 10), 0, ([0, -62, 12], 93))], 1.4, 1
    if name == "saddle":
        return [(64, 64, (38, 11, -9), 0, ([0, -138, 3], 84))], 1.25, 1
    if name == "slider":
        return [(64, 64, (-142, 30, -10), 0, None)], 1.48, 1.135
    if name == "head":
        return [(64, 64, (26, -7, -13), 0, ([0, -3, 5], 91))], 1.55, 1
    if name == "pivot":
        return [(64, 64, (-49, 20, 4), 0, None)], 1.64, 1.18
    raise ValueError(name)


def thumb_detail(name):
    """Actual solids. In the cutaway the loop is pale and the clip is red."""
    camera = {
        "grip": ((-128, -15, 4), (0, -121, 11), 64),
        "key": ((0, 0, 0), (0, snap.Y, snap.Z), 41),
        "heel": ((58, -6, -12), (4, -119, 0), 49),
        "hooks": ((-58, -6, 12), (-4, -119, 0), 49),
    }
    angles, center, width = camera[name]
    rot = rotation(*angles)
    transform = np.eye(4)
    transform[:3, :3] = rot
    transform[:3, 3] = -rot @ center
    scene = []
    for label, mat, solid in frame():
        if label == "One-piece stem":
            solid = solid.trim_by_plane((0, -1, 0), 74)
        if name == "key":
            if label.startswith("TOYTEM"):
                continue
            if label == "Snap clip":
                mat = "red"
            else:
                if label == "Thumb saddle":
                    mat = "white"
                solid = solid.trim_by_plane((0, 0, -1), -snap.Z)
        elif name == "grip":
            if label in ("Thumb saddle", "Snap clip"):
                if label == "Snap clip":
                    continue
                mat = "white"
            if label != "One-piece stem":
                solid = solid.translate((0, 0, 28))
        for piece in solid.decompose():
            obj = geometry.mesh_of(piece)
            obj.apply_transform(transform)
            scene.append((label, mat, obj))
    return scene, width, 1.15


def prep(name):
    if name in ("grip", "key", "heel", "hooks"):
        return thumb_detail(name)
    specs, aspect, pad = get(name)
    scene = []
    for front, back, rot, expl, cam in specs:
        items = meshes(front, back)
        pile = []
        for key, mat, obj, vec in items:
            if name in ("black", "matched", "silver") and mat == "ribbon":
                continue
            if name == "slider" and key != "Front trigger":
                continue
            if name == "pivot":
                if not key.startswith("Front left ") or "lower" in key:
                    continue
                vec = [
                    0,
                    0,
                    (
                        32
                        if "screw" in key
                        else (-21 if "nut" in key else (15 if "link" in key else 0))
                    ),
                ]
                obj.apply_translation(vec)
                if "link" in key:
                    obj = obj.slice_plane([0, -15, 0], [0, 1, 0])
            else:
                if name == "explode" and mat == "ribbon":
                    continue
                obj.apply_translation(np.array(vec) * expl)
            if name == "matched" and mat in ("steel", "nut"):
                # Face colour only. The socket interior and shank remain bare.
                side = -1 if key.startswith("Rear") else 1
                if "right upper" in key:
                    side *= -1
                if mat == "nut" and "axle" not in key:
                    side *= -1
                z = side * obj.triangles_center[:, 2]
                if mat == "steel":
                    centre = obj.bounds.mean(axis=0)
                    radius = np.linalg.norm(
                        obj.triangles_center[:, :2] - centre[:2], axis=1
                    )
                    tall = "axle" in key
                    mask = (z > z.max() - (2.99 if tall else 1.52)) & (
                        radius > (1.48 if tall else 1.17)
                    )
                    colour = "white" if "axle" in key else "red"
                else:
                    mask = z > z.max() - 0.27
                    colour = "white" if "upper" in key or "axle" in key else "body"
                coatings = [(mask, colour), (~mask, mat)]
            else:
                coatings = None
            transform = np.eye(4)
            R = rotation(*rot)
            transform[:3, :3] = R
            if cam is not None:
                transform[:3, 3] = -R @ cam[0]
            obj.apply_transform(transform)
            if coatings:
                for mask, color in coatings:
                    pile.append(
                        (key, color, obj.submesh([mask], append=True, repair=False))
                    )
            elif mat == "ribbon":
                u = ribbon()[1][obj.faces, 0].mean(axis=1)
                border = (u > 0.915) | (u < 0.085)
                for mask, color in [(border, "ribbon2"), (~border, "ribbon")]:
                    pile.append(
                        (key, color, obj.submesh([mask], append=True, repair=False))
                    )
            else:
                pile.append((key, mat, obj))
        if cam is None:
            low = np.min([o.bounds[0] for _, _, o in pile], axis=0)
            high = np.max([o.bounds[1] for _, _, o in pile], axis=0)
            for key, mat, obj in pile:
                obj.apply_translation(
                    [-(low[0] + high[0]) / 2, -(low[1] + high[1]) / 2, -low[2]]
                )
        scene.append(pile)
    if len(scene) > 1:
        widths = [max(o.bounds[1, 0] for _, _, o in pile) for pile in scene]
        for k, pile in enumerate(scene):
            for key, mat, mesh in pile:
                mesh.apply_translation(
                    [(-1 if k == 0 else 1) * (widths[1 - k] + 9), 0, 0]
                )
    allitems = [item for pile in scene for item in pile]
    ext = np.max([np.abs(o.bounds).max(axis=0) for _, _, o in allitems], axis=0)
    width = cam[1] if cam else 2 * max(ext[0], aspect * ext[1]) * pad
    return allitems, width, aspect


def render(name, px=700, spp=9, out=None):
    start = time.time()
    objs, width, aspect = prep(name)
    half = width / 2
    height = round(px / aspect)
    low = min(o.bounds[0, 2] for _, _, o in objs)
    ztop = max(o.bounds[1, 2] for _, _, o in objs)
    shift = (ztop + low) / 2
    for _, _, o in objs:
        o.apply_translation([0, 0, -shift])
    floor = low - shift - 1.2

    def light(pos, size, rad):
        return base.light(
            np.array(pos) * (max(1, width / 200)),
            np.array(size) * (max(1, width / 200)),
            rad,
        )

    scene = {
        "type": "scene",
        "integrator": {
            "type": "path",
            "max_depth": 5,
            "rr_depth": 3,
            "hide_emitters": True,
        },
        "environment": {
            "type": "constant",
            "radiance": {"type": "rgb", "value": [0.19, 0.21, 0.245]},
        },
        "camera": {
            "type": "orthographic",
            "to_world": T.look_at(origin=[0, 0, 700], target=[0, 0, 0], up=[0, 1, 0])
            @ T.scale([half, half, 1]),
            "sampler": {"type": "stratified", "sample_count": spp},
            "film": {
                "type": "hdrfilm",
                "width": px,
                "height": height,
                "pixel_format": "rgb",
                "rfilter": {"type": "gaussian", "stddev": 0.54},
            },
        },
        "background": {
            "type": "rectangle",
            "to_world": T.translate([0, 0, floor]) @ T.scale(1500),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": [0.32, 0.354, 0.387]},
            },
        },
        "key": light([-118, 167, 212], [130, 88], [5.6, 5.35, 5.1]),
        "edge": light([180, 90, 73], [120, 32], [4.4, 4.85, 5.15]),
        "fill": light([80, -155, 96], [155, 29], [2.15, 2.2, 2.45]),
    }
    if name in ("grip", "saddle", "key", "heel", "hooks"):
        scene["front"] = light([-110, 25, 105], [30, 90], [3.4, 3.45, 3.5])
    for i, (key, mat, obj) in enumerate(objs):
        scene["obj" + str(i)] = finish("part" + str(i), obj, mat, name == "silver")
    sc = mi.load_dict(scene)
    pixels = mi.render(sc, spp=spp, seed=144)
    pixels = mi.Bitmap(pixels)
    denoise = shutil.which("oidnDenoise")
    if denoise:
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "scene.pfm"
            pixels.write(str(data))
            subprocess.run(
                [
                    denoise,
                    "-d",
                    "cpu",
                    "--hdr",
                    str(data),
                    "-o",
                    str(Path(tmp) / "result.pfm"),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            pixels = mi.Bitmap(str(Path(tmp) / "result.pfm"))
    img = pixels.convert(
        mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, srgb_gamma=True
    )
    img.write(str((out or VIEWS) / (name + ".png")))
    print(name, width, px, height, spp, "t", round(time.time() - start, 2), flush=True)


if __name__ == "__main__":
    for name in sys.argv[3:]:
        render(name, int(sys.argv[1]), int(sys.argv[2]))
