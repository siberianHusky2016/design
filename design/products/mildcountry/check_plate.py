"""Check the output of an A1 --slice 0 run. Does not contact the printer.

Inspect full kits, shared batches, dry fits, completion and size-specific jobs.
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
from shapely import buffer, contains_xy, linestrings, union_all

from design.components.printing.bambu import PITCH, SETTINGS

from . import printing
from .parts import cover, head, stem, trigger

FIELDS = re.compile(r"([XYZEIJ])([-+0-9.]+)")

# Expected physical parts and material assignments, in 1-based Bambu slots.
LOBES = {4: 3, 6: 3, 8: 3, 10: 3}
WHITE = {i: 2 for i in (5, 9, 7, 11, 12, 13)}
AXLES = {12: 2, 13: 2}
CAPS_SPACERS = {i: 2 for i in (5, 9, 7, 11)}
BLACK = {1: 1, 2: 1, 14: 1}
STEM = {1: 1}
BRIDGE = {2: 1, 14: 1}
COVER = {14: 1}
TRIGGER = {3: 1}  # Plus one white volume for the eleven letters.
JOBS = {
    "trigger_only": [[TRIGGER]],
    "cover_only": [[COVER]],
    "single": [[LOBES, TRIGGER, WHITE, BLACK]],
    "by_color": [[LOBES], [WHITE], [BLACK], [TRIGGER]],
    "shared": [[WHITE], [BRIDGE], [TRIGGER]],
    "fit": [[AXLES], [BRIDGE]],
    "finish": [[CAPS_SPACERS], [TRIGGER]],
    "sized": [[{i: 2 for i in LOBES}], [STEM]],
}


def read_job(folder):
    """The two-plate projects have distinct first groups."""
    report = json.loads((Path(folder) / "result.json").read_text())
    assert report["return_code"] == 0, report["error_string"]
    plates = report["sliced_plates"]
    if len(plates) == 1 and len(plates[0]["objects"]) == 1:
        name = plates[0]["objects"][0]["name"].split(" - ", 1)[-1]
        kind = {"Curved trigger": "trigger_only", "Black bridge cover": "cover_only"}[
            name
        ]
    elif len(plates) == 2:
        name = plates[0]["objects"][0]["name"]
        kind = {
            "White axles A and B": "fit",
            "White caps and spacers": "finish",
            **{f"{color} lobes": "sized" for color in ("Red", "Gold", "Blue")},
        }[name.split(" - ", 1)[-1]]
    else:
        kind = {1: "single", 3: "shared", 4: "by_color"}[len(plates)]
    return kind, JOBS[kind]


def materials(group):
    return sorted(list(group.items()) + ([(3, 2)] if group == TRIGGER else []))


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


def check_project(cam, path, kind, plan):
    """Match each 3MF component to the correct plate, group and slot."""
    with ZipFile(path) as z:
        cfg = ET.fromstring(z.read("Metadata/model_settings.config"))
        settings = json.loads(z.read(SETTINGS))
    assert settings["filament_colour"] == list(printing.palette(cam, kind).values())
    if any(12 in group for sheet in plan for group in sheet):
        for name, value in printing.AXLE_MOTION.items():
            assert settings[name] == [value], name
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
            for part in parts:
                number = int(part["name"][:2])
                assert printing.part_settings(number).items() <= part.items()
            if group in (AXLES, WHITE, CAPS_SPACERS):
                obj = config(objects[key])
                assert (
                    obj["wall_generator"] == "classic" and obj["layer_height"] == "0.12"
                )
                if group == CAPS_SPACERS:
                    assert obj["elefant_foot_compensation"] == "0.05"
                else:
                    assert printing.AXLE_GROUP.items() <= obj.items()
            if group == TRIGGER:
                obj = config(objects[key])
                assert obj["wall_loops"] == "6" and obj["enable_support"] == "1"
                assert obj["support_threshold_angle"] == "25"
                assert settings["support_on_build_plate_only"] == "1"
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


def local_origins(cam, report, expected, kind):
    """Match each part to bed XY via the slicer's physical group bounds."""
    row, col = divmod(report["id"] - 1, 2)
    layout = {
        n: xyz
        for _, _, positions in printing.zones(cam, common=kind in printing.COMMON_JOBS)
        for n, xyz in positions.items()
    }
    origins = {}
    for group, obj in zip(expected, report["objects"], strict=True):
        bbox = obj["bbox"]
        corner = np.array([bbox["x"] - col * PITCH, bbox["y"] + row * PITCH])
        parts = {n: printing.placed(cam, n, *layout[n])[1] for n in group}
        shift = corner - np.min([p.bounds[0, :2] for p in parts.values()], axis=0)
        for n, part in parts.items():
            # For bridge 02 the reference plane is at the center of the axle bores.
            origins[n] = part.bounds.mean(axis=0)[:2] + shift
            if n == 2:
                origins[n] -= (
                    np.array(cam.build()[1].solid.bounding_box())
                    .reshape(2, 3)
                    .mean(axis=0)[:2]
                )
        assert abs(max(p.bounds[1, 2] for p in parts.values()) - bbox["height"]) < 0.001
    return origins


def footprint(segments):
    """Union of the deposited beads in one layer, including their width."""
    data = np.asarray(segments)
    return union_all(buffer(linestrings(data[:, :4].reshape(-1, 2, 2)), data[:, 4] / 2))


def check_axle_paths(segments, centers):
    """Check longitudinal walls, tip-only supports and the commanded feed volume."""
    for axis, h in ((12, -1), (13, 1)):
        cx, cy = centers[axis]
        stop = head.FACE + (head.SEAT if h < 0 else 0)
        prev = None
        continuous = set()
        support_ends = set()
        first = defaultdict(list)
        plastic = 0.0
        # An extrusion must reach the full hook radius on both sides of
        # the open slot at both ends, even on the shortest A fingers.
        hooks = defaultdict(set)
        probe = head.FIT.shoulder + head.FIT.hook_land / 2
        hook_radius = head.FIT.cap_hole / 2 + head.FIT.hook_overlap
        for z, role, width, speed, x, y, xx, yy, extrusion in segments:
            if abs((y + yy) / 2 - cy) > 4.4:
                continue
            lo, hi = sorted([x - cx, xx - cx])
            if z == 0.2:
                assert speed <= 15.01
                key = (
                    "Support"
                    if role.startswith("Support")
                    else "Brim"
                    if role == "Brim"
                    else "Shaft"
                )
                first[key].append((x - cx, y - cy, xx - cx, yy - cy, width))
            if role == "Brim":
                assert z == 0.2
                continue
            if role.startswith("Support"):
                assert speed <= (22.01 if role == "Support interface" else 32.01)
                # Include the bead width to catch any hidden support under a groove.
                assert (
                    lo >= stop + width / 2 - 0.01 or hi <= -stop - width / 2 + 0.01
                ), (axis, z, lo, hi)
                support_ends.add(lo > 0)
                continue
            assert role != "Sparse infill", axis
            sign = 1 if lo + hi > 0 else -1
            if lo <= sign * probe < hi:
                v = y - cy + (cx + sign * probe - x) * (yy - y) / (xx - x)
                # Include bead radius in both the relief and hook checks.
                assert abs(v) - width / 2 > head.FIT.split_width / 2 - 0.04, (
                    axis,
                    z,
                    v,
                )
                if abs(v) + width / 2 >= hook_radius - 0.08:
                    hooks[round(z, 3)].add((sign, v > 0))

            if role == "Outer wall":
                assert speed <= 28.01, (axis, z, speed)
            if role == "Inner wall":
                assert speed <= 42.01, (axis, z, speed)
            fraction = (
                float(abs(lo) <= stop)
                if lo == hi
                else max(0, min(hi, stop) - max(lo, -stop)) / (hi - lo)
            )
            plastic += extrusion * fraction
            if prev != (x, y, z) or role not in ("Outer wall", "Inner wall"):
                low, high = lo, hi
            else:
                low, high = min(low, lo), max(high, hi)
            prev = (xx, yy, z)
            if low <= -stop + 0.65 and high >= stop - 0.65:
                continuous.add(round(z, 3))
        assert support_ends == {True, False}, axis
        # Check six 0.5 mm brim lines on each side of the barrel. Use the
        # first-layer paths, as Studio ignores per-volume brim overrides.
        assert set(first) == {"Shaft", "Brim", "Support"}, axis
        brim = footprint(first["Brim"])
        shaft = footprint(first["Shaft"])
        for side in (-1, 1):
            pad = footprint([r for r in first["Support"] if r[0] * side > 0])
            assert pad.area > 42 and pad.intersects(brim), (axis, side, pad.area)
            crossings = [
                y
                for x, y, xx, yy, _ in first["Brim"]
                if min(x, xx) <= 15 < max(x, xx) and y * side > 0
            ]
            assert len(crossings) == 6, (axis, side, crossings)
        assert brim.intersection(shaft).area > 1.0, axis
        # A continuous extrusion crosses both grooves in every layer from
        # the build plate to 5.12 mm. Above that the groove crown splits it.
        required = {round(0.2 + i * 0.12, 3) for i in range(42)}
        assert required <= continuous, (axis, required - continuous)
        active_hooks = sum(len(sides) == 4 for sides in hooks.values())
        assert active_hooks >= 8, (axis, hooks)
        volume = plastic * math.pi * (1.75 / 2) ** 2
        print(
            f"Axle {axis}: {len(continuous)} continuous wall layers. Four hooks resolve on {active_hooks} layers. Tips only on support. Barrel feed {volume:.1f} mm³."
        )


def check_cap_paths(segments, centers):
    """Check the thin web, both retaining ledges and the local supports."""
    for number in (7, 11):
        cx, cy = centers[number]
        crossings = defaultdict(list)
        supports = set()
        for z, role, width, speed, x, y, xx, yy, _ in segments:
            if role == "Brim":
                continue
            u = (x + xx) / 2 - cx
            if (
                abs(u) > head.HALF + head.BOSS_RADIUS
                or abs((y + yy) / 2 - cy) > head.BOSS_RADIUS
            ):
                continue
            if role.startswith("Support"):
                # The central contact and both plugs clear from the outside.
                if role == "Support interface":
                    supports.add(round(u / head.HALF))
                continue
            assert role != "Sparse infill", (number, z)
            if role == "Outer wall":
                assert speed <= 35.01, (number, z, speed)
            if min(x, xx) <= cx < max(x, xx):
                v = y - cy + (cx - x) * (yy - y) / (xx - x)
                crossings[round(z, 3)].append(abs(v) + width / 2)
        assert supports == {-1, 0, 1}, (number, supports)
        # Only a short, solid connector lies between the round ends.
        bottom = (head.PLATE - head.WEB_THICKNESS) / 2
        top = bottom + head.WEB_THICKNESS
        assert bottom <= min(crossings) <= bottom + 0.12
        assert top - 0.12 <= max(crossings) <= top + 0.12
        for z in np.arange(min(crossings), max(crossings) + 0.01, 0.12):
            paths = crossings[round(z, 3)]
            assert len(paths) >= 8, (number, z, paths)
            if abs(z - head.PLATE / 2) < 0.5:
                assert abs(max(paths) * 2 - head.WEB_WIDTH) < 0.08, (number, z, paths)
        print(
            f"Cap {number:02}: {len(crossings)} solid web layers, waist {head.WEB_WIDTH:g} mm."
        )


def check_cover_paths(segments, origin):
    """The face is a solid disk. Above it each layer has four free fingers."""
    cx, cy = origin
    disk = defaultdict(list)
    fingers = defaultdict(dict)
    for z, role, width, speed, x, y, xx, yy, _ in segments:
        x, y, xx, yy = x - cx, y - cy, xx - cx, yy - cy
        if math.hypot(x, y) > cover.RIM + 0.1 or role == "Brim":
            continue
        assert not role.startswith("Support") and role != "Sparse infill"
        if z <= cover.FACE:
            disk[z].append((x, y, xx, yy, width))
        else:
            assert x * xx > 0 and y * yy > 0, (z, x, y, xx, yy)
            key = (x > 0, y > 0)
            fingers[z][key] = max(fingers[z].get(key, 0), math.hypot(x, y) + width / 2)
    for z in range(1, round(cover.FACE * 5) + 1):
        assert footprint(disk[z / 5]).area > 50
    for z in range(
        round(cover.FACE * 5) + 1, round((cover.FACE + cover.DEPTH) * 5) + 1
    ):
        tips = fingers[z / 5]
        assert len(tips) == 4 and min(tips.values()) > 3.4, (z, tips)
    for h in (0.2, 0.4):
        tips = fingers[round(cover.FACE + cover.LAND + h, 2)]
        assert min(tips.values()) > 3.79, tips
    print(
        f"Bridge cover: {len(disk)} solid face layers, {len(fingers)} split layers with four fingers."
    )


def check_bridge_paths(segments, origin):
    """Probe the narrow web on each side of the screw tunnel at the axle line."""
    cx, cy = origin
    webs = defaultdict(set)
    for z, role, width, speed, x, y, xx, yy, _ in segments:
        if (
            not 4.6 <= z <= 6.8
            or role != "Outer wall"
            or not min(y, yy) <= cy < max(y, yy)
        ):
            continue
        u = x + (cy - y) / (yy - y) * (xx - x) - cx
        if 3.8 < abs(u) < 4.1:
            assert width >= 0.42 and speed <= 45.01, (z, u, width, speed)
            webs[round(z, 2)].add(u > 0)
    for i in range(23, 35):
        assert webs[i / 5] == {True, False}, (i / 5, webs)
    print("Bridge: wall path on both sides of the tunnel in all 12 narrowest layers.")


def check_plate(cam, file, report, expected, kind):
    """Verify object order and assigned filament using actual extrusion moves."""
    assert not report["warning_message"], report["warning_message"]
    assert len(report["objects"]) == len(expected)
    cfg, order, tools, lifts = {}, [], [], []
    boxes = [[math.inf, math.inf, -math.inf, -math.inf] for _ in expected]
    heights = [0.0] * len(expected)
    colors = [set() for _ in expected]
    features = [set() for _ in expected]
    letters = defaultdict(set)
    wing_interfaces = set()
    walls = defaultdict(list)
    layer_height = 0.2
    x = y = z = feed = 0.0
    locations = local_origins(cam, report, expected, kind)
    hardware, bridge, cover_paths = [], [], []
    acceleration = None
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
        elif line.startswith("M204 S"):
            acceleration = float(line.split()[1][1:])
        elif not order and re.match(r"M620 S[012]A", line):
            slot = int(line[6]) + 1
        elif order and re.match(r"^T[012]\b", line):
            slot = int(line[1]) + 1
            tools.append(slot)
        elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            fields = {k: float(v) for k, v in FIELDS.findall(line.split(";")[0])}
            xx, yy = fields.get("X", x), fields.get("Y", y)
            z = fields.get("Z", z)
            feed = fields.get("F", feed)
            if order and fields.get("X") == 267:
                lifts.append(z - max(heights))
            if zone is not None and fields.get("E", 0) > 0 and (xx, yy) != (x, y):
                group = expected[zone]
                if 12 in group and z == 0.2:
                    assert acceleration is not None and acceleration <= 350, (
                        acceleration
                    )
                if 14 in group and z <= cover.FACE + cover.DEPTH:
                    cover_paths.append(
                        (z, role, width, feed / 60, x, y, xx, yy, fields["E"])
                    )
                if group in (WHITE, AXLES, CAPS_SPACERS):
                    hardware.append(
                        (z, role, width, feed / 60, x, y, xx, yy, fields["E"])
                    )
                if (
                    group in (BLACK, BRIDGE)
                    and role == "Outer wall"
                    and 4.6 <= z <= 6.8
                ):
                    bridge.append(
                        (z, role, width, feed / 60, x, y, xx, yy, fields["E"])
                    )
                colors[zone].add(slot)
                features[zone].add(role)
                heights[zone] = max(heights[zone], z)
                box = boxes[zone]
                for u, v in extrema(line[:2], x, y, xx, yy, fields):
                    if group == TRIGGER and role.startswith("Support"):
                        # Include the full bead and the extrema of each arc.
                        # The rail, wire flares and interior must stay clear.
                        dx = u - locations[3][0]
                        assert (x - locations[3][0]) * dx > 0
                        assert abs(dx) - width / 2 > 19.5 and z < 4.8, (dx, z)
                        if role == "Support interface":
                            wing_interfaces.add((dx > 0, abs(dx) > trigger.PAD_END))
                    box[0], box[1] = (
                        min(box[0], u - width / 2),
                        min(box[1], v - width / 2),
                    )
                    box[2], box[3] = (
                        max(box[2], u + width / 2),
                        max(box[3], v + width / 2),
                    )
                if (
                    group in (BLACK, STEM)
                    and role in ("Outer wall", "Overhang wall")
                    and 18 < z < 30
                ):
                    walls[z - layer_height / 2].append((x, y, xx, yy))
                if group == TRIGGER and slot == 2:
                    # Each 2.44 mm column should contain white toolpaths on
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
    palette = printing.palette(cam, kind)
    assert cfg["filament_colour"].split(";") == list(palette.values())
    assert cfg["filament_type"].split(";") == ["PETG"] * len(palette)
    assert cfg["use_relative_e_distances"] == "1"
    if 12 in locations:
        check_axle_paths(hardware, locations)
    if 7 in locations:
        check_cap_paths(hardware, locations)
    if 2 in locations:
        check_bridge_paths(bridge, locations[2])
    if 14 in locations:
        check_cover_paths(cover_paths, locations[14])
    assert cfg["print_sequence"] == "by object" and cfg["enable_prime_tower"] == "0"
    assert cfg["printable_area"] == "0x0,256x0,256x256,0x256"
    assert len(order) == len(expected)
    assert {f["id"] for f in report["filaments"]} == set.union(*colors)
    target = (
        [1, 2, 1, 2, 1]
        if kind == "single"
        else [2, 1, 2]
        if TRIGGER in expected
        else []
    )
    if TRIGGER in expected:
        assert letters == {h: set(range(-5, 6)) for h in (16.8, 17.0, 17.2)}, letters
        assert wing_interfaces == {(s, t) for s in (False, True) for t in (False, True)}
        print("Trigger: support under both pads and tips, clear of the wire saddles.")
    assert (
        tools == target and len(lifts) == len(tools) == report["filament_change_times"]
    )
    assert min(lifts, default=3) >= 2.999, lifts
    for i, (group, obj) in enumerate(zip(expected, report["objects"], strict=True)):
        if group in (BLACK, STEM):
            check_paint_paths(cam, walls, obj["bbox"], report["id"])
        assert colors[i] == {s for _, s in materials(group)}, colors
        assert abs(obj["bbox"]["height"] - heights[i]) <= 0.101, (group, heights[i])
        assert min(boxes[i][:2]) >= 0 and max(boxes[i][2:]) <= 256, boxes[i]
        assert ("Brim" in features[i]) == (
            group in (TRIGGER, BLACK, BRIDGE, STEM, COVER, AXLES, WHITE)
        )
        supported = any(r.startswith("Support") for r in features[i])
        assert supported == (
            group in (TRIGGER, WHITE, AXLES, CAPS_SPACERS, BLACK, BRIDGE, STEM)
        ), (group, features[i])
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
    kind, plan = read_job(folder)
    if project is None:
        paths = {**printing.projects(cam, folder), **printing.common_projects(folder)}
        project = paths[kind]
    check_project(cam, project, kind, plan)
    for n, (plate, groups) in enumerate(zip(plates, plan, strict=True), 1):
        assert plate["id"] == n
        check_plate(cam, folder / f"plate_{n}.gcode", plate, groups, kind)
