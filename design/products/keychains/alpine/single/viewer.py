"""Export Alpine Single and its portable comparison with Alpine Open."""

import json
import zlib
from base64 import b64encode
from pathlib import Path

import numpy as np
import shapely
import trimesh as tm
from scipy.spatial import cKDTree

from design.core.geometry import mesh
from design.products.keychains.poppy_square.compact import compact
from design.products.keychains.poppy_square.rocker import finish_tree

from ..enclosed import spiral as previous_spiral
from ..enclosed.viewer import FINISH as PREVIOUS
from . import mechanism, spiral

HERE = Path(__file__).resolve().parent
OPEN = HERE.parent / "open" / "Alpine-open.glb"
FINISH = {**PREVIOUS, "Sleeve": ("Axle half", "AEBEC7")}


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine Single",
        extras={
            "use": "Keychain prototype only. Never use for climbing or load support.",
            "pose": "Both grips released. One printed spring connects the inner lobes.",
            "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine Single")
    for name, solid in mechanism.assembly().items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        side = side or {"Screw": "R", "Nut": "L"}.get(kind, "")
        label = role + {"R": " - front", "L": " - rear", "": ""}[side]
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
    path = HERE / "Alpine-single.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == 10
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    return compact(raw), model


def encoded(data):
    return b64encode(data).decode("ascii")


def motion_data(model, beam, travel, names):
    """Store solved centerlines in micrometres and bind the actual CAD vertices."""
    poses = np.stack([beam.profile(deg) for deg in range(travel + 1)])
    assert np.abs(poses).max() < 32.767
    tree = cKDTree(poses[0])
    # The renderer rotates each rigid end independently of the flexible strip.
    # Index 0 is the hub. The last index after the beam is the outer tab.
    tip = len(poses[0]) + 1
    bindings = {}
    for name, sign in names:
        part = model.geometry[name]
        xy = (1000 * part.vertices[:, :2]) * [sign, 1]
        pts = shapely.points(xy)
        station = tree.query(xy)[1] + 1
        station[shapely.dwithin(pts, beam.hub() | beam.root_land(), 0.001)] = 0
        station[shapely.dwithin(pts, beam.lug(0), 0.001)] = tip
        assert {0, tip}.issubset(station)
        bindings[sign] = encoded(station.astype("<u2"))
    return {
        "max": travel,
        "bind": bindings,
        "xy": encoded(np.rint(poses * 1000).astype("<i2")),
    }


def build():
    raw, model = geometry()
    previous = tm.load_scene(OPEN, process=False)
    travel = mechanism.LIMIT
    assert travel == previous_spiral.MAX
    crown = np.asarray(mechanism.crown().exterior.coords)
    angles = np.deg2rad(np.arange(travel + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": travel,
        "reach": reach.round(5).tolist(),
        "single": motion_data(model, spiral, 2 * travel, [("Spiral spring", 1)]),
        "open": motion_data(
            previous,
            previous_spiral,
            travel,
            [("Spiral spring - right", 1), ("Spiral spring - left", -1)],
        ),
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__CAD_BINARY__": encoded(raw),
        "__OPEN__": encoded(zlib.compress(compact(OPEN.read_bytes()), 9)),
        "__THICKNESS__": f"{1000 * model.extents[2]:.1f}",
        "__PREV_THICKNESS__": f"{1000 * previous.extents[2]:.1f}",
        "__SPRING__": f"{spiral.WIDTH:.2f} × {spiral.DEPTH:.1f}",
    }.items():
        assert code in page
        page = page.replace(code, content)
    dest = HERE / "Alpine-single.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
