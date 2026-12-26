"""One offline, same-scale comparison for the Toytem family."""

import base64
import gzip
import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from design.components.hardware import wire
from design.core import viewer
from design.core.geometry import mesh
from design.products.toytem.interfaces import WHITE

from .specs import RED, VERSION

HERE = Path(__file__).parent
# Sample equal fractions of the usable stroke at each tilt. Include all four
# corners where a pin reaches its stop, as well as half travel and level pull.
PULL_STEPS = 48
SPRING_STEPS = 28
TILT_STEPS = 6  # increments in either direction
PART_IDS = {
    "Frame": 1,
    "Trigger face": 2,
    "Trigger back": 3,
    "Axle sleeve": 4,
    "Nut cap": 5,
    "Spring · Front": 6,
    "Spring · Rear": 7,
    "Front inner lobe": 8,
    "Front outer lobe": 9,
    "Rear inner lobe": 10,
    "Rear outer lobe": 11,
    # 12 and 13 are spares, absent from the assembled cam.
    "Front pivot pin": 14,
    "Rear pivot pin": 15,
    "Trigger logo cover": 16,
    "Plain screw cover": 16,
    "Trigger nut cover": 17,
}


def _geometry(solid):
    """Weld normals only across smooth edges. Keep engraved details crisp."""
    obj = mesh(solid)
    smooth = obj.face_adjacency_angles < np.radians(35)
    pair = obj.face_adjacency[smooth]
    edges = obj.face_adjacency_edges[smooth]
    corners = obj.faces[pair]
    local = (corners[:, :, :, None] == edges[:, None, None, :]).argmax(axis=2)
    a, b = (pair[:, :, None] * 3 + local).transpose(1, 0, 2).reshape(2, -1)
    n = obj.faces.size
    graph = coo_matrix((np.ones(len(a), dtype=np.int8), (a, b)), shape=(n, n))
    count, labels = connected_components(graph, directed=False)
    index = np.empty(count, dtype=np.int64)
    index[labels] = obj.faces.ravel()
    points = np.rint(obj.vertices[index] * 100)
    assert np.abs(points).max() < 32767
    return (
        viewer.encode(points, "<i2"),
        viewer.encode(labels, "<u2" if count < 65536 else "<u4"),
    )


def _printed(cam, pose):
    """Split material volumes without turning the inlays into extra parts."""
    for name, color, solid, _ in pose:
        if name == "Frame":
            trim = cam.stem_trim()
            yield name, color, solid - trim
            yield name, cam.spec.color, trim
        elif name == "Plain screw cover":
            yield name, cam.cap_color, solid
        elif PART_IDS.get(name) == cam.logo_part:
            yield name, color, cam.logo_base()
            yield name, WHITE, cam.logo_inlay()
        else:
            yield name, color, solid


def _motion(cam):
    """Pack one side only. The other side has reflected wires and opposite tilt."""
    records, layout = [], []
    for shift in np.linspace(-1, 1, TILT_STEPS * 2 + 1):
        tilt = shift * cam.MAX_TILT
        offset = abs(cam.RADIUS * np.sin(np.radians(tilt)))
        for pull in np.linspace(offset, cam.STROKE - offset, PULL_STEPS + 1):
            t = pull / cam.STROKE
            angles = cam.angles(t, tilt, 1)
            assert np.allclose(angles, cam.angles(t, -tilt, -1), atol=1e-6)
            row = list(angles)
            wires = []
            for j, label in enumerate(("inner", "outer")):
                for kind, points in cam.route(t, j, side=1, tilt=tilt).items():
                    diameter = wire.WIRE if kind == "wire" else wire.ENVELOPE[0]
                    wires.append((f"{label} {kind}", len(row), len(points), diameter))
                    row.extend(np.ravel(points))
            if not layout:
                layout = wires
            assert layout == wires
            records.append(row)
    packed = np.rint(np.array(records) * 100)
    assert np.abs(packed).max() < 32767
    return {
        "poses": viewer.encode(packed, "<i2"),
        "stride": packed.shape[1],
        "wires": layout,
    }


def _kit(cam, shape):
    """Store the front lobe meshes only after verifying reflection symmetry."""
    pose = cam.rigid(0)
    parts, front = [], {}
    for name, color, solid in _printed(cam, pose):
        number = PART_IDS.get(name, 0)
        assert number or name.endswith(("screw", "nut")), name
        mirror = number in (10, 11)
        if mirror:
            original, idx = front[number - 2]
            _check_mirror(original, solid)
        elif number in (6, 7):
            idx = None
        else:
            idx = shape(solid)
        if number in (8, 9):
            front[number] = solid, idx
        parts.append(
            {
                "name": name,
                "number": number,
                "color": color,
                "shape": idx,
                "mirror": mirror,
            }
        )
    return {
        "name": cam.spec.name,
        "title": cam.title,
        "size": cam.spec.size,
        "color": cam.spec.color,
        "clock": cam.spec.clock_deg,
        "logoPart": cam.logo_part,
        "span": [cam.pair_span(t, 0, 1) for t in (1, 0)],
        "parts": parts,
        "profile": np.round(cam.lobe_profile().exterior.coords, 5).tolist(),
    }


def _check_mirror(front, rear):
    assert np.allclose(
        front.to_mesh().vert_properties[:, :3] * [1, 1, -1],
        rear.to_mesh().vert_properties[:, :3],
    )


def _springs(cam, shape):
    """One set of common PETG springs. Apply each size's key angle at display time."""
    springs = []
    for t in np.linspace(0, 1, SPRING_STEPS + 1):
        front, rear = [
            obj for name, _, obj, _ in cam.rigid(t) if name.startswith("Spring ")
        ]
        _check_mirror(front, rear)
        front = front.rotate((0, 0, -cam.spec.clock_deg))
        inner, outer = cam.angles(t, 0, 1)
        springs.append([round(inner + outer, 6), round(outer, 6), shape(front)])
    return springs


def compare(output_path):
    """Compare the photographed Red build and the current Red, with their own springs."""
    from .assemblies.cam import Toytem

    return build((Toytem.reference(RED), Toytem(RED)), output_path, comparison=True)


def _changes(cam, kit, shape):
    from shapely import Polygon
    from shapely.affinity import rotate

    from .interfaces import THICK
    from .parts import spring

    # Use the actual surface next to the seat. Profile geometry can change
    # without changing the outside span, so do not infer this from span.
    rings = [Polygon(r) for r in cam.lobe(-1).slice(THICK - 0.05).to_polygons()]
    tool = rotate(spring.tip_socket(cam.spring_spec), cam.clock_deg, origin=(0, 0))
    pocket = min(rings, key=lambda r: r.symmetric_difference(tool).area)
    assert pocket is not max(rings, key=lambda r: r.area)
    web = pocket.boundary.distance(max(rings, key=lambda r: r.area).boundary)
    kit.update(
        version="V" + cam.version,
        installed=len(cam.print_parts()) - 2,
        section=[cam.spring_spec.width, cam.spring_spec.depth],
        forces=spring.ideal_trigger_force(
            cam.spring_spec, np.linspace(0, cam.STROKE, 181)
        )
        .round(5)
        .tolist(),
        wall=round(web, 3),
        axle={
            "span": round(cam.axle_spec.span, 3),
            "headDepth": round(cam.axle_spec.head_depth, 3),
            "nutDepth": round(cam.axle_spec.nut_depth, 3),
            "headDiameter": round(2 * cam.axle_spec.head_radius, 3),
            "nutDiameter": round(2 * cam.axle_spec.nut_radius, 3),
        },
        shoulder=cam.frame_spec.shoulder_width,
        screws=cam.trigger_screw_count,
        depth=cam.grip.LOGO_DEPTH,
        springs=_springs(cam, shape),
    )
    for part in kit["parts"]:
        if part["number"] in (6, 7) or (part["number"] == 16 and cam.logo_part == 3):
            part["color"] = RED.color


def build(cams, output_path, *, comparison=False):
    """Write a portable local HTML file with no remote scripts or assets."""
    cams = sorted(cams, key=lambda cam: float(cam.spec.size))
    first = cams[0]
    shared, sized = set(first.shared_ids), set(first.sized_ids)
    assert shared.isdisjoint(sized) and shared | sized == set(
        range(1, len(first.print_parts()) + 1)
    )
    for cam in cams:
        if not comparison:
            assert (set(cam.shared_ids), set(cam.sized_ids)) == (shared, sized)
            assert cam.spring_spec == first.spring_spec
        # The three sizes share the cable mechanism, including its solver.
        assert cam.route == first.route and cam.angles == first.angles
        for key in ("STROKE", "MAX_TILT", "RADIUS", "PIVOT_Y"):
            assert getattr(first, key) == getattr(cam, key)
    shapes = {}

    def shape(solid):
        return shapes.setdefault(_geometry(solid), len(shapes))

    assert {6, 7}.issubset(shared)
    kits = [_kit(cam, shape) for cam in cams]
    if comparison:
        for cam, kit in zip(cams, kits, strict=True):
            _changes(cam, kit, shape)
    data = {
        "kits": kits,
        "comparison": comparison,
        "springs": None if comparison else _springs(first, shape),
        "motion": _motion(first),
        "shapes": list(shapes),
        "shared": sorted(shared),
        "sized": sorted(sized),
        "stroke": first.STROKE,
        "limit": first.MAX_TILT,
        "radius": first.RADIUS,
        "pivot": first.PIVOT_Y,
        "steps": PULL_STEPS,
        "tilts": TILT_STEPS,
    }
    payload = json.dumps(data, separators=(",", ":")).encode()
    html = (HERE / "viewer.html.in").read_text().replace("{{VERSION}}", f"V{VERSION}")
    if comparison:
        html = html.replace("Compare sizes", "Red 1.50 · Before and after").replace(
            "{{HEADING}}", "Red 1.50 &nbsp; / &nbsp; Before and after"
        )
    else:
        html = html.replace(
            "{{HEADING}}", f"V{VERSION} &nbsp; / &nbsp; Size comparison"
        )
    html = html.replace("<!-- THREE -->", viewer.three_library())
    html = html.replace("/* APP */", (HERE / "viewer.js").read_text())
    html = html.replace(
        "<!-- CAD -->", base64.b64encode(gzip.compress(payload, 6, mtime=0)).decode()
    )
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html)
    return path
