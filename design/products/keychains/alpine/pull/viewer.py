"""Make the offline Alpine pull-trigger inspector from the installed CAD."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import trimesh as tm

from design.core.geometry import mesh
from design.products.keychains.alpine.shared.compact import compact
from design.products.keychains.alpine.shared.finish import finish_tree

from . import leaf, mechanism

HERE = Path(__file__).resolve().parent
FINISH = {
    "Frame": ("Frame", "526271"),
    "Trigger": ("Trigger", "222A30"),
    "Sleeve": ("Printed sleeve", "C1CCD1"),
    "Screw": ("Round-head screw", "D5D9DE"),
    "Nut": ("Hex nut", "AAB2BA"),
    "Bar": ("Printed follower", "ADB8BF"),
    "Inner": ("Inner lobe", "353E47"),
    "Outer": ("Outer lobe", "EAA527"),
    "Leaf": ("PETG leaf", "E78A19"),
}


def path_at(angle):
    a = np.deg2rad(leaf.ANGLE)
    base = leaf.ROOT - 1.45 * np.array([np.sin(a), np.cos(a)])
    return np.vstack([base, leaf.profile(angle)])


def spring(side):
    path = path_at(0)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    a = np.deg2rad(leaf.ANGLE)
    t[0] = [np.sin(a), np.cos(a)]
    normals = t[:, ::-1] * [1, -1]
    vertices = []
    faces = []
    for i, pt in enumerate(path):
        for sign, z in [
            (-1, mechanism.BACK),
            (1, mechanism.BACK),
            (1, mechanism.FRONT),
            (-1, mechanism.FRONT),
        ]:
            x, y = pt + sign * leaf.THICK * 0.5 * normals[i]
            vertices.append((side * x, y, z))
        if i:
            for k in range(4):
                u = (i - 1) * 4 + k
                v = (i - 1) * 4 + (k + 1) % 4
                faces.extend([[u, v, v + 4], [u, v + 4, u + 4]])
    n = len(vertices) - 4
    faces.extend([[0, 2, 1], [0, 3, 2], [n, n + 1, n + 2], [n, n + 2, n + 3]])
    m = tm.Trimesh(vertices, faces, process=False)
    if m.volume < 0:
        m.invert()
    assert m.is_volume
    return m


def geometry():
    scene = tm.Scene(base_frame="Alpine pull")
    parts = {
        name: mesh(s)
        for name, s in mechanism.assembly(0).items()
        if not name.startswith("Leaf")
    }
    for side, sign in [("L", -1), ("R", 1)]:
        parts["Leaf " + side] = spring(sign)
    for name, m in parts.items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        label = role + {"R": " - right", "L": " - left", "": ""}[side]
        view = tm.graph.smooth_shade(m, np.deg2rad(32), facet_minarea=None)
        view.apply_scale(0.001)
        view.metadata.clear()
        view.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=role,
                baseColorFactor=list(bytes.fromhex(color)) + [255],
                metallicFactor=0.72 if kind in ("Screw", "Nut") else 0.02,
                roughnessFactor=0.40,
            )
        )
        scene.add_geometry(view, geom_name=label, node_name=label)
    return compact(
        tm.exchange.gltf.export_glb(
            scene, include_normals=True, tree_postprocessor=finish_tree
        )
    )


def build():
    data = {"max": leaf.MAX, "rootAngle": leaf.ANGLE, "poses": []}
    open_parts = mechanism.assembly(0)
    pts = np.concatenate(
        [
            mesh(v).vertices[:, :2]
            for k, v in open_parts.items()
            if k.startswith("Inner")
        ]
    )
    for deg in range(leaf.MAX + 1):
        angle = np.deg2rad(deg)
        reach = np.max(pts @ [np.cos(angle), np.sin(angle)])
        data["poses"].append(
            {
                "span": round(float(reach), 5),
                "dy": round(float(leaf.solve(deg).pad[1] - leaf.PY), 6),
                "xy": path_at(deg).round(6).ravel().tolist(),
            }
        )
    page = (
        (HERE / "viewer.html.in")
        .read_text()
        .replace("__MOTION__", json.dumps(data, separators=(",", ":")))
        .replace("__CAD_BINARY__", b64encode(geometry()).decode("ascii"))
    )
    dest = HERE / "Alpine-pull.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
