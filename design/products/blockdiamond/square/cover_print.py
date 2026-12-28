"""Build the I07 horizontal PETG protector and inspect one offline A1 slice."""

import argparse
import itertools
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import shapely as sh
import trimesh

from design.components.printing import bambu

from .. import plates
from ..model import BLACK
from ..sculpt import cover as original
from ..spring.paths import bands, paths
from . import cover as c

OUT = plates.DEFAULT / "square" / "cover"
TITLE = "B4-I07-protector-black"
OBJECT = "13_protector-1"
STL = "13_protector_x1.stl"
PROJECT = TITLE + ".3mf"
SEAT_DEPTH = 1.35
SEAT_FILE = plates.DEFAULT / "bars/kit.json"
LAND = np.linspace(6.75, original.BED_FLAT - 0.20, 3)
ANGLE = np.radians(np.arange(0, 360, 5))


def seat_fit(segments):
    """Clip centerlines against the 1.35 mm seats, expanded by each bead radius.

    Use the full extrusion width and layer height even at the clip boundary.
    This bounds the two cups individually without constraining the free ribs.
    """
    kit = json.loads(SEAT_FILE.read_text())
    diam = [
        j["checks"]["sleeve_seat_bore_mm"]
        for j in kit["body_jobs"]
        if "sleeve_seat_bore_mm" in j["checks"]
    ]
    assert len(diam) == 2
    limit = min(diam) / 2
    data = np.array([s[:7] for s in segments])
    zones = {}
    for side, name in [(-1, "trigger"), (1, "guide")]:
        x0, y0, x1, y1, z, h, w = data.T
        start = c.FREE / 2 - side * x0
        end = c.FREE / 2 - side * x1
        mask = np.minimum(start, end) <= SEAT_DEPTH + w / 2
        start, end = start[mask], end[mask]
        _, y0, _, y1, z, h, w = data[mask].T
        dz = np.maximum(np.abs(z - c.BED_FLAT), np.abs(z - h - c.BED_FLAT))
        edge = SEAT_DEPTH + w / 2
        u = np.divide(
            edge - start, end - start, out=np.zeros_like(edge), where=end != start
        )
        yedge = y0 + np.clip(u, 0.0, 1.0) * (y1 - y0)
        y0 = np.where(start > edge, yedge, y0)
        y1 = np.where(end > edge, yedge, y1)
        reach = np.hypot(np.maximum(np.abs(y0), np.abs(y1)) + w / 2, dz)
        max_r = reach.max()
        assert max_r < limit, (name, max_r, limit)
        # Probe the common band inside the previously checked guide and grip.
        # The 45 degree shoulders around the roof reach r=6.49 locally.
        # A shallow inset on the first layer may arise from elephant foot compensation.
        tx, ty = (
            (LAND[:, None, None] * np.c_[np.cos(ANGLE), np.sin(ANGLE)]).reshape(-1, 2).T
        )
        coords = np.c_[np.full(len(tx), side * c.FREE / 2), tx]
        gaps = []
        for point, hy in zip(coords, ty + c.BED_FLAT, strict=True):
            subset = data[mask][(z - h - 1e-5 <= hy) & (z + 1e-5 >= hy)]
            line = sh.linestrings(subset[:, :4].reshape(-1, 2, 2))
            gaps.append(
                float((sh.distance(sh.Point(point), line) - subset[:, 6] / 2).min())
            )
        assert max(gaps) < 0.17, (name, max(gaps), np.argmax(gaps))
        zones[name] = {
            "max_bead_diameter_mm": round(2 * float(max_r), 4),
            "radial_fit_mm": round(float(limit - max_r), 4),
            "segments": int(mask.sum()),
            "bond_face_samples": len(gaps),
            "maximum_sampled_end_setback_mm": round(max(0, max(gaps)), 4),
        }
    return {
        "seat_diameters_mm": diam,
        "smaller_seat_diameter_mm": round(limit * 2, 4),
        "seat_depth_checked_mm": SEAT_DEPTH,
        "cuffs": zones,
        "minimum_seat_radial_gap_mm": min(v["radial_fit_mm"] for v in zones.values()),
        "enveloping_diameter_mm": max(
            v["max_bead_diameter_mm"] for v in zones.values()
        ),
    }


def second_layer(rows):
    """At the guide transition a short return can project beyond layer one.

    Check that the starts of those contour paths overlap the bed beads or
    adjacent walls that have already been deposited in layer two.
    """

    def fill(a):
        return sh.union_all(
            sh.buffer(sh.linestrings(a[:, :4].reshape(-1, 2, 2)), a[:, 6] / 2)
        )

    base = fill(rows[rows[:, 4] == 0.2])
    layer = rows[rows[:, 4] == 0.4]
    breaks = np.r_[
        0,
        np.where(np.linalg.norm(layer[1:, :2] - layer[:-1, 2:4], axis=1) > 0.02)[0] + 1,
        len(layer),
    ]
    spans = []
    for i, j in itertools.pairwise(breaks):
        course = layer[i:j]
        points = np.vstack([course[:, :2], course[-1, 2:4]])
        reach = sh.distance(sh.points(points), base)
        if max(reach) <= 0.65:
            continue
        support = base | fill(layer[:i])
        bead_radius = course[:, 6].min() / 2
        d = sh.distance(sh.points(points[[0, -1]]), support)
        air = sh.LineString(points) - support.buffer(bead_radius)
        longest = max([s.length for s in sh.get_parts(air)] + [0])
        assert d.max() < bead_radius and longest < 2.8, (d, bead_radius, longest)
        spans.append(
            {
                "max_unsupported_path_mm": round(longest, 3),
                "start_end_overlap_mm": np.round(bead_radius - d, 3).tolist(),
            }
        )
    return spans


def wall_checks(rows, track):
    """Sample each active winding at its axial midpoint, 72 rays per turn.

    Each layer occupies the complete Z slab of its deposited beads. Gap
    and overhang statistics describe paths, with no shrink or sag model.
    """
    center = (c.turns(ANGLE) % 1) + np.arange(c.ACTIVE)[:, None] + 0.5
    x = c.RIM + c.GAP_FREE / 2 + center * c.PITCH - c.FREE / 2
    radii = np.arange(5.0, 11.0, 0.04)
    a, b, z = np.broadcast_arrays(
        x[:, :, None],
        np.cos(ANGLE)[None, :, None] * radii,
        np.sin(ANGLE)[None, :, None] * radii + c.BED_FLAT,
    )
    # Batch by actual layer. Include the edges of each round-ended bead.
    occupied = np.zeros(a.shape, bool)
    levels = np.unique(rows[:, 4])
    first = []
    unsupported = []
    previous = None
    for top in levels:
        layer = rows[rows[:, 4] == top]
        h = layer[0, 5]
        region = sh.union_all(
            sh.buffer(sh.linestrings(layer[:, :4].reshape(-1, 2, 2)), layer[:, 6] / 2)
        )
        sh.prepare(region)
        if previous is None:
            first = [p.area for p in sh.get_parts(region) if p.area > 1.0]
        else:
            q = track[abs(track[:, 2] - top) < 1e-5]
            outside = ~sh.intersects_xy(previous, q[:, 0], q[:, 1])
            if outside.any():
                d = sh.distance(sh.points(q[outside, :2]), previous)
                unsupported.append([round(top, 2), round(float(max(d)), 3)])
        section = (z > top - h + 1.0e-6) & (z <= top + 1.0e-6)
        if section.any():
            occupied[section] = sh.intersects_xy(region, a[section], b[section])
        previous = region
    assert len(first) == c.TURNS + 1, first
    assert occupied.any(axis=2).all()
    # Conservative estimate between the first and last occupied sample
    # on each radial probe. This is an envelope, not a bond-strength claim.
    inner = radii[np.argmax(occupied, axis=2)]
    outer = radii[::-1][np.argmax(occupied[:, :, ::-1], axis=2)]
    thickness = outer - inner
    assert thickness.min() >= 0.99, (
        thickness.min(),
        np.unravel_index(thickness.argmin(), thickness.shape),
    )
    delta = float(radii[1] - radii[0])
    layer_bounds = np.array(unsupported)
    roof_height = c.BED_FLAT + c.ROOF + 0.2
    non_roof = layer_bounds[np.abs(layer_bounds[:, 0] - roof_height) > 0.01]
    return {
        "first_layer_area_per_band_mm2": np.round(first, 3).tolist(),
        "midband_radial_samples": int(thickness.size),
        "radial_probe_spacing_mm": round(delta, 3),
        "midband_bead_envelope_mm": np.round(
            [thickness.min(), thickness.max()], 3
        ).tolist(),
        "minimum_sampled_radial_fill_mm": round(
            float(occupied.sum(axis=2).min() * delta), 3
        ),
        "max_unsupported_center_offset_mm": float(layer_bounds[:, 1].max()),
        "largest_offset_layer_top_mm": float(
            layer_bounds[layer_bounds[:, 1].argmax(), 0]
        ),
        "max_nonroof_unsupported_center_offset_mm": float(non_roof[:, 1].max())
        if len(non_roof)
        else 0.0,
        "scope": "G-code bead envelopes and sampled centerlines. No sag, shrinkage, creep or bond model.",
    }


def project(out):
    """Use the same single-filament setup as the earlier round cover."""
    m = c.bed_mesh()
    m.apply_translation([0, 0, -m.bounds[0, 2]])
    # The rolled slot edges can coincide with other vertices after binary
    # STL float32 conversion. Drop only zero-area facets on that exact grid.
    clean = trimesh.load_mesh(BytesIO(m.export(file_type="stl")), file_type="stl")
    unique = (np.diff(np.sort(clean.faces, axis=1), axis=1) != 0).all(axis=1)
    clean.update_faces(unique)
    clean.remove_unreferenced_vertices()
    assert clean.is_volume and clean.euler_number == m.euler_number
    assert abs(clean.volume - m.volume) < 0.001
    clean.export(out / STL)
    check = trimesh.load_mesh(out / STL)
    assert check.is_volume and check.body_count == 1 and check.is_watertight
    assert np.allclose(check.extents, [c.FREE, c.OD, c.OD / 2 + c.BED_FLAT])
    assert abs(check.volume - m.volume) < 0.001
    placed = [(OBJECT, check.apply_translation([128, 128, 0]))]
    cfg = plates.settings(plates.Plate("I07-protector", "black", ((13,),)))
    changes = {
        "wall_loops": "4",
        "seam_position": "aligned",
        "bottom_shell_layers": "8",
        "top_shell_layers": "8",
        "sparse_infill_pattern": "rectilinear",
        "elefant_foot_compensation": "0.12",
        "outer_wall_speed": ["35"],
        "inner_wall_speed": ["45"],
        "bridge_speed": ["20"],
    }
    cfg.update(changes)
    edits = cfg["different_settings_to_system"]
    edits[0] = ";".join(sorted(set(edits[0].split(";")).union(changes)))
    project = out / PROJECT
    bambu.archive(
        project, bambu.project_files([(TITLE, BLACK, placed)], TITLE, profile=cfg)
    )
    plates.validate_archive(project, placed)
    return project


def inspect(d, plate):
    cfg = json.loads((d / "effective.json").read_text())
    expected = {
        "printer_settings_id": "Bambu Lab A1 0.4 nozzle",
        "nozzle_diameter": ["0.4"],
        "filament_type": ["PETG"],
        "extruder_colour": [BLACK],
        "curr_bed_type": "Textured PEI Plate",
        "layer_height": "0.2",
        "brim_type": "no_brim",
        "enable_support": "0",
        "enable_arc_fitting": "0",
        "wall_loops": "4",
        "seam_position": "aligned",
        "bridge_speed": ["20"],
        "wall_generator": "arachne",
    }
    for k, value in expected.items():
        assert cfg[k] == value, (k, cfg[k], value)
    [obj] = plate["objects"]
    [filament] = plate["filaments"]
    assert not plate["warning_message"] and obj["name"] == OBJECT
    assert not plate["filament_change_times"] and obj["triangle_count"] == len(
        c.bed_mesh().faces
    )
    seg = paths(d)
    modes = sorted({s[-1] for s in seg})
    assert not set(modes) & {
        "Sparse infill",
        "Support",
        "Support interface",
        "Brim",
        "Skirt",
    }
    # Project every full-width extrusion segment onto a plane normal to the bore.
    # The closest corner of each rectangle bounds its clearance to the central cable envelope.
    _, y0, _, y1, top, height, width = np.array([s[:7] for s in seg]).T
    lateral = np.maximum(
        0, np.maximum(np.minimum(y0, y1), -np.maximum(y0, y1)) - width / 2
    )
    vertical = np.maximum(0, np.abs(top - height / 2 - c.BED_FLAT) - height / 2)
    clear = float(np.hypot(lateral, vertical).min())
    assert clear > c.cable_radius() + 0.25, clear
    seats = seat_fit(seg)
    with (d / "plate_1.gcode").open() as fp:
        next(fp)
        header = next(fp).strip()
    assert header.startswith("; BambuStudio ")
    points = []
    for x0, y0, x1, y1, z, h, w, _, _ in seg:
        n = max(1, int(np.ceil(np.hypot(x1 - x0, y1 - y0) / 0.08)))
        points.extend(
            (x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, z, h, w)
            for i in range(n + 1)
        )
    track = np.asarray(points)
    first = bands(track, 0.2)
    bridge = bands(track, c.BED_FLAT + c.ROOF + 0.2)
    assert len(first) == len(bridge) == c.TURNS + 1
    assert len(np.unique(top)) == round((c.BED_FLAT + c.OD / 2) / 0.2)
    # Measure the distance from the extrusion envelope to the helical slot center.
    x, y, z, h, w = track.T
    rise = z - h / 2 - c.BED_FLAT
    a = c.turns(np.arctan2(rise, y)) % 1
    pitch = c.BAND + c.GAP_FREE
    start = c.RIM + c.GAP_FREE / 2 + a * pitch
    turn = np.clip(np.rint((x + c.FREE / 2 - start) / pitch), 0, c.TURNS - 1)
    e = np.abs(x + c.FREE / 2 - start - turn * pitch) - w / 2
    margin = e - (1 + c.FLATTEN) * pitch / (2 * np.pi) * np.arcsin(
        np.hypot(w / 2, h / 2) / clear
    )
    assert margin.min() > 0.30, margin.min()
    return {
        "studio_version": header.split()[-1],
        **seats,
        "layer_two_guide_corner": second_layer(np.array([s[:7] for s in seg])),
        **wall_checks(np.array([s[:7] for s in seg]), track),
        "one_part": obj["name"],
        "estimate_seconds": round(plate["total_predication"], 2),
        "estimate_g": round(filament["total_used_g"], 3),
        "layers": len(np.unique(top)),
        "plate_warning": plate["warning_message"],
        "extrusion_features": modes,
        "first_layer_runs_at_center_mm": first,
        "roof_layer_runs_at_center_mm": bridge,
        "sampled_bore_clear_diameter_mm": round(2 * clear, 4),
        "gap_to_cable_envelope_mm": round(clear - c.cable_radius(), 4),
        "sampled_half_gap_to_slot_center_mm": round(float(margin.min()), 4),
    }, seg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument(
        "--slice-env", type=Path, help="Offline Bambu Studio runtime shell setup."
    )
    arg = parser.parse_args()
    out = arg.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = c.checks()
    # Both round cuffs use the same clipped crown and bed flat as F07.
    reference = original.sleeve().slice(0.40)
    for station in [
        0.01,
        0.65,
        SEAT_DEPTH,
        c.FREE - SEAT_DEPTH,
        c.FREE - 0.65,
        c.FREE - 0.01,
    ]:
        current = c.sleeve().slice(station)
        delta = (current - reference).area() + (reference - current).area()
        assert delta < 0.015, (station, delta)
    path = project(out)
    report["sha256"] = {
        n: sha256((out / n).read_bytes()).hexdigest() for n in [PROJECT, STL]
    }
    if arg.slice_env:
        with TemporaryDirectory(dir=out) as tmp:
            d = Path(tmp)
            plate = plates.invoke(path, d, arg.slice_env.resolve())
            report["slice"], seg = inspect(d, plate)
        from .cover_guide import guide

        guide(out, report, seg)
    summary = json.dumps(report, indent=2)
    (out / "checks.json").write_text(summary + "\n")
    print(summary)


if __name__ == "__main__":
    main()
