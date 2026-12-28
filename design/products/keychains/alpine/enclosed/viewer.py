"""Export the released Alpine Enclosed CAD and a self-contained motion viewer."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import shapely
import trimesh as tm
from scipy.spatial import cKDTree

from design.core.geometry import mesh
from design.products.keychains.poppy_square.compact import compact
from design.products.keychains.poppy_square.rocker import finish_tree

from ..squeeze.viewer import FINISH as SQUEEZE
from . import mechanism, spiral

HERE = Path(__file__).resolve().parent
FINISH = {
    **SQUEEZE,
    "Core": ("Core", "8599A6"),
    "Spring": ("Spiral spring", "EF7741"),
}


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine Enclosed",
        extras={
            "use": "Keychain prototype only. Never use for climbing or load support.",
            "pose": "Grips released. Both printed springs are installed under preload.",
            "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine Enclosed")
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
    path = HERE / "Alpine-enclosed.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == 14
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    return compact(raw), model


def bindings(model, rest):
    """Attach each GLB vertex to a beam station or either rigid end fitting."""
    tree = cKDTree(rest)
    assert len(rest) <= 254
    result = {}
    for name, sign in [("right", 1), ("left", -1)]:
        part = model.geometry["Spiral spring - " + name]
        xy = (1000 * part.vertices[:, :2]) * [sign, 1]
        pts = shapely.points(xy)
        station = tree.query(xy)[1] + 1
        # Use the actual printed contours so the flats stay on the fixed core
        # and every corner of the drive tab moves with the cup.
        station[shapely.dwithin(pts, spiral.hub() | spiral.root_land(), 0.001)] = 0
        station[shapely.dwithin(pts, spiral.lug(), 0.001)] = 255
        assert {0, 255}.issubset(station)
        result[sign] = b64encode(station.astype("u1")).decode("ascii")
    return result


def build():
    raw, model = geometry()
    # Pack solver coordinates on the same micrometre grid as the viewer CAD.
    poses = np.stack([spiral.profile(deg) for deg in range(spiral.MAX + 1)])
    assert np.abs(poses).max() < 32.767
    crown = np.asarray(mechanism.crown().exterior.coords)
    angles = np.deg2rad(np.arange(spiral.MAX + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": spiral.MAX,
        "reach": reach.round(5).tolist(),
        "bind": bindings(model, poses[0]),
        "xy": b64encode(np.rint(poses * 1000).astype("<i2")).decode("ascii"),
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__CAD_BINARY__": b64encode(raw).decode("ascii"),
        "__THICKNESS__": f"{1000 * model.extents[2]:.1f}",
        "__SPRING__": f"{spiral.WIDTH:.2f} × {spiral.DEPTH:.1f}",
    }.items():
        assert code in page
        page = page.replace(code, content)
    dest = HERE / "Alpine-enclosed.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
