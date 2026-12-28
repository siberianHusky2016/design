"""Export the released Alpine Open CAD and a self-contained motion viewer."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import trimesh as tm

from design.core.geometry import mesh
from design.products.keychains.poppy_square.compact import compact
from design.products.keychains.poppy_square.rocker import finish_tree

from ..enclosed import spiral
from ..enclosed.viewer import FINISH, bindings
from . import mechanism

HERE = Path(__file__).resolve().parent
ENCLOSED = HERE.parent / "enclosed" / "Alpine-enclosed.glb"


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine Open",
        extras={
            "use": "Keychain prototype only. Never use for climbing or load support.",
            "pose": "Grips released. Both printed springs are installed under preload.",
            "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine Open")
    for name, solid in mechanism.assembly().items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        suffix = {"R": " - front", "L": " - rear", "": ""}
        if kind == "Spring":
            suffix = {"R": " - right", "L": " - left"}
        label = role + suffix[side]
        view = tm.graph.smooth_shade(mesh(solid), np.deg2rad(32), facet_minarea=None)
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
    path = HERE / "Alpine-open.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == 14
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    return compact(raw), model


def comparison(model, rest):
    """Include only the Enclosed parts that differ in the two CAD assemblies."""
    previous = tm.load_scene(ENCLOSED, process=False)
    assert set(previous.geometry) == set(model.geometry)
    shared = {}
    for name, part in previous.geometry.items():
        new = model.geometry[name]
        # Reuse the viewer's quantized triangles when only the axial position
        # or thickness changes. Keep any other mesh as a full CAD export.
        if not np.array_equal(part.faces, new.faces):
            continue
        if not np.array_equal(
            np.rint(part.vertex_normals * 127), np.rint(new.vertex_normals * 127)
        ):
            continue
        src = np.rint(new.vertices * 1e6).astype(int)
        dst = np.rint(part.vertices * 1e6).astype(int)
        if not np.array_equal(src[:, :2], dst[:, :2]):
            continue
        if name.startswith("Spiral spring") and not np.array_equal(src, dst):
            continue
        levels = np.unique(np.column_stack((src[:, 2], dst[:, 2])), axis=0)
        if len(levels) == len(np.unique(src[:, 2])):
            shared[name] = levels[levels[:, 0] != levels[:, 1]].tolist()
    print(f"Shared meshes: {len(shared)} of {len(model.geometry)}")
    old_bind = None
    if any(
        k.startswith("Spiral spring") and k not in shared for k in previous.geometry
    ):
        old_bind = bindings(previous, rest)
    return (
        compact(ENCLOSED.read_bytes(), skip=shared),
        old_bind,
        shared,
        previous.extents[2],
    )


def build():
    raw, model = geometry()
    # Pack solver coordinates on the same micrometre grid as the viewer CAD.
    step = 2
    assert spiral.MAX % step == 0
    poses = np.stack([spiral.profile(deg) for deg in range(0, spiral.MAX + 1, step)])
    assert np.abs(poses).max() < 32.767
    previous, old_bind, levels, old_thickness = comparison(model, poses[0])
    crown = np.asarray(mechanism.crown().exterior.coords)
    angles = np.deg2rad(np.arange(spiral.MAX + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": spiral.MAX,
        "step": step,
        "reach": reach.round(5).tolist(),
        "bind": bindings(model, poses[0]),
        "oldBind": old_bind,
        "levels": levels,
        "xy": b64encode(np.rint(poses * 1000).astype("<i2")).decode("ascii"),
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__CAD_BINARY__": b64encode(raw).decode("ascii"),
        "__ENCLOSED__": b64encode(previous).decode("ascii"),
        "__THICKNESS__": f"{1000 * model.extents[2]:.1f}",
        "__PREV_THICKNESS__": f"{1000 * old_thickness:.1f}",
        "__FORK__": f"{mechanism.END - mechanism.START:g}",
        "__SPRING__": f"{spiral.WIDTH:.2f} × {spiral.DEPTH:.1f}",
    }.items():
        assert code in page
        page = page.replace(code, content)
    dest = HERE / "Alpine-open.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
