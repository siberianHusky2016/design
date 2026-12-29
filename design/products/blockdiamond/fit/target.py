"""Visual .3 target only. Pair the native reference head with the fitted hand parts.

Run from the checkout after generating fit/open.glb. This study has no internal
joint or hardware design and never enters the print or motion generators.
"""

import json
import struct
from hashlib import sha256
from pathlib import Path

import numpy as np
import trimesh as tm

from design.components.hardware import wire
from design.core.geometry import mesh_of
from references.cams.BlackDiamond.compare import pack

from .. import assembly as a
from .. import model as m
from ..direct.cam import stages
from ..direct.checks import wire_hits
from . import cam

ROOT = Path(__file__).resolve().parents[4]
REF = ROOT / "references/cams/BlackDiamond/Z4-0.3.glb"
FIT = cam.OUT / "open.glb"
OUT = cam.OUT / "target"
KEEP_REF = (
    "Lobe ",
    "Axle ",
    "Swaged stem head",
    "Torsion springs",
    "Wire hooks",
    "Lead ferrules",
)
KEEP_FIT = (
    "02_thumb",
    "03_fairlead",
    "04_",
    "05_trigger",
    "13_sleeve",
    "16_splice",
    "18_",
)


def materials(path):
    data = path.read_bytes()
    doc = json.loads(data[20 : 20 + struct.unpack_from("<I", data, 12)[0]])
    return {v["name"]: v["pbrMetallicRoughness"] for v in doc["materials"]}


def to_linear(srgb):
    c = np.asarray(srgb)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).tolist()


def connector(swage):
    # The swage has a 6.31 × 4.04 mm flat end. Start on that face, then
    # continue the original keyed guide section behind the blue casting.
    terminal = swage.vertices * 1000
    start = -terminal[:, 1].min()
    lower = terminal[np.abs(terminal[:, 1] + start) < 1.0e-5]
    assert np.all(np.ptp(lower[:, [0, 2]], axis=0) > [5.9, 3.9])
    u = np.linspace(0, 1, 23)
    t = u * u * (3 - 2 * u)
    stations = start + (cam.ENTRY - 0.72 - start) * u
    profiles = [m.rr(5.90 - 2.10 * q, 3.90 + 1.50 * q, 0.84 + 0.66 * q) for q in t]
    loft = stages(stations, profiles)
    rail = cam.bridge().trim_by_plane((0, -1, 0), stations[-1] - 0.01)
    core = loft + rail
    assert core.status() == m.md.Error.NoError
    # Both the contact and the CAD guide below it must remain continuous.
    assert abs(core.bounding_box()[4] + start) < 1.0e-5
    lower = (0, -1, 0)
    unaltered = cam.bridge().trim_by_plane(lower, cam.ENTRY)
    achieved = core.trim_by_plane(lower, cam.ENTRY)
    assert (unaltered - achieved).volume() + (achieved - unaltered).volume() < 1.0e-5
    return core


def wire_paths(ferrules):
    # Each reconstructed ferrule has four circumferential 20-point sections.
    # Their actual centers fix both the attachment point and the exit tangent.
    sections = (ferrules.vertices * 1000).reshape(4, 4, 20, 3)
    for section in sections:
        centers = section.mean(1)
        start = centers[-1]
        assert abs(start[1] + 14.96) < 0.02
        signs = np.sign(start[[2, 0]]).astype(int)
        side, sign = (int(v) for v in signs)
        axis = centers[-1] - centers[0]
        axis = axis / np.linalg.norm(axis)
        assert np.allclose((section[-1] - start) @ axis, 0, atol=0.00001)
        raw = cam.lead(0, side, sign)[0]
        inlet = int(np.argmin(abs(-raw[:, 1] - cam.ENTRY)))
        lower = raw[inlet:]
        end = lower[0]
        direction = lower[1] - end
        direction = direction / np.linalg.norm(direction)
        a0 = start + 0.04 * axis
        b0 = end - 0.04 * direction
        u = np.linspace(0, 1, 43)[:, None]
        path = (
            (1 - u) ** 3 * a0
            + 3 * (1 - u) ** 2 * u * (a0 + 1.85 * axis)
            + 3 * (1 - u) * u**2 * (b0 - 1.22 * direction)
            + u**3 * b0
        )
        route = np.vstack([start, path, lower])
        assert np.min(np.linalg.norm(np.diff(route, axis=0), axis=1)) > 0.001
        assert np.allclose(route[1] - route[0], 0.04 * axis)
        yield (side, sign), route


def build():
    sources = [tm.load_scene(p, process=False) for p in [REF, FIT]]
    mats = [materials(p) for p in [REF, FIT]]
    dst = tm.Scene()
    keep = {}
    for src, keys in zip(sources, (KEEP_REF, KEEP_FIT), strict=True):
        for node in src.graph.nodes_geometry:
            if node.startswith(keys):
                mat, key = src.graph[node]
                assert node == key and np.array_equal(mat, np.eye(4))
                kept = src.geometry[node]
                dst.add_geometry(kept, geom_name=node, node_name=node)
                keep[node] = kept
    assert sum(n.startswith(KEEP_REF) for n in keep) == 16
    assert sum(n.startswith(KEEP_FIT) for n in keep) == 12

    def extra(name, shape, mat):
        shape.apply_scale(0.001)
        shape.visual = tm.visual.TextureVisuals(material=mat.copy())
        dst.add_geometry(shape, geom_name=name, node_name=name)

    rail = connector(keep["Swaged stem head"])
    old = sources[1].geometry
    stem_mat = next(
        o.visual.material for n, o in old.items() if n.startswith("01_bridge")
    )
    cable_mat = next(
        o.visual.material for n, o in old.items() if n.startswith("17_cable")
    )
    extra("01_rail", mesh_of(rail), stem_mat)

    fit = [p for p in cam.build(0)[0] if p.label.startswith(KEEP_FIT)]
    fit.append(a.Item("01_rail", rail, m.WHITE))
    assert not a.overlaps(fit)
    links = {}
    for i, (key, route) in enumerate(wire_paths(keep["Lead ferrules"])):
        # Each short exposed wire stays clear of the swage and of its neighbors:
        # all points are confined to their own quadrant beyond the swage faces.
        run = route[route[:, 1] >= -cam.ENTRY]
        assert abs(run[:, 2]).min() > 2.46 + wire.WIRE / 2
        assert abs(run[:, 0]).min() > wire.WIRE / 2
        assert key not in links
        links[key] = route
        extra(f"17_cable_{i + 1}", a.tubing(route), cable_mat)
    assert len(links) == 4
    wire_hits(fit, links)

    def recolor(doc):
        # The linked reconstruction stores linear glTF material colors; fit
        # uses sRGB swatches. Convert the latter once for a consistent GLB.
        for mat in doc["materials"]:
            name = mat["name"]
            if name in mats[0]:
                mat["pbrMetallicRoughness"] = mats[0][name]
            else:
                p = mats[1][name].copy()
                p["baseColorFactor"] = [*to_linear(p["baseColorFactor"][:3]), 1.0]
                mat["pbrMetallicRoughness"] = p
        doc["asset"]["extras"] = {
            "scope": "Released visual target only, no print or functional model."
        }

    OUT.mkdir(exist_ok=True, parents=True)
    path = OUT / "open.glb"
    dst.export(path, include_normals=True, tree_postprocessor=recolor)
    loaded = tm.load_scene(path, process=False)
    assert len(loaded.geometry) == len(keep) + 5
    for name, g in keep.items():
        n = loaded.geometry[name]
        assert np.array_equal(g.vertices, n.vertices) and np.array_equal(
            g.faces, n.faces
        ), name
        assert n.visual.material.name == g.visual.material.name

    def size(prefix):
        points = (
            np.vstack(
                [
                    g.vertices
                    for name, g in loaded.geometry.items()
                    if name.startswith(prefix)
                ]
            )
            * 1000
        )
        return np.ptp(points, axis=0)

    span = size("Lobe ")[0]
    head = size("Axle ")[2]
    grip = size("05_trigger")[2]
    tip = -1000 * min(g.bounds[0, 1] for g in loaded.geometry.values())
    assert np.allclose([span, head, grip, tip], [22.6, 30.7, 48.0, 186.0], atol=0.003)
    assert pack(path)
    for k, route in links.items():
        assert np.isclose(abs(route[-1, 0]), wire.TUBE[2] / 2 + wire.TAIL)
        assert np.isclose(route[-1, 1], -cam.SPLICE)
        assert np.isclose(abs(route[-1, 2] - k[0] * cam.SPLICE_Z), wire.STRANDS / 2)
    assert (
        abs(
            loaded.geometry["01_rail"].bounds[1, 1]
            - keep["Swaged stem head"].bounds[0, 1]
        )
        < 0.00000005
    )
    data = {
        "scope": "Static visual target for the released .3 only. No physical spring arrangement, print files, hardware recommendations or strength predictions.",
        "inputs": [
            {
                "file": str(p.relative_to(ROOT)),
                "sha256": sha256(p.read_bytes()).hexdigest(),
            }
            for p in [REF, FIT]
        ],
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "units": "m in glTF, mm in this report",
        "origin": "Midpoint between the two axles; +Y toward the head, +Z along the axles and +X toward the size face.",
        "dimensions_mm": {
            "lobe_span": round(float(span), 4),
            "head_width": round(float(head), 4),
            "trigger_width": round(float(grip), 4),
            "axle_to_loop": round(float(tip), 4),
            "overall_height": round(float(loaded.extents[1] * 1000), 4),
        },
        "unchanged_reference_nodes": sorted(n for n in keep if n.startswith(KEEP_REF)),
        "unchanged_b4_nodes": sorted(n for n in keep if n.startswith(KEEP_FIT)),
        "custom_nodes": ["01_rail", *[f"17_cable_{i + 1}" for i in range(4)]],
        "assembly": "The unscaled commercial reconstruction retains all head nodes through the swage, hooks and ferrules. Four leads continue through the fitted guide. The new tapered collar meets the swage and joins the original rail below it.",
        "checks": "Reimported dimensions, original vertices and triangle indices for both source groups, four ferrule end planes, keyed rail below the transition, wire-to-wire and wire-to-part checks on the B4 body. The original reconstruction can contain internal overlaps.",
        "colors": "Linear glTF PBR. Use the same viewer color handling as the reference Z4.",
    }
    (OUT / "target.json").write_text(json.dumps(data, indent=2) + "\n")
    print(data["dimensions_mm"], path.stat().st_size, len(keep))


if __name__ == "__main__":
    build()
