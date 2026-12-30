"""Render the GRIGRI keychain and split ring with Mitsuba 3.9.1."""

import argparse
from pathlib import Path

import mitsuba as mi
import numpy as np
import trimesh as tm
from scipy.optimize import brentq

from design.core.geometry import mesh, mesh_of

from . import model as m

mi.set_variant("scalar_rgb")
T = mi.ScalarTransform4f
OUT = Path("build/grigri/v3-renders")


def rgb(hex_color):
    srgb = np.array(list(bytes.fromhex(hex_color.lstrip("#")))) / 255
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    return {"type": "rgb", "value": linear.tolist()}


def surface(part):
    """Keep round contours smooth and preserve the sharp edges of lettering."""
    mesh = tm.graph.smooth_shade(part["mesh"], angle=np.deg2rad(32), facet_minarea=None)
    if part["group"] == "ring":
        material = {
            "type": "roughconductor",
            "distribution": "ggx",
            "material": "Al",
            "alpha": 0.135,
            "specular_reflectance": 0.87,
        }
    else:
        material = {
            "type": "roughplastic",
            "distribution": "ggx",
            "alpha": 0.15,
            "int_ior": 1.49,
            "diffuse_reflectance": rgb(part["color"]),
        }
    props = mi.Properties()
    props["bsdf"] = mi.load_dict(material)
    obj = mi.Mesh(
        part["name"],
        len(mesh.vertices),
        len(mesh.faces),
        props=props,
        has_vertex_normals=True,
    )
    p = mi.traverse(obj)
    p["vertex_positions"] = mesh.vertices.astype("f4").ravel()
    p["vertex_normals"] = mesh.vertex_normals.astype("f4").ravel()
    p["faces"] = mesh.faces.astype("u4").ravel()
    p.update()
    return obj


def item(part, geometry):
    return {
        "name": part.name,
        "mesh": geometry,
        "color": part.color,
        "group": part.group,
    }


def rotate_z(angle, center=(0, 0)):
    return tm.transformations.rotation_matrix(
        np.deg2rad(angle), [0, 0, 1], [*center, 0]
    )


def keychain():
    """Rest the keychain on its upper edge and the two coils of the split ring."""
    parts = [item(p, mesh(p.body)) for p in m.miniature()]
    wire = mesh_of(m.split_ring())
    back = np.vstack([p["mesh"].vertices for p in parts])

    def height_gap(a):
        z = np.array([0, np.sin(a), np.cos(a)])
        return (back @ z).min() - (wire.vertices @ z).min()

    tilt = brentq(height_gap, -0.5, 0)
    parts.append(
        {"name": "20 mm split ring", "mesh": wire, "color": m.STEEL, "group": "ring"}
    )
    move(parts, tm.transformations.rotation_matrix(tilt, [1, 0, 0]))
    return parts


def bounds(parts):
    boxes = np.array([p["mesh"].bounds for p in parts])
    return np.array([boxes[:, 0].min(0), boxes[:, 1].max(0)])


def move(parts, transform):
    for p in parts:
        p["mesh"].apply_transform(transform)


def on_paper(parts, angle):
    move(parts, rotate_z(angle))
    center = bounds(parts).mean(0)
    center[2] = bounds(parts)[0, 2] - 0.03
    move(parts, tm.transformations.translation_matrix(-center))
    return parts


def softbox(position, size, radiance):
    return {
        "type": "rectangle",
        "to_world": T.look_at(origin=position, target=[0, 0, 12], up=[0, 1, 0])
        @ T.scale([*size, 1]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": radiance}},
    }


def studio(items, width, height, spp):
    eye = np.array([-0.17, -0.29, 1])
    eye = eye / np.linalg.norm(eye)
    right = np.cross([0, 1, 0], eye)
    right /= np.linalg.norm(right)
    up = np.cross(eye, right)
    vertices = np.vstack([item["mesh"].vertices for item in items])
    xy = vertices @ np.column_stack((right, up))
    center = (xy.min(0) + xy.max(0)) / 2
    focus = center[0] * right + center[1] * up
    span = np.ptp(xy, axis=0)
    margin = 0.08
    half = max(span[0], span[1] * width / height) / (2 - 4 * margin)
    setup = {
        "type": "scene",
        "integrator": {
            "type": "path",
            "max_depth": 5,
            "rr_depth": 4,
            "hide_emitters": True,
        },
        "environment": {
            "type": "constant",
            "radiance": {"type": "rgb", "value": [0.17, 0.19, 0.22]},
        },
        "camera": {
            "type": "orthographic",
            "to_world": T.look_at(origin=focus + 700 * eye, target=focus, up=up)
            @ T.scale([half, half, 1]),
            "sampler": {"type": "stratified", "sample_count": spp},
            "film": {
                "type": "hdrfilm",
                "width": width,
                "height": height,
                "pixel_format": "rgb",
                "rfilter": {"type": "gaussian", "stddev": 0.62},
            },
        },
        "paper": {
            "type": "rectangle",
            "to_world": T.scale(1400),
            "bsdf": {
                "type": "diffuse",
                "reflectance": {"type": "rgb", "value": [0.67, 0.643, 0.61]},
            },
        },
        "key": softbox([-171, 135, 239], [175, 90], [7.48, 7.28, 7.02]),
        "strip": softbox([178, 76, 110], [31, 154], [5.22, 5.58, 6.09]),
        "fill": softbox([-70, -163, 70], [137, 38], [1.75, 1.83, 2.06]),
    }
    for i, item in enumerate(items):
        setup[f"part_{i}"] = surface(item)
    return mi.load_dict(setup)


def render(draft=False):
    items = on_paper(keychain(), 21)
    size, spp = (768, 16) if draft else (1536, 121)
    camera = studio(items, size, size, spp)
    image = mi.render(camera, spp=spp, seed=711)
    bitmap = mi.Bitmap(image).convert(
        mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, srgb_gamma=True
    )
    OUT.mkdir(parents=True, exist_ok=True)
    filename = OUT / ("mini-draft.png" if draft else "mini.png")
    bitmap.write(str(filename))
    print(filename, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    render(args.draft)
