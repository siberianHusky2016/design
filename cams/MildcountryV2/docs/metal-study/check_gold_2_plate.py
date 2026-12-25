"""Read-only QA for the A1 Gold #2 sequential job. No printer connection.

Usage: python3 check_gold_2_plate.py SLICER_OUTPUT_DIR [PROJECT.3mf]
The folder must contain Bambu Studio's result.json and plate_1.gcode.
Bead envelopes include labeled brim and support paths. Travel checks cover
the X267 cutter moves, not firmware-internal motion or real part deformation.
"""

import json
import math
import re
import sys
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

NAMES = ("Gold lobes", "Black bridge", "White hardware", "Grip")
SLOTS = ([3] * 4, [1], [2] * 6, [1] * 2 + [2] * 4)
HEIGHTS = (11.2, 18.0, 11.8, 48.0)
FIELDS = re.compile(r"([XYZEIJ])([-+0-9.]+)")


def check_project(path):
    with ZipFile(path) as archive:
        config = ET.fromstring(archive.read("Metadata/model_settings.config"))
    assert len(config.findall("plate")) == 1
    slots = []
    objects = {obj.get("id"): obj for obj in config.findall("object")}
    for instance in config.findall("plate/model_instance"):
        obj = objects[instance.find("metadata[@key='object_id']").get("value")]
        ids = [
            int(p.find("metadata[@key='extruder']").get("value"))
            for p in obj.findall("part")
        ]
        slots.append(sorted(ids))
    assert slots == list(SLOTS), ("Unexpected volume groups", slots)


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


def check(folder):
    report = json.loads((folder / "result.json").read_text())
    assert report["return_code"] == 0
    (plate,) = report["sliced_plates"]
    assert not plate["warning_message"], plate["warning_message"]
    assert len(plate["objects"]) == 4
    config, order, tools, lifts = {}, [], [], []
    boxes = [[math.inf, math.inf, -math.inf, -math.inf] for _ in NAMES]
    colors, features = [set() for _ in NAMES], [set() for _ in NAMES]
    heights = [0.0] * 4
    x = y = z = 0.0
    role, zone, slot, width = "", None, None, 0.42
    for line in (folder / "plate_1.gcode").open():
        if line.startswith("; MACHINE_END_GCODE_START"):
            break
        if line.startswith("; ") and " = " in line and not order:
            key, value = line[2:].rstrip("\n").split(" = ", 1)
            config[key] = value
        if line.startswith("; start printing object, unique label id:"):
            label = int(line.split(":")[1])
            if not order or order[-1] != label:
                assert label not in order, "A completed group was revisited"
                order.append(label)
            zone = len(order) - 1
        elif line.startswith("; stop printing object"):
            zone = None
        elif line.startswith("; FEATURE:"):
            role = line.split(":")[1].strip()
        elif line.startswith("; LINE_WIDTH:"):
            width = float(line.split(":")[1])
        elif not order and re.match(r"M620 S[012]A", line):
            slot = int(line[6])
        elif order and re.match(r"^T[012]\b", line):
            slot = int(line[1])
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
                b = boxes[zone]
                for u, v in extrema(line[:2], x, y, xx, yy, fields):
                    b[0], b[1] = min(b[0], u - width / 2), min(b[1], v - width / 2)
                    b[2], b[3] = max(b[2], u + width / 2), max(b[3], v + width / 2)
            x, y = xx, yy

    assert (
        config["printer_model"] == "Bambu Lab A1" and config["nozzle_diameter"] == "0.4"
    )
    assert (
        config["print_sequence"] == "by object" and config["enable_prime_tower"] == "0"
    )
    assert config["printable_area"] == "0x0,256x0,256x256,0x256"
    radius, rod, offset, lid = [
        float(config["extruder_clearance_" + k])
        for k in ("max_radius", "height_to_rod", "dist_to_rod", "height_to_lid")
    ]
    assert (radius, rod, offset, lid) == (73, 25, 56.5, 256)
    assert len(order) == 4 and heights == list(HEIGHTS), (order, heights)
    assert max(heights[:-1]) < rod and max(heights) <= lid
    assert colors == [{2}, {0}, {1}, {0, 1}], colors
    assert "Brim" in features[3] and all("Support" in f for f in features[1:])
    assert tools[:2] == [0, 1] and tools[2:] == [0, 1] * 95
    assert len(lifts) == len(tools) == plate["filament_change_times"]
    assert min(lifts) >= 2.999, min(lifts)
    for name, box, h, obj in zip(NAMES, boxes, heights, plate["objects"], strict=True):
        assert min(box[:2]) >= 0 and max(box[2:]) <= 256, box
        assert abs(obj["bbox"]["height"] - h) < 0.01, obj["name"]
        print(f"{name:13} Z {h:4.1f}  XY bounds", *(round(x, 3) for x in box))
    gaps = [
        math.hypot(*(max(0, a[k] - b[k + 2], b[k] - a[k + 2]) for k in (0, 1)))
        for a, b in combinations(boxes, 2)
    ]
    assert min(gaps) >= radius, gaps
    print(
        f"Minimum group gap {min(gaps):.3f} mm including supports and brims (A1 {radius:g} mm)"
    )
    print(
        f"{len(tools)} changes, {len(tools) - 2} in grip. All X267 moves lift ≥{min(lifts):.2f} mm."
    )


if __name__ == "__main__":
    if len(sys.argv) == 3:
        check_project(Path(sys.argv[2]))
    check(Path(sys.argv[1]))
