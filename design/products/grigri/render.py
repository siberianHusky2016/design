"""Render the reference, both prints and the clip check with Mitsuba 3.9.1.

Run python -m design.products.grigri.render [--draft] [--view desk|compare|reference|mini|pair|open|clipped].
"""

import argparse
import re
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
    steel = part["group"] == "ring" or re.search(
        r"screw|nut\b|steel", part["name"], re.IGNORECASE
    )
    finish = part.get("material")
    if finish in ("anodized", "metal", "steel"):
        material = {
            "type": "principled",
            "base_color": rgb(part["color"]),
            "metallic": {"anodized": 0.5, "metal": 0.60, "steel": 0.84}[finish],
            "roughness": {"anodized": 0.29, "metal": 0.43, "steel": 0.23}[finish],
        }
    elif finish == "ink":
        material = {"type": "diffuse", "reflectance": rgb(part["color"])}
    elif steel:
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
            "alpha": 0.25 if part["group"] == "rubber" else 0.15,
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


def mechanism(opened):
    """Pose the moving handle about its own axle, then swing the whole cam."""
    from . import spring

    cam, handle, cover = (16.0, 115.0, 110.0) if opened else (0.0, 0.0, 0.0)
    assert cam <= m.cam_limit(handle) and cover <= m.SWING
    desk = []
    for part in [*m.kit(), m.cam_letters(), *m.hardware()]:
        solid = part.body
        if part.group == "spring":
            solid = spring.solid(handle).translate((*m.H, m.SPRING_Z))
        body = mesh_of(solid)
        if part.group == "handle":
            body.apply_transform(rotate_z(handle, m.H))
        if part.group in ("handle", "rotor", "spring"):
            body.apply_transform(rotate_z(-cam, m.C))
        if part.group == "cover":
            body.apply_transform(rotate_z(-cover, m.P))
        desk.append(item(part, body))
    # Use the same stretched cord section and contact radii as the CAD checks.
    rubber = m.band.ring(0, cam).translate((*m.C, m.RING_Z - m.band.Z))
    desk.append(
        {
            "name": "O-ring",
            "mesh": mesh_of(rubber),
            "color": "#d84d27",
            "group": "rubber",
        }
    )
    return desk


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


def layout(view):
    """Keep the two sizes at a common scale when shown together."""
    if view in ("reference", "compare"):
        from . import reference

        ref = on_paper([dict(p, mesh=p["mesh"].copy()) for p in reference.parts()], -4)
        if view == "reference":
            return ref
        desk = on_paper(mechanism(False), -4)
        mini = on_paper(keychain(), -4)
        move(desk, tm.transformations.translation_matrix([84, 0, 0]))
        move(mini, tm.transformations.translation_matrix([154, -6, 0]))
        parts = ref + desk + mini
        x, y, _ = bounds(parts).mean(0)
        move(parts, tm.transformations.translation_matrix([-x, -y, 0]))
        return parts
    if view == "clipped":
        from . import clip

        # Show the side view of the clip. Rotate the assembly around its
        # long axis so that the back edge of the clip rests on the paper.
        parts = mechanism(False) + clip.records()
        move(parts, tm.transformations.rotation_matrix(0.79, [0, 1, 0]))
        return on_paper(parts, 20)
    if view == "desk":
        return on_paper(mechanism(False), 1)
    if view == "mini":
        return on_paper(keychain(), 21)
    if view == "open":
        return on_paper(mechanism(True), 12)
    desk = on_paper(mechanism(False), -18)
    mini = on_paper(keychain(), 18)
    dx = bounds(desk)[1, 0] - bounds(mini)[0, 0] + 30
    move(mini, tm.transformations.translation_matrix([dx, -4, 0]))
    desk.extend(mini)
    center = bounds(desk).mean(0)
    move(desk, tm.transformations.translation_matrix([-center[0], -center[1], 0]))
    return desk


def softbox(position, size, radiance):
    return {
        "type": "rectangle",
        "to_world": T.look_at(origin=position, target=[0, 0, 12], up=[0, 1, 0])
        @ T.scale([*size, 1]),
        "emitter": {"type": "area", "radiance": {"type": "rgb", "value": radiance}},
    }


def studio(items, width, height, spp, view):
    """Fit the orthographic frame to the projected silhouette, including the ring."""
    eye = np.array(
        {
            "desk": [0.065, -0.02, 1],
            "pair": [0.045, -0.055, 1],
            "compare": [0.015, -0.050, 1],
            "reference": [-0.046, -0.115, 1],
            "clipped": [-0.05, -0.16, 1],
            "open": [-0.30, -0.21, 1],
            "mini": [-0.17, -0.29, 1],
        }[view]
    )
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
    if view in {"desk", "pair", "compare"}:
        # Narrow light above the window makes the recessed silver cam visible.
        setup["window"] = softbox([25, 5, 370], [70, 110], [1.65, 1.65, 1.65])
    for i, item in enumerate(items):
        setup[f"part_{i}"] = surface(item)
    return mi.load_dict(setup)


def render(view, draft=False):
    items = layout(view)
    w, h = (1536, 1536) if view == "mini" else (1728, 1296)
    if view == "compare":
        w, h = 2160, 1380
    if view in ("clipped", "reference", "desk"):
        w, h = 1440, 1680
    spp = 121
    suffix = ""
    if draft:
        w, h, spp = w // 2, h // 2, 16
        suffix = "-draft"
    camera = studio(items, w, h, spp, view)
    image = mi.render(camera, spp=spp, seed=711)
    bitmap = mi.Bitmap(image).convert(
        mi.Bitmap.PixelFormat.RGB, mi.Struct.Type.UInt8, srgb_gamma=True
    )
    OUT.mkdir(parents=True, exist_ok=True)
    filename = OUT / f"{view}{suffix}.png"
    bitmap.write(str(filename))
    print(filename, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", action="store_true")
    parser.add_argument(
        "--view",
        choices=(
            "all",
            "desk",
            "both",
            "pair",
            "open",
            "mini",
            "compare",
            "reference",
            "clipped",
        ),
        default="all",
    )
    args = parser.parse_args()
    for view in ("desk", "pair", "open", "mini", "clipped", "reference", "compare"):
        if args.view in ("all", view) or (args.view == "both" and view != "mini"):
            render(view, args.draft)
