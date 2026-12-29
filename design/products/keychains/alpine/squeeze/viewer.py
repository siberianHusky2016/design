"""Build a portable open GLB and a self-contained Alpine Squeeze inspector."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import trimesh as tm

from design.core.geometry import mesh
from design.products.keychains.alpine.shared.compact import compact
from design.products.keychains.alpine.shared.finish import finish_tree

from ..pull import fan, leaf
from ..pull.viewer import path_at, spring
from . import mechanism

HERE = Path(__file__).resolve().parent
FINISH = {
    "Frame": ("Frame", "516170"),
    "Sleeve": ("Printed sleeve", "C1CCD1"),
    "Screw": ("Round-head screw", "D5D9DE"),
    "Nut": ("Hex nut", "AAB2BA"),
    "Inner": ("Inner lobe", "384451"),
    "Outer": ("Outer lobe", "EAA527"),
    "Leaf": ("PETG leaf", "EB9016"),
}


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine Squeeze",
        extras={
            "use": "Unloaded bench prototype only. No climbing or load support.",
            "pose": "Both sides released. The flexible leaves are part of the frame.",
            "axes": "Y toward the head, Z along the pivot. Positive Z is the grip side.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine Squeeze")
    parts = {
        name: mesh(s)
        for name, s in mechanism.assembly(0, 0).items()
        if not name.startswith("Leaf")
    }
    for side, sign in [("L", -1), ("R", 1)]:
        parts["Leaf " + side] = spring(sign)
    for name, m in parts.items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        suffix = {"R": " - front", "L": " - rear", "": ""}
        if kind == "Leaf":
            suffix = {"R": " - right", "L": " - left"}
        label = role + suffix[side]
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
    raw = tm.exchange.gltf.export_glb(
        scene, include_normals=True, tree_postprocessor=finish
    )
    path = HERE / "Alpine-squeeze.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == len(parts) == 13
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    return compact(raw)


def build():
    data = {"max": leaf.MAX, "rootAngle": leaf.ANGLE, "poses": []}
    pts = np.asarray(fan.profile().exterior.coords)
    for deg in range(leaf.MAX + 1):
        angle = np.deg2rad(deg)
        reach = np.max(pts @ [np.cos(angle), np.sin(angle)])
        data["poses"].append(
            {
                "span": round(float(reach), 5),
                "xy": path_at(deg).round(6).ravel().tolist(),
            }
        )
    page = (
        (HERE / "viewer.html.in")
        .read_text()
        .replace("__MOTION__", json.dumps(data, separators=(",", ":")))
        .replace("__CAD_BINARY__", b64encode(geometry()).decode("ascii"))
    )
    dest = HERE / "Alpine-squeeze.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
