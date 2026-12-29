"""Build the Alpine Rise viewer with the Alpine O-ring B reference assembly."""

import json
from base64 import b64encode
from pathlib import Path

import numpy as np
import trimesh as tm

from design.core.geometry import mesh
from design.products.keychains.poppy_square.compact import compact
from design.products.keychains.poppy_square.rocker import finish_tree

from ..oring.viewer import FINISH
from ..oring_b import band as original_band
from ..oring_b.viewer import ring_data as circular_data
from . import band, mechanism

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent / "oring_b" / "Alpine-oring-B.glb"


def encoded(data):
    return b64encode(data).decode("ascii")


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine Rise",
        extras={
            "use": "Keychain prototype only. Never use for climbing or load support.",
            "pose": "Grips released. The rubber O-ring is installed under tension.",
            "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine Rise")
    solids = mechanism.assembly()
    for name, solid in solids.items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        side = side or {"Screw": "R", "Nut": "L"}.get(kind, "")
        label = role + {"R": " - front", "L": " - rear", "": ""}[side]
        source = band.mesh(0, 0) if kind == "O-ring" else mesh(solid)
        view = tm.graph.smooth_shade(source, np.deg2rad(32), facet_minarea=None)
        view.apply_scale(0.001)
        view.metadata.clear()
        view.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=role,
                baseColorFactor=list(bytes.fromhex(color)) + [255],
                metallicFactor=0.72 if kind in ("Screw", "Nut") else 0.02,
                roughnessFactor=0.64 if kind == "O-ring" else 0.40,
            )
        )
        scene.add_geometry(view, geom_name=label, node_name=label)
    raw = tm.exchange.gltf.export_glb(
        scene, include_normals=True, tree_postprocessor=finish
    )
    path = HERE / "Alpine-rise.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == len(solids)
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    # The GLB holds the full installed assembly. The browser sweeps a new
    # circular cross section along the O-ring path for each pair of grip angles.
    return compact(raw, skip=["O-ring"]), model


def ring_data(totals):
    """Contact geometry in the right shoe's local frame. S is symmetric."""
    return {
        "color": list(bytes.fromhex(FINISH["O-ring"][1])),
        "cord": band.CORD,
        "z": band.Z,
        "axle": band.AXLE_R,
        "center": list(band.CENTER),
        "shape": band.S.ravel().tolist(),
        "start": float(band.START),
        "steps": band.ARC_STEPS,
        "sections": band.SECTION,
        "strain": [
            round(float(band.section(band.length_base(t))[1]), 9) for t in totals
        ],
    }


def comparison(model, previous):
    """Reuse identical parts, and include the original CAD for changed solids."""
    assert set(previous.geometry) == set(model.geometry)
    skip = {"O-ring"}
    for name, old in previous.geometry.items():
        new = model.geometry[name]
        if (
            np.array_equal(old.vertices, new.vertices)
            and np.array_equal(old.faces, new.faces)
            and np.array_equal(old.vertex_normals, new.vertex_normals)
        ):
            skip.add(name)
    print("Original differences:", sorted(set(previous.geometry) - skip))
    return compact(ORIGINAL.read_bytes(), skip=skip)


def build():
    raw, model = geometry()
    previous = tm.load_scene(ORIGINAL, process=False)
    travel = mechanism.LIMIT
    totals = np.linspace(0, 2 * travel, 8 * travel + 1)
    crown = np.asarray(mechanism.crown().exterior.coords)
    angles = np.deg2rad(np.arange(travel + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": travel,
        "reach": reach.round(5).tolist(),
        "original": circular_data(original_band),
        "ring": ring_data(totals),
        "riseTorque": [round(float(band.torque(t)), 7) for t in totals],
        "bTorque": [round(float(band.torque_b(t)), 7) for t in totals],
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__CAD_BINARY__": encoded(raw),
        "__ORIGINAL__": encoded(comparison(model, previous)),
        "__THICKNESS__": f"{1000 * model.extents[2]:.1f}",
        "__PRINTS__": str(len(mechanism.printable())),
        "__RING_SIZE__": f"{band.ID:g} × {band.CORD:g} mm",
        "__MODULUS__": f"{band.MODULUS:g}",
    }.items():
        assert code in page
        page = page.replace(code, content)
    dest = HERE / "Alpine-rise.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
