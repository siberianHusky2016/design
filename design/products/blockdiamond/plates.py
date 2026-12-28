"""One B4 head and body, using the orientations and quantities from parts.json.

Run python -m design.products.blockdiamond.plates from the design checkout.
For an offline trial add --slice-env /path/to/bambu-env.sh (must export BS).
The separate spring project supplies the single helical sleeve.
"""

import argparse
import hashlib
import itertools
import json
import math
import os
import re
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh
import trimesh
from shapely.affinity import translate

from design.components.hardware import screw, wire
from design.components.printing import bambu
from design.components.printing.profiles import a1_petg

from . import model as b4
from .model import COLORS

DEFAULT = Path(__file__).resolve().parents[3] / "build" / "blockdiamond"


@dataclass(frozen=True)
class Plate:
    name: str
    color: str
    rows: tuple[tuple[int, ...], ...]
    layer: float = 0.20
    brim: float = 0
    support: bool = False
    slow: bool = False


# Rows run from the front edge of the bed to the back. Repeat a number
# only for a required assembly copy. Keep the tall pusher on its own bed.
PLATES = (
    Plate("01-frame", "white", ((1,),), brim=6, slow=True),
    Plate("02-grip", "black", ((2, 5),), brim=4, support=True),
    Plate("03-collar", "blue", ((3,),), brim=3, slow=True),
    Plate("04-lobes", "blue", ((6, 6), (7, 7))),
    Plate(
        "05-bushings",
        "white",
        ((4,), (8,) * 4, (9,) * 4, (10,) * 4),
        layer=0.10,
        brim=3,
        slow=True,
    ),
    Plate("06-caps", "black", ((11, 12),), layer=0.10),
)


def settings(plate):
    """Keep exactly one active PETG slot. Narrow parts use the slow axle setup."""
    cfg = a1_petg()
    for key, val in cfg.items():
        if (
            isinstance(val, list)
            and len(val) == 2
            and not key.startswith("machine_")
            and key != "start_end_points"
        ):
            val.pop()
    for key in ("inherits_group", "different_settings_to_system"):
        cfg[key].pop(-2)
    color = COLORS[plate.color]
    changes = {
        "layer_height": f"{plate.layer:g}",
        "initial_layer_print_height": "0.2",
        "print_sequence": "by layer",
        "enable_arc_fitting": "0",
        "precise_z_height": "1",
        "brim_type": "outer_only" if plate.brim else "no_brim",
        "brim_width": str(plate.brim),
        "brim_object_gap": "0" if plate.slow else "0.15",
        "elefant_foot_compensation": "0.05" if plate.slow else "0.1",
        "enable_prime_tower": "0",
        "enable_support": str(int(plate.support)),
        "support_type": "tree(auto)",
        "support_threshold_angle": "30",
        "support_on_build_plate_only": "1",
        "support_top_z_distance": "0.25",
        "support_object_xy_distance": "0.45",
        "support_interface_spacing": "0.18",
        "support_base_pattern_spacing": "1.8",
        "tree_support_branch_diameter": "2.5",
        "wall_generator": "arachne",
        "wall_loops": "5" if plate.slow else "4",
        "sparse_infill_density": "15%",
        "sparse_infill_pattern": "gyroid",
        "bridge_speed": ["22"],
        "initial_layer_speed": ["20"],
        "initial_layer_infill_speed": ["28"],
        "outer_wall_speed": ["55"],
        "inner_wall_speed": ["85"],
        "seam_position": "back",
    }
    if plate.slow:
        changes.update(
            initial_layer_speed=["15"],
            initial_layer_infill_speed=["20"],
            initial_layer_acceleration=["350"],
            initial_layer_travel_acceleration=["1000"],
            outer_wall_speed=["28"],
            inner_wall_speed=["42"],
            default_acceleration=["1200"],
            outer_wall_acceleration=["600"],
            inner_wall_acceleration=["1000"],
            travel_speed=["180"],
            travel_acceleration=["1800"],
        )
    cfg.update(
        changes,
        curr_bed_type="Textured PEI Plate",
        filament_colour=[color],
        default_filament_colour=[color],
        extruder_colour=[color],
        flush_volumes_matrix=["0"],
        wipe_tower_x=["24"],
        wipe_tower_y=["181"],
    )
    edits = cfg["different_settings_to_system"]
    edits[0] = ";".join(sorted(set(edits[0].split(";")).union(changes)))
    return cfg


def inventory(root):
    source = json.loads((root / "parts.json").read_text())
    parts = {}
    for filename, info in source.items():
        n, qty = re.fullmatch(r"(\d+)_\w+_x(\d+)\.stl", filename).groups()
        assert int(n) not in parts and int(qty) == info["qty"]
        path = root / "stl" / filename
        m = trimesh.load_mesh(path)
        assert (
            m.is_volume
            and m.is_watertight
            and m.body_count == 1
            and m.is_winding_consistent
        ), filename
        assert info["faces"] == len(m.faces) and np.allclose(
            m.extents, info["size_mm"], atol=0.001
        )
        assert abs(info["solid_mm3"] - m.volume) < 0.003
        parts[int(n)] = (path, info, m)
    counts = Counter(n for p in PLATES for row in p.rows for n in row)
    assert counts == Counter({n: info["qty"] for n, (_, info, _) in parts.items()}), (
        counts,
        source,
    )
    return parts


def positions(plate, parts):
    gap = 24 if plate.support else 2 * plate.brim + 9
    heights = [max(parts[n][2].extents[1] for n in row) for row in plate.rows]
    y = 128 - (sum(heights) + gap * (len(heights) - 1)) / 2
    for row, height in zip(plate.rows, heights, strict=True):
        widths = [parts[n][2].extents[0] for n in row]
        x = 128 - (sum(widths) + gap * (len(widths) - 1)) / 2
        for number, width in zip(row, widths, strict=True):
            yield number, x + width / 2, y + height / 2
            x += width + gap
        y += height + gap


def validate_archive(project, bodies):
    """Check every reloaded triangle and bed-space vertex against its input."""
    with ZipFile(project) as archive:
        assert archive.testzip() is None and not any(
            "gcode" in n.lower() for n in archive.namelist()
        )
        model = ET.fromstring(archive.read(bambu.MODEL))
        settings = ET.fromstring(archive.read(bambu.MODEL_SETTINGS))
        cfg = json.loads(archive.read(bambu.SETTINGS))
    assert (
        len(settings.findall("./plate/model_instance")) == len(bodies)
        and len(settings.findall("plate")) == 1
    )
    assert {
        el.get("value") for el in settings.findall(".//metadata[@key='extruder']")
    } == {"1"}
    assert (
        cfg["filament_type"] == ["PETG"]
        and cfg["printer_model"] == "Bambu Lab A1"
        and cfg["nozzle_diameter"] == ["0.4"]
    )
    c = bambu.CORE
    objects = {e.get("id"): e for e in model.findall(f"{c}resources/{c}object")}
    for (name, m), item in zip(bodies, model.find(c + "build"), strict=True):
        comp = objects[item.get("objectid")].find(f"{c}components/{c}component")
        obj = objects[comp.get("objectid")]
        assert obj.get("name") == name
        points = np.asarray(
            [[float(v.get(k)) for k in "xyz"] for v in obj.find(f"{c}mesh/{c}vertices")]
        )
        shift = np.fromstring(item.get("transform"), sep=" ")
        assert np.array_equal(shift[:9], np.eye(3).flatten()) and np.allclose(
            points + shift[9:], m.vertices, rtol=0, atol=2e-6
        )
        faces = np.asarray(
            [
                [int(f.get(k)) for k in ("v1", "v2", "v3")]
                for f in obj.find(f"{c}mesh/{c}triangles")
            ]
        )
        assert np.array_equal(faces, m.faces)


def generate(plate, parts, out):
    title = "B4-" + plate.name + "-" + plate.color
    placed = []
    boxes = []
    objects = []
    copies = Counter()
    for n, x, y in positions(plate, parts):
        src, info, m = parts[n]
        assert info["color"].lower() == plate.color, src.name
        copies[n] += 1
        name = f"{src.stem.rsplit('_x', 1)[0]}-{copies[n]}"
        placed_part = m.copy().apply_translation(
            np.array([x, y, 0]) - np.r_[m.bounds.mean(axis=0)[:2], m.bounds[0, 2]]
        )
        bb = placed_part.bounds[:, :2]
        assert bb.min() > 16 and bb.max() < 240, name
        boxes.append(bb)
        placed.append((name, placed_part))
        objects.append(
            {
                "stl": src.name,
                "object": name,
                "center": [round(x, 5), round(y, 5)],
                "height_mm": round(m.extents[2], 4),
                "faces": len(m.faces),
                "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
            }
        )
    gap = min(
        (
            max((a[0] - b[1]).max(), (b[0] - a[1]).max())
            for a, b in itertools.combinations(boxes, 2)
        ),
        default=None,
    )
    assert gap is None or gap > 2 * plate.brim + 4
    dest = out / (title + ".3mf")
    files = bambu.project_files(
        [(title, COLORS[plate.color], placed)], title, profile=settings(plate)
    )
    if 2 in copies:
        # Auto trees inside the nut slot and pilot leave scars. Limit support
        # to the trigger wings on this shared black plate.
        cfg = ET.fromstring(files[bambu.MODEL_SETTINGS])
        [thumb] = [
            o
            for o in cfg.findall("object")
            if bambu.values(o)["name"].startswith("02_")
        ]
        bambu.set_value(thumb, "enable_support", "0")
        files[bambu.MODEL_SETTINGS] = ET.tostring(
            cfg, encoding="utf-8", xml_declaration=True
        )
    bambu.archive(dest, files)
    validate_archive(dest, placed)
    return {
        "file": dest.name,
        "color": plate.color,
        "objects": objects,
        "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        "minimum_box_gap_mm": round(gap, 3) if gap is not None else None,
        "layer_mm": plate.layer,
        "brim_mm": plate.brim,
        "supports": plate.support,
    }


def invoke(project, d, envfile):
    """Use a disposable Studio home. Only the unsliced project leaves this process."""
    env = os.environ.copy()
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "TMPDIR"):
        where = d / key
        where.mkdir()
        env[key] = str(where)
    cmd = 'source "$1" && exec "$BS" --orient 0 --arrange 0 --debug 2 --slice 0 --outputdir "$PWD" --export-settings "$PWD/effective.json" "$2"'
    result = subprocess.run(
        ["bash", "-c", cmd, "offline-slice", str(envfile), str(project)],
        env=env,
        cwd=d,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        timeout=180,
    )
    if result.returncode or not (d / "result.json").exists():
        raise RuntimeError(
            f"Studio failed for {project.name}: {result.stdout.decode(errors='replace')[-1000:]}"
        )
    report = json.loads((d / "result.json").read_text())
    assert report["return_code"] == 0 and report["error_string"] == "Success."
    [plate] = report["sliced_plates"]
    return plate


MOVE = re.compile(r"([XYEIJ])([-+.\d]+)")


def paths(path):
    """Absolute XY and relative E. Ignore startup, travel and retractions."""
    x = y = z = 0.0
    width = 0.42
    feature = None
    with path.open() as lines:
        for line in lines:
            if line.startswith("; Z_HEIGHT: "):
                z = float(line.split()[-1])
            if z <= 0:
                continue
            if line.startswith("; FEATURE: "):
                feature = line[11:].strip()
            if line.startswith("; LINE_WIDTH: "):
                width = float(line.split()[-1])
            if not line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                continue
            data = {k: float(v) for k, v in MOVE.findall(line.split(";")[0])}
            xx, yy = data.get("X", x), data.get("Y", y)
            e = data.get("E", 0.0)
            if e > 0 and feature and feature != "Custom" and (x, y) != (xx, yy):
                # Studio still emits circular tree-support paths with model arc
                # fitting off. Bound the chord error to 0.006 mm for probes.
                if line.startswith(("G2 ", "G3 ")):
                    cx, cy = x + data.get("I", 0), y + data.get("J", 0)
                    theta = math.atan2(y - cy, x - cx)
                    end = math.atan2(yy - cy, xx - cx)
                    radius = math.hypot(x - cx, y - cy)
                    turn = 1 if line.startswith("G3 ") else -1
                    sweep = turn * ((turn * (end - theta)) % (2 * math.pi))
                    count = max(
                        1, math.ceil(abs(sweep) * math.sqrt(radius / (8 * 0.006)))
                    )
                    for k in range(1, count + 1):
                        angle = theta + sweep * k / count
                        u, v = (
                            (
                                cx + radius * math.cos(angle),
                                cy + radius * math.sin(angle),
                            )
                            if k < count
                            else (xx, yy)
                        )
                        yield z, feature, width, (x, y), (u, v), e / count
                        x, y = u, v
                else:
                    yield z, feature, width, (x, y), (xx, yy), e
            x, y = xx, yy


def check_paths(job, rows):
    """Use the complete deposited bead width. Bed XY checks exclude sag and slop."""
    q = np.array([(*a, *b, w, z) for z, _, w, a, b, _ in rows])
    material = np.array(
        [not k.startswith("Support") and k != "Brim" for _, k, *_ in rows]
    )
    z = q[:, 5]
    lines = sh.linestrings(q[:, :4].reshape(-1, 2, 2))

    def clearance(gauge, where=material):
        return float(np.min(sh.distance(lines[where], gauge) - q[where, 4] / 2))

    def radius(x, y, where=material):
        return clearance(sh.Point(x, y), where)

    def layer(h):
        return material & np.isclose(z, h)

    by_num = {int(it["stl"][:2]): it["center"] for it in job["objects"]}
    checks = {}
    if 1 in by_num:
        x, y = by_num[1]
        roof = 4.8 + b4.TOP
        checks["head_access_diameter_mm"] = 2 * radius(
            x, y, material & (z < roof - 0.01)
        )
        checks["screw_passage_diameter_mm"] = 2 * radius(
            x, y, material & (z > roof + 0.01)
        )
        assert checks["head_access_diameter_mm"] > screw.HEAD_DIAMETER
        assert checks["screw_passage_diameter_mm"] > screw.THREAD
        for i, axis in enumerate("xy"):
            # Two perpendicular ledges span the access tunnel before the shaft bore.
            a = q[layer(roof + 0.2 * (i + 1))]
            span = np.abs(a[:, i] - a[:, i + 2])
            across = np.abs(a[:, 1 - i] - [x, y][1 - i])
            long = (span > 3) & (across >= 2.05) & (across < 3.5)
            assert np.any(long & (a[:, 1 - i] < [x, y][1 - i])) and np.any(
                long & (a[:, 1 - i] > [x, y][1 - i])
            )
            checks[f"seat_{axis}_strands"] = int(sum(long))
        clear = []
        for side in b4.SIDES:
            u = x + side * b4.HALF
            dx = np.maximum(
                np.maximum(
                    np.minimum(q[:, 0], q[:, 2]) - u, u - np.maximum(q[:, 0], q[:, 2])
                )
                - q[:, 4] / 2,
                0,
            )
            dz = np.maximum(np.maximum(4.8 - z, z - job["layer_mm"] - 4.8), 0)
            clear.append(float(2 * np.hypot(dx, dz).min()))
        checks["axle_clear_diameter_mm"] = min(clear)
        assert min(clear) > screw.THREAD
    for n, guide in ((3, b4.core()), (4, b4.core()), (5, b4.handle())):
        if n not in by_num:
            continue
        x, y = by_num[n]
        shape = translate(guide, xoff=x, yoff=y)
        margin = clearance(shape)
        clean = clearance(shape, ~material)
        assert margin > 0.1 and clean > 0
        checks.update(guide_radial_margin_mm=margin, guide_to_support_or_brim_mm=clean)
    if 3 in by_num:
        # All layers above the common collar must retain four independent fingers.
        x, y = by_num[3]
        finger = material & (z > 5.401)
        levels = np.unique(z[finger])
        for side in b4.SIDES:
            for start, _ in b4.LAYERS.values():
                station = y + side * (start + b4.THICK + 1.85)
                near = finger & (np.abs(q[:, 1] - station) < 1.5)
                assert np.array_equal(np.unique(z[near]), levels)
        assert len(levels) > 100
        checks.update(
            finger_columns=4, finger_layers=len(levels), top_z_mm=float(levels[-1])
        )
    if 5 in by_num:
        x, y = by_num[5]
        # Three letter strokes and an uncut patch on the outward vertical face.
        depths = [
            radius(x + 7.75, y + u, material & (abs(z - h) < 0.19))
            for u, h in ((-3.47, 7.3), (-1.1, 8.3), (3.42, 7.3))
        ]
        assert (
            min(depths) > 0.3
            and radius(x + 7.75, y, material & (abs(z - 8.3) < 0.19)) < 0.1
        )
        checks["toy_minimum_stroke_clearance_mm"] = min(depths)
        # The through-port region starts above the rounded turn.
        exit_layer = material & (z > 9.0)
        checks["trigger_port_diameter_mm"] = min(
            2
            * radius(
                x + sx * b4.PORT_X, y + sy * (b4.LEVEL + e * wire.PAIR), exit_layer
            )
            for sx, sy, e in itertools.product(b4.SIDES, repeat=3)
        )
        assert checks["trigger_port_diameter_mm"] > wire.WIRE
        x, y = by_num[2]
        supports = np.array([k.startswith("Support") for _, k, *_ in rows])
        checks["thumb_support_segments"] = int(sum(supports & (q[:, 0] < x + 24)))
        assert checks["thumb_support_segments"] == 0
        mark = y - b4.grip_limit() - 19 - np.mean(b4.thumb().bounding_box()[1::3])
        for u, v in ((-2.18, -1.7), (0.55, 2.25), (1.68, 1), (0.75, 0), (0.55, -2.25)):
            assert radius(x + u, mark + v, layer(11)) < 0.1
            assert radius(x + u, mark + v, material & (z > 11.01)) > 0.30
        checks["size_mark_recess_mm"] = 0.6
    if 6 in by_num:
        center = np.asarray(b4.lobe().bounding_box()).reshape(2, 3).mean(axis=0)[:2]
        clear = []
        for obj in job["objects"]:
            sign = 1 if obj["stl"].startswith("06") else -1
            for direction in b4.SIDES:
                u, v = (
                    b4.cable_eye(0) + b4.polar(direction * wire.PAIR, b4.START) - center
                )
                x, y = obj["center"]
                clear.append(
                    2
                    * radius(
                        x + sign * u,
                        y + v,
                        material & (z > b4.THICK - b4.CROWN_DEPTH) & (z <= b4.THICK),
                    )
                )
        assert len(clear) == 8 and min(clear) > wire.WIRE
        checks["lobe_port_diameter_mm"] = min(clear)
    if 8 in by_num:
        clear = [
            2 * radius(*obj["center"])
            for obj in job["objects"]
            if int(obj["stl"][:2]) in (8, 9, 10)
        ]
        assert len(clear) == 12 and min(clear) > screw.THREAD
        checks["bushing_bore_mm"] = min(clear)
        x, y = by_num[4]
        pilot = material & (z > 2.61) & (np.abs(q[:, 1] - y) < 6)
        assert len(np.unique(z[pilot])) == 8
        checks["saddle_pilot_layers"] = 8
    if 11 in by_num:
        clear = [
            2 * radius(x + s * b4.HALF, y) for x, y in by_num.values() for s in b4.SIDES
        ]
        assert min(clear) > screw.THREAD
        checks["cap_bore_mm"] = min(clear)
    job["checks"] = {k: round(v, 4) for k, v in checks.items()}


def inspect(path, job):
    """Keep estimates and a first-layer plot. Discard the raw G-code."""
    rows = list(paths(path))
    check_paths(job, rows)
    first = []
    mass = Counter()
    for z, k, w, a, b, e in rows:
        mass[k] += e * math.pi * (1.75 / 2) ** 2 * 1.25 / 1000
        if z <= 0.201:
            first.append((k, w, a, b))
    assert first and mass["Outer wall"] > 0
    brim = mass["Brim"]
    supports = sum(m for k, m in mass.items() if k.startswith("Support"))
    assert (job["brim_mm"] > 0) == (brim > 0)
    assert job["supports"] == (supports > 0)
    with path.open() as stream:
        header = "".join(itertools.islice(stream, 15))
    mat = re.search(r"; (?:object max height|max_z_height): ([0-9.,]+)", header)
    heights = map(float, mat[1].split(","))
    for desc, h in zip(job["objects"], heights, strict=True):
        assert abs(desc["height_mm"] - h) <= 0.01
        desc["toolpath_height_mm"] = h
    job.update(
        brim_g=round(brim, 4),
        support_g=round(supports, 4),
        model_g=round(sum(mass.values()) - supports - brim, 4),
    )
    return first


def trial(out, job, envfile):
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        d = Path(scratch)
        result = invoke(out / job["file"], d, envfile)
        cfg = json.loads((d / "effective.json").read_text())
        assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == [
            "0.4"
        ]
        assert (
            cfg["filament_type"][0] == "PETG"
            and cfg["filament_colour"][0] == COLORS[job["color"]]
        )
        assert (
            cfg["curr_bed_type"] == "Textured PEI Plate"
            and cfg["print_sequence"] == "by layer"
        )
        assert (
            float(cfg["layer_height"]) == job["layer_mm"]
            and (cfg["enable_support"] == "1") == job["supports"]
        )
        assert float(cfg["brim_width"]) == job["brim_mm"]
        [filament] = result["filaments"]
        assert filament["id"] == 1 and result["filament_change_times"] == 0
        assert not result["warning_message"], (job["file"], result["warning_message"])
        for source, printed in zip(job["objects"], result["objects"], strict=True):
            assert (
                source["object"] == printed["name"]
                and source["faces"] == printed["triangle_count"]
            )
        job.update(
            seconds=round(result["total_predication"], 3),
            grams=round(filament["total_used_g"], 4),
            warnings=result["warning_message"],
        )
        first = inspect(d / "plate_1.gcode", job)
        print(job["file"], job["seconds"], job["grams"], flush=True)
        return first


def preview(out, jobs, paths_per_job):
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure

    cols = 3
    rows = math.ceil(len(jobs) / cols)
    fig = Figure(figsize=(14, rows * 3.65 + 1.4), facecolor="#F6F7F4")
    fig.text(
        0.03,
        0.935,
        "BlockDiamond   /   First-layer paths",
        size=21,
        weight="bold",
        color="#19352A",
    )
    fig.text(
        0.03,
        0.89,
        "A1   ·   0.4 mm nozzle   ·   PETG   /   Orange supports, tan brim   /   Each view fits its own plate area.",
        size=11,
        color="#3B574A",
    )
    for i, (job, first) in enumerate(zip(jobs, paths_per_job, strict=True)):
        left = 0.03 + i % cols * 0.322
        top = 0.835 - i // cols * (0.78 / rows)
        title = Path(job["file"]).stem[3:].replace("-", " ").title()
        fig.text(left, top, title, size=13, weight="bold", color="#19352A")
        fig.text(
            left,
            top - 0.032,
            f"{len(job['objects'])} pc   ·   {round(job['seconds'] / 60)} min   ·   {job['grams']:.2f} g",
            size=10,
            color="#3B574A",
        )
        ax = fig.add_axes([left, top - 0.78 / rows + 0.043, 0.295, 0.78 / rows - 0.10])
        ax.set_aspect("equal")
        ax.axis("off")
        segments = np.array([[a, b] for _, _, a, b in first])
        lo = segments.min(axis=(0, 1)) - 2
        hi = segments.max(axis=(0, 1)) + 2
        ax.set_xlim(lo[0], hi[0])
        ax.set_ylim(lo[1], hi[1])
        pts = (
            min(
                ax.get_position().width * fig.get_figwidth() / (hi[0] - lo[0]),
                ax.get_position().height * fig.get_figheight() / (hi[1] - lo[1]),
            )
            * 72
        )
        ink = {"white": "#486277", "blue": "#2464BF", "black": "#292D35"}[job["color"]]
        colors = [
            "#DD6929" if k.startswith("Support") else "#C79F55" if k == "Brim" else ink
            for k, *_ in first
        ]
        ax.add_collection(
            LineCollection(
                segments,
                colors=colors,
                linewidths=[w * pts for _, w, *_ in first],
                capstyle="round",
            )
        )
    fig.text(
        0.03,
        0.023,
        "Assembly only. Use the separate spring project once. No physical print. Never for climbing or load support.",
        size=10,
        color="#3B574A",
    )
    fig.savefig(out / "first-layers.png", dpi=135)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--root",
        type=Path,
        default=DEFAULT,
        help="Folder containing parts.json and stl/.",
    )
    ap.add_argument(
        "--slice-env", type=Path, help="Bash setup exporting BS and its local runtime."
    )
    ap.add_argument(
        "--slice",
        action="store_true",
        help="Use setup from BAMBU_ENV or ~/bambu-env.sh.",
    )
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = inventory(root)
    jobs = [generate(plate, parts, out) for plate in PLATES]
    total = {"objects": sum(len(j["objects"]) for j in jobs), "projects": len(jobs)}
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": jobs,
        "total": total,
    }
    if args.slice or args.slice_env:
        envfile = (
            (
                args.slice_env
                or Path(os.environ.get("BAMBU_ENV", Path.home() / "bambu-env.sh"))
            )
            .expanduser()
            .resolve(strict=True)
        )
        with ThreadPoolExecutor(max_workers=3) as workers:
            results = list(workers.map(lambda j: trial(out, j, envfile), jobs))
        preview(out, jobs, results)
        total.update(
            grams=round(sum(j["grams"] for j in jobs), 2),
            seconds=round(sum(j["seconds"] for j in jobs)),
        )
        report["mode"] = "Offline trial slices"
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(total)


if __name__ == "__main__":
    main()
