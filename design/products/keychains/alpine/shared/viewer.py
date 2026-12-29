"""Export either Alpine model and an offline comparison of both return mechanisms."""

import json
from base64 import b64encode
from io import BytesIO
from pathlib import Path

import numpy as np
import shapely
import trimesh as tm
from scipy.spatial import cKDTree

from design.core.geometry import mesh

from ..oring_b import band
from ..oring_b import mechanism as oring
from ..single import mechanism as single
from ..single import spiral
from .compact import compact
from .finish import finish_tree

HERE = Path(__file__).resolve().parent
FINISH = {
    "Frame": ("Frame", "516170"),
    "Sleeve": ("Axle half", "AEBEC7"),
    "Screw": ("Round-head screw", "D5D9DE"),
    "Nut": ("Hex nut", "AAB2BA"),
    "Inner": ("Inner lobe", "384451"),
    "Outer": ("Outer lobe", "EAA527"),
    "Spring": ("Spiral spring", "EF7741"),
    "O-ring": ("O-ring", "F04028"),
}
NAMES = {single: "Single", oring: "O-ring B"}
FILES = {single: "Alpine-single", oring: "Alpine-oring-B"}
POSES = {
    single: "Both grips released. One printed spring connects the inner lobes.",
    oring: "Grips released. The rubber O-ring is installed under tension.",
}


def encoded(data):
    return b64encode(data).decode("ascii")


def geometry(mechanism):
    """Build the released GLB from CAD without reading another viewer or GLB."""
    title = "Alpine " + NAMES[mechanism]

    def finish(tree):
        finish_tree(tree)
        tree["scenes"][0].update(
            name=title,
            extras={
                "use": "Keychain prototype only. Never use for climbing or load support.",
                "pose": POSES[mechanism],
                "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
            },
        )

    scene = tm.Scene(base_frame=title)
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
    model = tm.load_scene(BytesIO(raw), file_type="glb", process=False)
    assert len(model.geometry) == len(solids) == 10
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print(title, "GLB dimensions (mm)", (1000 * model.extents).round(3))
    return raw, model


def spring_data(model):
    """Bind the Single mesh to the solved spring centerline and two rigid ends."""
    step = 2
    assert spiral.MAX % step == 0
    poses = np.stack([spiral.profile(t) for t in range(0, spiral.MAX + 1, step)])
    assert np.abs(poses).max() < 32.767
    tip = len(poses[0]) + 1
    assert tip <= 255
    xy = 1000 * model.geometry["Spiral spring"].vertices[:, :2]
    station = cKDTree(poses[0]).query(xy)[1] + 1
    pts = shapely.points(xy)
    station[shapely.dwithin(pts, spiral.hub() | spiral.root_land(), 0.001)] = 0
    station[shapely.dwithin(pts, spiral.lug(), 0.001)] = tip
    assert {0, tip}.issubset(station)
    return {
        "step": step,
        "bind": encoded(station.astype("u1")),
        "xy": encoded(np.rint(poses * 1000).astype("<i2")),
        "cut": single.SPRING_Z + spiral.DEPTH + 0.01,
    }


def ring_data():
    return {
        "color": list(bytes.fromhex(FINISH["O-ring"][1])),
        "diameter": band.ID,
        "cord": band.CORD,
        "peg": band.PEG_R,
        "axle": band.AXLE_R,
        "distance": band.ARM,
        "angle": 90 - band.CLOCK,
        "z": band.Z,
        "steps": band.ARC_STEPS,
        "sections": band.SECTION,
    }


def shared_levels(first, second):
    """Reuse matching triangles only if their axial coordinates can be remapped."""
    levels = {}
    for name, item in second.geometry.items():
        other = first.geometry.get(name)
        if other is None or not np.array_equal(item.faces, other.faces):
            continue
        # Compare the exact micrometre and normal grids used by compact().
        if not np.array_equal(
            np.rint(item.vertex_normals * 127), np.rint(other.vertex_normals * 127)
        ):
            continue
        a = np.rint(other.vertices * 1e6).astype(int)
        b = np.rint(item.vertices * 1e6).astype(int)
        if not np.array_equal(a[:, :2], b[:, :2]):
            continue
        pairs = np.unique(np.column_stack((a[:, 2], b[:, 2])), axis=0)
        if len(pairs) == len(np.unique(a[:, 2])):
            levels[name] = pairs[pairs[:, 0] != pairs[:, 1]].tolist()
    return levels


def build(primary):
    """Write one model's outputs, embedding both assemblies at the same scale."""
    glb, first = geometry(single)
    rubber_glb, second = geometry(oring)
    levels = shared_levels(first, second)
    travel = primary.LIMIT
    assert travel == single.LIMIT == oring.LIMIT == spiral.MAX / 2
    crown = np.asarray(primary.crown().exterior.coords)
    angles = np.deg2rad(np.arange(travel + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": travel,
        "isSingle": primary is single,
        "reach": reach.round(5).tolist(),
        "levels": levels,
        "spring": spring_data(first),
        "ring": ring_data(),
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__ROOT__": "alpSingle" if primary is single else "alpOringB",
        "__NAME__": NAMES[primary],
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__SINGLE__": encoded(compact(glb)),
        "__ORING_B__": encoded(compact(rubber_glb, skip=[*levels, "O-ring"])),
        "__THICKNESS__": f"{2 * primary.HALF:.1f}",
        "__PRINTS__": str(len(primary.printable())),
        "__EXTRA__": ""
        if primary is single
        else f"<span>·</span> 1 × {band.ID:g} × {band.CORD:g} mm O-ring",
        "__RETURN__": "One shared PETG spring"
        if primary is single
        else "One rubber O-ring",
        "__RING_SIZE__": f"{band.ID:g} × {band.CORD:g} mm",
        "__SPRING_SIZE__": f"{spiral.WIDTH:.2f} × {spiral.DEPTH:.1f} mm",
    }.items():
        assert code in page
        page = page.replace(code, content)
    base = primary.HERE / FILES[primary]
    base.with_suffix(".glb").write_bytes(glb if primary is single else rubber_glb)
    dest = base.with_suffix(".html")
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")
