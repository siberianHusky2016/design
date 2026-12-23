"""Render the #2 study directly from the solids using the existing V2 studio."""

import sys
from itertools import pairwise
from math import cos, radians, sin
from pathlib import Path

import numpy as np
import trimesh

import mechanism as a

# isort: split
from cams.MildcountryV2.src import render as studio

mi, T = studio.mi, studio.T
HERE = Path(__file__).resolve().parent


def view(size, t, shifts=None):
    spec = a.m.SIZES[size]
    for part, mat in zip(a.build(size), a.transforms(size, t), strict=True):
        mat = mat.copy()
        if shifts:
            if part.name not in shifts:
                continue
            mat[:3, 3] += shifts[part.name]
        yield from studio.painted_part(part, mat, spec)
    if shifts:
        return
    for name, color, d, points in a.lines(size, t):
        segments = [
            trimesh.creation.cylinder(radius=d / 2, segment=[p, q], sections=16)
            for p, q in pairwise(points)
            if np.linalg.norm(np.subtract(p, q)) > 1e-5
        ]
        yield trimesh.util.concatenate(segments), color


def group(items, center, yaw, pitch, roll=0, scale=1):
    u, v = radians(yaw), radians(pitch)
    mat = np.eye(4)
    mat[:3, :3] = [
        [-sin(u), 0, cos(u)],
        [-cos(u) * sin(v), cos(v), -sin(u) * sin(v)],
        [-cos(u) * cos(v), -sin(v), -sin(u) * cos(v)],
    ]
    mat = trimesh.transformations.rotation_matrix(radians(roll), [0, 0, 1]) @ mat
    meshes = [
        (mesh.apply_transform(mat).apply_scale(scale), color) for mesh, color in items
    ]
    bounds = np.array([mesh.bounds for mesh, _ in meshes])
    midpoint = (bounds[:, 0].min(axis=0) + bounds[:, 1].max(axis=0)) / 2
    return [
        (mesh.apply_translation(np.asarray(center) - midpoint), color)
        for mesh, color in meshes
    ]


def spread():
    shifts = {"Head bridge": (0, 0, 0)}
    for s, name in a.m.SIDES:
        for part, gap in zip(
            ("inner lobe", "spacer", "outer lobe", "fork"), (17, 32, 45, 86)
        ):
            shifts[name + " " + part] = (0, 0, s * gap)
    for axis in ("Axle A", "Axle B"):
        shifts[axis + " screw"] = (0, 0, -164)
        shifts[axis + " nut"] = (0, 0, 110)
    return shifts


def shoot(name, items, width, pixels, samples):
    floor = min(mesh.bounds[0, 2] for mesh, _ in items) - 2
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
            "radiance": {"type": "rgb", "value": [0.26, 0.27, 0.32]},
        },
        "camera": {
            "type": "orthographic",
            "to_world": T.look_at(origin=[0, 0, 700], target=[0, 0, 0], up=[0, 1, 0])
            @ T.scale([width / 2, width / 2, 1]),
            "sampler": {"type": "stratified", "sample_count": samples},
            "film": {
                "type": "hdrfilm",
                "width": pixels[0],
                "height": pixels[1],
                "pixel_format": "rgb",
                "rfilter": {"type": "gaussian", "stddev": 0.5},
            },
        },
        "background": {
            "type": "rectangle",
            "to_world": T.translate([0, 0, floor]) @ T.scale(1000),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": [0.65, 0.65, 0.63]},
            },
        },
        "key": studio.light([-110, 150, 270], [215, 120], [6.6, 6.5, 6.36]),
        "rim": studio.light([210, 110, 85], [160, 28], [4.7, 5, 5.3]),
        "fill": studio.light([-50, -180, 120], [165, 40], [2.75, 2.8, 3.1]),
    }
    for i, (obj, color) in enumerate(items):
        key = "part" + str(i)
        scene[key] = studio.surface(key, obj, color)
    image = mi.render(mi.load_dict(scene), spp=samples, seed=33)
    bitmap = mi.Bitmap(image).convert(
        mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, srgb_gamma=True
    )
    bitmap.write(str(HERE / (name + ".png")))


def render(draft):
    # The expanded head is illustrative. The right panel omits cords and rings.
    parts = group(view(2, 0), (-124, 0, 0), 39, 7)
    parts += group(view(2, 0, spread()), (42, 64, 0), 39, 17, -1, 0.84)
    loose = {
        "Stem": (0, -28, 0),
        "Trigger": (0, 22, 0),
    }
    # Components laid out below the head so the runner opening is visible.
    parts += group(
        view(2, 0, {"Trigger": (0, 0, 0)}), (-31, -36, 0), -28, -46, -9, 1.28
    )
    parts += group(
        view(2, 0, {k: v for k, v in loose.items() if k != "Trigger"}),
        (81, -65, 0),
        -37,
        14,
        -62,
        0.91,
    )
    shoot(
        "overview",
        parts,
        356,
        (1024, 768) if draft else (1920, 1440),
        9 if draft else 225,
    )


def trial_parts(t, separate):
    from shared.cams.model import mesh_of

    from prototype import trial_stem

    kit = a.build(2)
    matrices = a.transforms(2, t)
    for i in (0, 1, 2):
        p = trial_stem() if i == 0 else kit[i]
        mat = matrices[i].copy()
        if separate:
            mat[1, 3] += 41 if i == 1 else 0
        yield mesh_of(p.solid).apply_transform(mat), "#00877D" if i == 0 else p.color


def joint_picture(draft):
    parts = group(trial_parts(1, False), (-46, 0, 0), -55, -10)
    parts += group(trial_parts(0.62, True), (39, 0, 0), -30, -12)
    shoot(
        "joint", parts, 190, (800, 712) if draft else (1440, 1282), 9 if draft else 144
    )


if __name__ == "__main__":
    if "--joint" in sys.argv:
        joint_picture("--draft" in sys.argv)
    else:
        render("--draft" in sys.argv)
