"""Render the assembled tabletop toys with optional paint on treads, loop and markings.

From the repo root, install shared/cams/requirements.txt and mitsuba==3.9.1.
Run python -m cams.MildcountryV2.src.render [--draft].
"""

import argparse
import itertools
from math import cos, radians, sin
from pathlib import Path

import mitsuba as mi
import numpy as np
import trimesh

from shared.cams.model import mesh_of

mi.set_variant("scalar_rgb")
T = mi.ScalarTransform4f
OUT = Path(__file__).resolve().parents[1] / "renders"
SILVER = "#B9BEC7"
IVORY = "#FFF9E9"
CORD = "#737C85"


def painted_part(part, pose, spec):
    mesh = mesh_of(part.solid)
    if part.group in ("outer", "inner"):
        # Use the lobe's local polar coordinates before placing it on either axle.
        x, y, _ = mesh.triangles_center.T
        radius = spec.radius * np.exp(-0.258 * np.arctan2(y, x))
        tread = (np.abs(mesh.face_normals[:, 2]) < 0.1) & (np.hypot(x, y) > radius - 1.5)
        for subset, color in ((tread, SILVER), (~tread, part.color)):
            patch = mesh.submesh([subset], append=True, repair=False)
            yield patch.apply_transform(pose), color
    elif part.name == "Stem":
        mesh.apply_transform(pose)
        # A paint line across the roots of the loop, without any change to the solid.
        cut = [0, -spec.saddle - 2, 0]
        for normal, color, ink in (
            ([0, 1, 0], part.color, IVORY),
            ([0, -1, 0], SILVER, part.color),
        ):
            section = mesh.slice_plane(cut, normal)
            # Fill the floors and side walls of the two engraving depths.
            x = section.triangles[:, :, 0]
            letters = (np.isclose(x, -4.4) | np.isclose(np.abs(x), 3.8)).any(axis=1)
            letters &= section.triangles_center[:, 1] < -spec.rest
            yield section.submesh([~letters], append=True, repair=False), color
            if np.any(letters):
                yield section.submesh([letters], append=True, repair=False), ink
    else:
        yield mesh.apply_transform(pose), part.color


def assembly(size, travel):
    from cams.MildcountryV2.src import model

    parts = model.build(size)
    matrices = model.transforms(size, travel)
    for part, mat in zip(parts, matrices, strict=True):
        yield from painted_part(part, mat, model.SIZES[size])

    for label, color, diameter, points in model.lines(size, travel):
        cord = []
        for a, b in itertools.pairwise(points):
            if np.linalg.norm(np.subtract(a, b)) > 1e-5:
                cord.append(trimesh.creation.cylinder(radius=diameter / 2, segment=[a, b], sections=16))
        # A graphite braid reads clearly even on the light background.
        yield trimesh.util.concatenate(cord), CORD if label.endswith(" cord") else color


def rgb(color):
    c = np.array(list(bytes.fromhex(color.lstrip("#")))) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).tolist()


def surface(name, mesh, color):
    """Use angle-weighted normals on roundovers, keeping sharp creases flat."""
    n = mesh.face_normals.copy()
    smooth = np.zeros_like(mesh.vertices)
    for i in range(3):
        np.add.at(smooth, mesh.faces[:, i], n * mesh.face_angles[:, i, None])
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1)[:, None], 1e-18)
    normals = smooth[mesh.faces].copy()
    sharp = np.sum(normals * n[:, None], axis=2) < 0.985
    normals[sharp] = np.broadcast_to(n[:, None], normals.shape)[sharp]

    properties = mi.Properties()
    properties["bsdf"] = mi.load_dict(
        {
            "type": "roughplastic",
            "distribution": "ggx",
            "alpha": 0.185,
            "int_ior": 1.455,
            "diffuse_reflectance": {"type": "rgb", "value": rgb(color)},
        }
    )
    count = len(mesh.faces)
    shape = mi.Mesh(name, 3 * count, count, props=properties, has_vertex_normals=True)
    parameters = mi.traverse(shape)
    parameters["vertex_positions"] = mesh.triangles.astype("f4").ravel()
    parameters["vertex_normals"] = normals.astype("f4").ravel()
    parameters["faces"] = np.arange(3 * count, dtype="u4")
    parameters.update()
    return shape


def light(location, size, value):
    return {
        "type": "rectangle",
        "to_world": T.look_at(origin=location, target=[0, 0, 0], up=[0, 1, 0]) @ T.scale([*size, 1]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": value}},
    }


def gallery(views, yaw, pitch):
    """Turn the entire assembly into a camera frame with +Z facing the viewer."""
    a, b = radians(yaw), radians(pitch)
    rot = np.array(
        [
            [-sin(a), 0, cos(a)],
            [-cos(a) * sin(b), cos(b), -sin(a) * sin(b)],
            [-cos(a) * cos(b), -sin(b), -sin(a) * cos(b)],
        ]
    )
    items = []
    for size, travel, x in views:
        pose = np.eye(4)
        pose[:3, :3] = rot
        pose[0, 3] = x
        for obj, color in assembly(size, travel):
            items.append((obj.apply_transform(pose), color))
    return items


def picture(name, samples, draft):
    if name == "lineup":
        items = gallery([(1, 0, -111), (2, 0, -5), (3, 0, 106)], 39, 6)
        half_width, height_px = 162, 1240
        low = min(mesh.bounds[0, 1] for mesh, _ in items)
        high = max(mesh.bounds[1, 1] for mesh, _ in items)
        y_center = (high + low) / 2
        half_width = max(half_width, (high - low + 16) * 808 / height_px)
    else:
        items = gallery([(2, 0, -52), (2, 1, 52)], 63, -7)
        half_width, height_px = 103, 1360
        y_center = -44.2

    for mesh, _ in items:
        mesh.apply_translation([0, -y_center, 0])
    floor = min(mesh.bounds[0, 2] for mesh, _ in items) - 1
    scale = 2 if draft else 1
    scene = {
        "type": "scene",
        "integrator": {"type": "path", "max_depth": 4, "rr_depth": 3, "hide_emitters": True},
        "environment": {"type": "constant", "radiance": {"type": "rgb", "value": [0.25, 0.26, 0.31]}},
        "camera": {
            "type": "orthographic",
            "to_world": T.look_at(origin=[0, 0, 500], target=[0, 0, 0], up=[0, 1, 0])
            @ T.scale([half_width, half_width, 1]),
            "sampler": {"type": "stratified", "sample_count": samples},
            "film": {
                "type": "hdrfilm",
                "width": 1616 // scale,
                "height": height_px // scale,
                "pixel_format": "rgb",
                "rfilter": {"type": "gaussian", "stddev": 0.5},
            },
        },
        "background": {
            "type": "rectangle",
            "to_world": T.translate([0, 0, floor]) @ T.scale(1000),
            "bsdf": {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.63, 0.62, 0.59]}},
        },
        "key": light([-80, 140, 221], [190, 90], [5.95, 5.81, 5.65]),
        "rim": light([184, 99, 50], [145, 21], [4.4, 4.65, 5.0]),
        "fill": light([-70, -160, 90], [145, 33], [2.68, 2.7, 2.92]),
    }
    for i, (obj, color) in enumerate(items):
        key = f"object{i}"
        scene[key] = surface(key, obj, color)
    image = mi.render(mi.load_dict(scene), spp=samples, seed=424)
    output = Path.cwd() if draft else OUT
    output.mkdir(parents=True, exist_ok=True)
    bitmap = mi.Bitmap(image).convert(mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, srgb_gamma=True)
    bitmap.write(str(output / (name + ".png")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--draft", action="store_true", help="Write quick previews into the current directory"
    )
    args = parser.parse_args()
    for view in ("lineup", "stroke"):
        picture(view, 25 if args.draft else 196, args.draft)
