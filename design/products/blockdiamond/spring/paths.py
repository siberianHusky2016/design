"""Inspect actual horizontal B4 paths. No printer or network access."""

import json
import re
from collections import Counter

import numpy as np

from . import BAND, BED_FLAT, FREE, GAP_FREE, RIM, ROOF, SECTION_COUNT, TURNS

_TOKEN = re.compile(r"([XYE])(-?[0-9.]+)")


def paths(folder):
    """Extract relative-E extrusion moves from this project's non-arc G-code."""
    records = []
    x = y = z = None
    h = 0.2
    w = 0.42
    mode = ""
    with (folder / "plate_1.gcode").open() as fp:
        for ln in fp:
            if ln.startswith("; Z_HEIGHT: "):
                z = float(ln.split(":")[1])
                continue
            if z is None:
                continue
            if ln.startswith("; LAYER_HEIGHT: "):
                h = float(ln.split(":")[1])
                continue
            if ln.startswith("; LINE_WIDTH: "):
                w = float(ln.split(":")[1])
                continue
            if ln.startswith("; FEATURE: "):
                mode = ln.split(":")[1].strip()
                if mode == "Custom":
                    break
                continue
            if not ln.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                continue
            data = {a: float(b) for a, b in _TOKEN.findall(ln.split(";")[0])}
            ox, oy = x, y
            x = data.get("X", x)
            y = data.get("Y", y)
            if (
                not mode
                or ox is None
                or oy is None
                or data.get("E", 0) <= 0
                or (ox == x and oy == y)
            ):
                continue
            if not ln.startswith("G1 "):
                raise ValueError("Disable arc fitting before path inspection")
            records.append(
                (ox - 128.0, oy - 128.0, x - 128.0, y - 128.0, z, h, w, data["E"], mode)
            )
    return records


def bands(track, z):
    """Approximate axial bands crossed by the Y=0 line on the plate."""
    select = track[(np.abs(track[:, 1]) < 0.05) & (np.abs(track[:, 2] - z) < 0.001)]
    low = select[:, 0] - select[:, 4] / 2
    high = select[:, 0] + select[:, 4] / 2
    runs = []
    for i in low.argsort():
        if runs and low[i] - runs[-1][1] < 0.18:
            runs[-1][1] = max(runs[-1][1], float(high[i]))
        else:
            runs.append([float(low[i]), float(high[i])])
    return [[round(v, 3) for v in pair] for pair in runs]


def inspect(folder):
    result = json.loads((folder / "result.json").read_text())
    settings = json.loads((folder / "effective.json").read_text())
    expected = {
        "printer_settings_id": "Bambu Lab A1 0.4 nozzle",
        "nozzle_diameter": ["0.4"],
        "extruder_colour": ["#272D35"],
        "curr_bed_type": "Textured PEI Plate",
        "layer_height": "0.2",
        "brim_type": "no_brim",
        "enable_support": "0",
        "enable_arc_fitting": "0",
        "wall_loops": "5",
        "bridge_speed": ["20"],
        "wall_generator": "arachne",
    }
    for k, v in expected.items():
        assert settings[k] == v, (k, settings[k], v)
    assert settings["filament_settings_id"][0] == "Bambu PETG Basic @BBL A1"
    assert result["return_code"] == 0 and len(result["sliced_plates"]) == 1
    plate = result["sliced_plates"][0]
    assert len(plate["objects"]) == 1 and not plate["warning_message"]
    seg = paths(folder)
    pts = []
    modes = Counter()
    for x0, y0, x1, y1, z, h, w, e, m in seg:
        count = max(1, int(np.ceil(np.hypot(x1 - x0, y1 - y0) / 0.08)))
        pts.extend(
            (x0 + (x1 - x0) * j / count, y0 + (y1 - y0) * j / count, z, h, w)
            for j in range(count + 1)
        )
        modes[m] += e
    assert not set(modes) & {
        "Sparse infill",
        "Support",
        "Support interface",
        "Brim",
        "Skirt",
    }
    track = np.array(pts)
    x, y, z, h, w = track.T
    radial = np.hypot(
        np.maximum(0, np.abs(y) - w / 2),
        np.maximum(0, np.abs(z - h / 2 - BED_FLAT) - h / 2),
    )
    # The center surface of the slit is midway between two turns. Screen
    # over the developed cylinder, allowing additional width for angular error.
    a = (np.arctan2(z - h / 2 - BED_FLAT, y) - np.pi / SECTION_COUNT) % (2 * np.pi)
    pitch = BAND + GAP_FREE
    s0 = RIM + GAP_FREE / 2 + a * pitch / (2 * np.pi)
    turn = np.clip(np.rint((x + FREE / 2 - s0) / pitch), 0, TURNS - 1)
    d = np.abs(x + FREE / 2 - s0 - turn * pitch)
    slit_margin = (
        d - w / 2 - (pitch / (2 * np.pi)) * np.arcsin(np.hypot(w / 2, h / 2) / radial)
    )
    first = bands(track, 0.2)
    bridge = bands(track, BED_FLAT + ROOF + 0.2)
    version = re.search(
        r"Current BambuStudio Version ([0-9.]+)", (folder / "studio.log").read_text()
    )
    assert len(first) == len(bridge) == TURNS + 1
    assert len(set(z)) == 81 and radial.min() > 4.0 and slit_margin.min() > 0.0
    return {
        "studio_version": version[1] if version else "unknown",
        "one_part": plate["objects"][0]["name"],
        "estimate_seconds": round(plate["total_predication"], 2),
        "estimate_g": round(plate["filaments"][0]["total_used_g"], 3),
        "layers": len(set(z)),
        "plate_warning": plate["warning_message"],
        "extrusion_features": sorted(modes),
        "first_layer_runs_at_center_mm": first,
        "roof_layer_runs_at_center_mm": bridge,
        "sampled_bore_clear_diameter_mm": round(2 * float(radial.min()), 3),
        "sampled_half_gap_to_slot_center_mm": round(float(slit_margin.min()), 3),
    }
