"""Check the output of an A1 --slice 0 run. Does not contact the printer.

Recognizes a full single bed, the three upgrade plates or the four color plates.
Check extrusion envelopes, including brim and supports, and the programmed
cutter lifts. Neither part deformation nor internal firmware travel is modeled.
"""

import json
import math
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from shapely import contains_xy

from design.components.printing.bambu import PITCH, SETTINGS

from .parts import stem
from .printing import projects

FIELDS = re.compile(r"([XYZEIJ])([-+0-9.]+)")

# Expected physical parts and material assignments, in 1-based Bambu slots.
LOBES = {4: 3, 6: 3, 8: 3, 10: 3}
CAPS = {7: 2, 11: 2}
WHITE = {**CAPS, 5: 2, 9: 2, 12: 2, 13: 2}
BLACK = {1: 1, 2: 1}
TRIGGER = {3: 2}  # additional black volume for the eleven letters
JOBS = {
    1: ("single", [[LOBES, WHITE, TRIGGER, BLACK]]),
    3: ("upgrade", [[LOBES], [CAPS], [BLACK]]),
    4: ("by_color", [[LOBES], [WHITE], [BLACK], [TRIGGER]]),
}
HEIGHTS = ((LOBES, 11.2), (WHITE, 8.0), (CAPS, 8.0), (TRIGGER, 17.2), (BLACK, 48.0))


def materials(group):
    return sorted(list(group.items()) + ([(3, 1)] if group == TRIGGER else []))


def config(node):
    return {m.get("key"): m.get("value") for m in node.findall("metadata")}


def extrema(cmd, x, y, xx, yy, fields):
    """Include cardinal points along G2/G3 arcs, even between endpoints."""
    yield x, y
    yield xx, yy
    if cmd not in ("G2", "G3"):
        return
    cx, cy = x + fields.get("I", 0), y + fields.get("J", 0)
    r = math.hypot(x - cx, y - cy)
    assert r > 0
    sign = 1 if cmd == "G3" else -1
    start = math.atan2(y - cy, x - cx)
    span = (sign * (math.atan2(yy - cy, xx - cx) - start)) % math.tau
    for k, (dx, dy) in enumerate(((r, 0), (0, r), (-r, 0), (0, -r))):
        if not span or (sign * (k * math.pi / 2 - start)) % math.tau <= span:
            yield cx + dx, cy + dy


def check_project(cam, path, plan):
    """Match each 3MF component to the correct plate, group and slot."""
    with ZipFile(path) as z:
        cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
        settings = json.loads(z.read(SETTINGS))
    assert settings["filament_colour"] == list(cam.colors.values())
    objects = {item.get("id"): item for item in cfg.findall("object")}
    seen = set()
    for plate, expected in zip(cfg.findall("plate"), plan, strict=True):
        for instance, group in zip(
            plate.findall("model_instance"), expected, strict=True
        ):
            key = config(instance)["object_id"]
            assert key not in seen
            seen.add(key)
            parts = [config(p) for p in objects[key].findall("part")]
            actual = sorted((int(p["name"][:2]), int(p["extruder"])) for p in parts)
            assert actual == materials(group), actual
    assert seen == set(objects)


def check_paint_paths(cam, walls, bbox, plate_id):
    """Probe the two end-on outer walls of the stem in printer coordinates.

    The stem is the left and longest object in its group. Local +Z points
    along bed +X. The loop lies at the low-Y end. Each layer samples a
    different vertical strip of the artwork as the stem prints on edge.
    """
    row, col = divmod(plate_id - 1, 2)
    bounds = cam.build()[0].solid.bounding_box()
    cx = bbox["x"] - col * PITCH + stem.SIDE - bounds[2]
    cy = bbox["y"] + row * PITCH - bounds[1]
    for shape, sign, name in zip(
        stem.profiles(cam.spec), (1, -1), ("WC", str(cam.spec.size)), strict=True
    ):
        left, low, right, high = shape.bounds
        points = []
        for z, segments in walls.items():
            u = bounds[3] - z
            if not left - 0.2 < u < right + 0.2:
                continue
            for v in np.arange(low - 0.2, high + 0.2, 0.05):
                rays = [
                    sign * (x - cx + (cy + v - y) * (xx - x) / (yy - y))
                    for x, y, xx, yy in segments
                    if min(y, yy) <= cy + v < max(y, yy)
                ]
                if rays:
                    points.append((u, v, max(rays)))
        u, v, profile = np.array(points).T
        # Ignore the perimeter transition. A 0.42 mm extrusion puts its
        # centerline about 0.21 mm inside the wall, with rounded corners.
        inside = contains_xy(shape.buffer(-0.15), u, v)
        outside = ~contains_xy(shape.buffer(0.30), u, v)
        assert inside.sum() > 200 and outside.sum() > 200
        panel = np.median(profile[outside])
        depth = panel - np.median(profile[inside])
        assert abs(depth - 0.60) < 0.03, (name, depth)
        assert np.all(profile[inside] < panel - 0.30)
        assert np.all(profile[outside] > panel - 0.30)
        print(f"{name} outer wall follows the engraving, median depth {depth:.2f} mm.")


def check_plate(cam, file, report, expected):
    """Verify object order and assigned filament using actual extrusion moves."""
    assert not report["warning_message"], report["warning_message"]
    assert len(report["objects"]) == len(expected)
    cfg, order, tools, lifts = {}, [], [], []
    boxes = [[math.inf, math.inf, -math.inf, -math.inf] for _ in expected]
    heights = [0.0] * len(expected)
    colors = [set() for _ in expected]
    features = [set() for _ in expected]
    letters = defaultdict(set)
    walls = defaultdict(list)
    layer_height = 0.2
    x = y = z = 0.0
    width, role, zone, slot = 0.42, "", None, None
    for line in file.open():
        if line.startswith("; MACHINE_END_GCODE_START"):
            break
        if not order and line.startswith("; ") and " = " in line:
            key, value = line[2:].rstrip("\n").split(" = ", 1)
            cfg[key] = value
        if line.startswith("; OBJECT_ID:"):
            label = int(line.split(":")[1])
            if not order or order[-1] != label:
                assert label not in order, "Revisited a completed group"
                order.append(label)
            zone = len(order) - 1
        elif line.startswith("; filament end gcode"):
            zone = None
        elif line.startswith("; FEATURE:"):
            role = line.split(":")[1].strip()
        elif line.startswith("; LAYER_HEIGHT:"):
            layer_height = float(line.split(":")[1])
        elif line.startswith("; LINE_WIDTH:"):
            width = float(line.split(":")[1])
        elif not order and re.match(r"M620 S[012]A", line):
            slot = int(line[6]) + 1
        elif order and re.match(r"^T[012]\b", line):
            slot = int(line[1]) + 1
            tools.append(slot)
        elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            fields = {k: float(v) for k, v in FIELDS.findall(line.split(";")[0])}
            xx, yy = fields.get("X", x), fields.get("Y", y)
            z = fields.get("Z", z)
            if order and fields.get("X") == 267:
                lifts.append(z - max(heights))
            if zone is not None and fields.get("E", 0) > 0 and (xx, yy) != (x, y):
                colors[zone].add(slot)
                features[zone].add(role)
                heights[zone] = max(heights[zone], z)
                box = boxes[zone]
                for u, v in extrema(line[:2], x, y, xx, yy, fields):
                    box[0], box[1] = (
                        min(box[0], u - width / 2),
                        min(box[1], v - width / 2),
                    )
                    box[2], box[3] = (
                        max(box[2], u + width / 2),
                        max(box[3], v + width / 2),
                    )
                if (
                    expected[zone] == BLACK
                    and role in ("Outer wall", "Overhang wall")
                    and 18 < z < 30
                ):
                    walls[z - layer_height / 2].append((x, y, xx, yy))
                if expected[zone] == TRIGGER and slot == 1:
                    # Each 2.44 mm column should contain black toolpaths on
                    # each of the last three layers of the original inlay.
                    bbox = report["objects"][zone]["bbox"]
                    # Studio records project-wide X coordinates, while G-code
                    # uses plate-local X. Subtract the second-column offset.
                    middle = (
                        bbox["x"] + bbox["width"] / 2 - (report["id"] - 1) % 2 * PITCH
                    )
                    letters[z].add(round(((x + xx) / 2 - middle) / 2.44))
            x, y = xx, yy

    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == "0.4"
    assert cfg["layer_height"] == "0.2" and cfg["wall_loops"] == "4"
    assert cfg["filament_colour"].split(";") == list(cam.colors.values())
    assert cfg["filament_type"] == "PETG;PETG;PETG"
    assert cfg["print_sequence"] == "by object" and cfg["enable_prime_tower"] == "0"
    assert cfg["printable_area"] == "0x0,256x0,256x256,0x256"
    assert len(order) == len(expected)
    assert {f["id"] for f in report["filaments"]} == set.union(*colors)
    target = [2] if len(expected) > 1 else []
    if TRIGGER in expected:
        target += [1, 2, 1]
        assert letters == {h: set(range(-5, 6)) for h in (16.8, 17.0, 17.2)}, letters
    assert (
        tools == target and len(lifts) == len(tools) == report["filament_change_times"]
    )
    assert min(lifts, default=3) >= 2.999, lifts
    for i, (group, obj) in enumerate(zip(expected, report["objects"], strict=True)):
        if group == BLACK:
            check_paint_paths(cam, walls, obj["bbox"], report["id"])
        assert colors[i] == {s for _, s in materials(group)}, colors
        assert heights[i] == next(h for candidate, h in HEIGHTS if candidate == group)
        assert abs(obj["bbox"]["height"] - heights[i]) < 0.01
        assert min(boxes[i][:2]) >= 0 and max(boxes[i][2:]) <= 256, boxes[i]
        assert ("Brim" in features[i]) == (group in (TRIGGER, BLACK))
        assert ("Support" in features[i]) == (group in (WHITE, CAPS, BLACK))
    if len(expected) > 1:
        radius = float(cfg["extruder_clearance_max_radius"])
        rod = float(cfg["extruder_clearance_height_to_rod"])
        assert (radius, rod) == (73, 25) and max(heights[:-1]) < rod
        spacing = min(
            math.hypot(*(max(0, a[k] - b[k + 2], b[k] - a[k + 2]) for k in (0, 1)))
            for a, b in combinations(boxes, 2)
        )
        assert spacing >= radius, spacing
        print(f"Minimum group gap {spacing:.3f} mm. Cutter lift ≥{min(lifts):.2f} mm.")
    grams = sum(f["total_used_g"] for f in report["filaments"])
    print(f"{file.name}: {grams:.2f} g PETG, {len(tools)} changes, slots {colors}.")


def check(cam, folder, project=None):
    """Check a Studio CLI output folder against the project for this size."""
    folder = Path(folder)
    report = json.loads((folder / "result.json").read_text())
    assert report["return_code"] == 0
    plates = report["sliced_plates"]
    kind, plan = JOBS[len(plates)]
    if project is None:
        project = projects(cam, folder)[kind]
    check_project(cam, project, plan)
    for n, (plate, groups) in enumerate(zip(plates, plan, strict=True), 1):
        assert plate["id"] == n
        check_plate(cam, folder / f"plate_{n}.gcode", plate, groups)
