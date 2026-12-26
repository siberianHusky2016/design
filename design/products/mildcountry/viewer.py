"""Generate an offline viewer directly from a MildCountry assembly."""

import json
from pathlib import Path
from urllib.parse import quote

import numpy as np
import trimesh

from design.components.hardware import wire
from design.core import viewer as v
from design.core.geometry import mesh as triangulate
from design.core.geometry import post
from design.products.mildcountry import finger_fit, printing
from design.products.mildcountry.parts import stem, wires
from design.products.mildcountry.specs import HALF

INFO = {
    "#6-32 × 2 in screw": (
        (0, 114, 0),
        "Paulin 846-725. Use the entire 50.8 mm screw. Insert it through the top of the bridge. Use a long #1 square driver.",
    ),
    "Stem": (
        (0, -29, 0),
        "Face the WC circle toward MILDCOUNTRY. Paint both recesses white after printing. Read the size with the loop up.",
    ),
    "Bridge": (
        (0, 0, 0),
        "The same bridge fits all three sizes. Point both axle flats toward the thumb loop and seat each collar in its pocket.",
    ),
    "Trigger": (
        (-44, -29, 0),
        "Both cable pairs moved 1.5 mm toward the stem. The extended wings leave 16 mm between the outside flare and each tip.",
    ),
    "Axle A": (
        (0, 0, -147),
        "With the WC logo facing you, insert A from the left into the front bore. Grooves near center. Flat toward loop.",
    ),
    "Axle B": (
        (0, 0, 147),
        "Insert B from the right through the rear bore. Grooves near the ends. Flat toward loop.",
    ),
    "#6-32 hex nut": (
        (26, -29, 0),
        "Insert the nut through the opening on the size side below the trigger. The slot holds two flats.",
    ),
}
STACK = {
    "inner lobe": (
        17,
        "The pivot turns on B. Point the stud toward the bridge. The return runs around A.",
    ),
    "spacer": (31, "Slide the flat 4 mm spacer over both axles between the lobes."),
    "outer lobe": (
        45,
        "The pivot turns on A. Point the stud toward the cap. The return runs around B.",
    ),
    "cap": (
        62,
        "Press over the two round ends. Seat the outer lobe boss in the pocket on A. Check both split tips inside the rims.",
    ),
}


def geometry(groups, colors):
    meshes = []
    overlay = []
    offset = 0
    for i, (_, color, solid) in enumerate(groups):
        mesh = triangulate(solid)
        if i:
            overlay.append(
                (
                    colors[color],
                    v.encode(np.arange(offset, offset + len(mesh.faces)), "<u4"),
                )
            )
        meshes.append(mesh)
        offset += len(mesh.faces)
    mesh = trimesh.util.concatenate(meshes)
    bits = 16 if len(mesh.vertices) < 65536 else 32
    return (
        v.encode(mesh.vertices),
        v.encode(mesh.faces, "<u2" if bits == 16 else "<u4"),
        bits,
        tuple(overlay),
    )


def dataset(cam):
    """Store print IDs and the physical joint section alongside the 101 poses."""
    layout = printing.zones(cam)
    steps = np.linspace(0, 1, v.STEPS + 1)
    poses = np.array([cam.transforms(t) for t in steps])
    shapes = {}
    parts = []
    zones = {n: i for i, (_, _, positions) in enumerate(layout, 1) for n in positions}
    assert sorted(zones) == list(range(1, 14))

    def shape(groups):
        return shapes.setdefault(geometry(groups, cam.colors), len(shapes))

    for n, part in enumerate(cam.build() + cam.hardware(), 1):
        if part.name in INFO:
            shift, note = INFO[part.name]
        else:
            side, what = part.name.split(" ", 1)
            z, note = STACK[what]
            shift = (0, 0, z if side == "Right" else -z)
        zone = zones.get(n)
        groups = cam.materials(n) if zone else [(part.name, None, part.solid)]
        row = {
            "name": part.name,
            "number": n,
            "plate": zone,
            "byColor": printing.PLATE_ORDER.index(zone - 1) + 1 if zone else None,
            "shared": n in printing.SHARED_PARTS,
            "trim": None,
            "color": part.color,
            "metal": not zone,
            "material": layout[zone - 1][0] if zone else "Hardware",
            "note": note,
            "shift": shift,
            "shape": shape(groups),
            "poses": v.movement(poses[:, n - 1]),
        }
        if n in (1, 2):
            half = part.solid.trim_by_plane(part.matrix[2, :3], -part.matrix[2, 3])
            row["section"] = shape([(part.name, None, half)])
        if n == 1:
            assert len(groups) == 1 and groups[0][1] == "Black"
            # Keep the paint separate so the unpainted view is exactly the STL.
            row["paintShape"] = shape([("Paint", None, stem.paint(cam.spec))])
            # The recessed floors receive less light than the surrounding panel.
            # Match only triangles on these planes, never the outer stem skin.
            mesh = triangulate(part.solid)
            z = np.abs(mesh.triangles[:, :, 2] - stem.SIDE)
            floor = np.all(np.isclose(z, stem.FLOOR), axis=1)
            assert np.isclose(
                mesh.area_faces[floor].sum(),
                sum(p.area for p in stem.profiles(cam.spec)),
            )
            row["floor"] = v.encode(np.flatnonzero(floor), "<u4")
            panel = np.all(np.isclose(z, stem.PANEL), axis=1)
            row["panel"] = v.encode(np.flatnonzero(panel), "<u4")
        parts.append(row)

    tubes = [dict(cam.paths(t, frames=True)) for t in steps]
    od, bore, h = wire.TUBE
    barrel = shape([("Tube", None, post(od, h, -h / 2, hole=bore))])
    for name in tubes[0]:
        for end, label in enumerate(("upper", "lower")):
            distance = wires.LOWER if end else wires.UPPER
            origin = "trigger" if end else "lobe eye"
            parts.append(
                {
                    "name": f"{name} {label} crimp",
                    "number": 0,
                    "trim": None,
                    "color": "#8C969F",
                    "metal": True,
                    "kind": "cords",
                    "note": f"Tube center {distance:g} mm from the {origin}.",
                    "shift": (0, 0, 0),
                    "shape": barrel,
                    "poses": v.movement(np.array([row[name][end] for row in tubes])),
                }
            )
    gauges = finger_fit.seats(cam.rail)
    clearances = [
        finger_fit.clearance(gauges, -cam.spec.pull(t), dict(cam.paths(t)), frames)
        for t, frames in zip(steps, tubes, strict=True)
    ]
    kit = {
        "fingers": {
            "offset": finger_fit.CENTER,
            "gauges": [[g.diameter, g.height] for g in gauges],
            "clearance": np.round(clearances, 3).tolist(),
        },
        "parts": parts,
        "axles": [-HALF, HALF],
        "routes": v.routing([cam.lines(t) for t in steps]),
    }
    return json.dumps(
        {"kits": {str(cam.spec.size): kit}, "shapes": list(shapes)},
        separators=(",", ":"),
    )


def export(cam, output, guide="index.html"):
    """Link only to print projects available in this specific build."""
    projects = printing.projects(cam, output.parent)
    labels = {"by_color": "By color", "single": "One plate", "sized": "5 parts"}
    links = [f'<a href="{quote(guide)}">Build guide</a>']
    for key, caption in labels.items():
        if key in projects:
            links.append(
                f'<a href="{quote(projects[key].name)}" download>{caption} ↓</a>'
            )
    spec = cam.spec
    tokens = {
        "{{model}}": "MildCountry V2.5",
        "{{label}}": f"{spec.accent} #{spec.size}",
        "{{size}}": str(spec.size),
        "{{joint_y}}": f"{-cam.joint.head_seat - 25:g}",
        "{{head_height}}": f"{max(78, 2 * spec.radius):g}",
        "<!-- DOWNLOADS -->": "".join(links),
        "<!-- THREE -->": v.three_library(),
        "/* KITS */": dataset(cam),
    }
    page = Path(__file__).with_name("viewer.html.in").read_text()
    for token, content in tokens.items():
        if token not in page:
            raise ValueError(f"Missing viewer token {token}")
        page = page.replace(token, content)
    output.write_text(page)
    return output
