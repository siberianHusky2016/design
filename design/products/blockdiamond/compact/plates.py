"""Build and probe the compact B4 souvenir projects on the A1.

Run python -m design.products.blockdiamond.compact.plates --slice-env "$BAMBU_ENV".
Use common, one size, and the unchanged J07 sleeve. The alternate black plate
replaces the common black plate for full-length two-inch screws. No printer I/O.
"""

import argparse
import itertools
import json
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as sh

from design.components.hardware import screw, wire
from design.components.printing import bambu

from .. import model as m
from .. import plates as base
from ..bars import plates as bars
from ..direct import plates as direct
from ..extend import plates as prior
from ..fit import cam as stem
from ..fit import grip
from ..fit import plates as fit
from ..isosceles import plates as old
from ..rings import plates as legacy
from . import cam, stack

DEFAULT = base.DEFAULT / "compact"
COMMON = (
    replace(fit.PLATES[0], name="K01-frame"),
    base.Plate(
        "K05-bushings", "white", ((8,) * 4, (9,) * 4, (10,) * 4), 0.10, 3, slow=True
    ),
    replace(fit.PLATES[3], name="K06-bars"),
)
ALTERNATE = replace(COMMON[-1], name="K06-long-bars")
COLORS = {**m.COLORS, **{s.key: s.color.upper() for s in cam.SIZES.values()}}


def heads(key):
    return (
        replace(fit.PLATES[1], name=f"K02-{key}-grip"),
        base.Plate("K03-head", key, ((6, 6), (7, 7), (3,)), 0.10, 3, slow=True),
    )


# Differences in the resolved Bambu Studio 2.9 A1 Basic PLA and PETG profiles.
# Keep the same printer, process and single active material slot on each bed.
PLA = {
    "additional_cooling_fan_speed": ["70"],
    "close_additional_fan_first_x_layers": ["1"],
    "close_fan_the_first_x_layers": ["1"],
    "cool_plate_temp": ["35"],
    "cool_plate_temp_initial_layer": ["35"],
    "effect_plate_temp": ["55"],
    "effect_plate_temp_initial_layer": ["55"],
    "eng_plate_temp": ["55"],
    "eng_plate_temp_initial_layer": ["55"],
    "fan_cooling_layer_time": ["80"],
    "fan_max_speed": ["80"],
    "fan_min_speed": ["60"],
    "filament_adhesiveness_category": ["100"],
    "filament_change_length": ["5"],
    "filament_cost": ["15.99"],
    "filament_density": ["1.26"],
    "filament_dev_ams_drying_heat_distortion_temperature": ["45"],
    "filament_dev_ams_drying_temperature": ["45"],
    "filament_dev_chamber_drying_bed_temperature": ["70"],
    "filament_dev_drying_cooling_temperature": ["45"],
    "filament_dev_drying_softening_temperature": ["50"],
    "filament_flow_ratio": ["0.98"],
    "filament_ids": ["GFA00"],
    "filament_max_volumetric_speed": ["21"],
    "filament_metal_stickiness": ["None"],
    "filament_prime_volume": ["30"],
    "filament_retraction_length": ["nil"],
    "filament_settings_id": ["Bambu PLA Basic @BBL A1"],
    "filament_start_gcode": [
        (
            "; filament start gcode\n"
            "{if  (bed_temperature[current_extruder] "
            ">55)||(bed_temperature_initial_layer[current_extruder] "
            ">55)}M106 P3 S200\n"
            "{elsif(bed_temperature[current_extruder] "
            ">50)||(bed_temperature_initial_layer[current_extruder] "
            ">50)}M106 P3 S150\n"
            "{elsif(bed_temperature[current_extruder] "
            ">45)||(bed_temperature_initial_layer[current_extruder] "
            ">45)}M106 P3 S50\n"
            "{endif}\n"
            "\n"
            "{if activate_air_filtration[current_extruder] && "
            "support_air_filtration}\n"
            "M106 P3 "
            "S{during_print_exhaust_fan_speed_num[current_extruder]} \n"
            "{endif}"
        )
    ],
    "filament_type": ["PLA"],
    "filament_wipe": ["nil"],
    "filament_wipe_distance": ["nil"],
    "filament_z_hop_types": ["nil"],
    "fins_extrude_safe_temp": ["57"],
    "hot_plate_temp": ["65"],
    "hot_plate_temp_initial_layer": ["65"],
    "impact_strength_z": ["13.8"],
    "nozzle_temperature": ["220"],
    "nozzle_temperature_initial_layer": ["220"],
    "nozzle_temperature_range_high": ["240"],
    "nozzle_temperature_range_low": ["190"],
    "overhang_fan_speed": ["100"],
    "overhang_fan_threshold": ["50%"],
    "slow_down_layer_time": ["6"],
    "slow_down_min_speed": ["20"],
    "supertack_plate_temp": ["45"],
    "supertack_plate_temp_initial_layer": ["45"],
    "temperature_vitrification": ["45"],
    "textured_plate_temp": ["65"],
    "textured_plate_temp_initial_layer": ["65"],
}


def generate(plate, parts, out):
    """Reuse the verified blue bed transforms for all three single-color heads."""
    out.mkdir(exist_ok=True, parents=True)
    if plate.color in m.COLORS:
        job = direct.generate(plate, parts, out)
    else:
        # The shared archive writer takes the three original PETG colors.
        # Only profile and title fields change after it checks every triangle.
        source = {
            n: (path, {**desc, "color": "blue"}, mesh)
            for n, (path, desc, mesh) in parts.items()
            if n in (3, 6, 7)
        }
        assert all(parts[n][1]["color"] == plate.color for n in source)
        with tempfile.TemporaryDirectory(dir=out) as temp:
            job = base.generate(replace(plate, color="blue"), source, Path(temp))
            with ZipFile(Path(temp) / job["file"]) as archive:
                files = {k: archive.read(k) for k in archive.namelist()}
        title = Path(job["file"]).stem
        new = title.removesuffix("-blue") + "-" + plate.color
        for k in (bambu.MODEL, bambu.MODEL_SETTINGS):
            files[k] = (
                files[k]
                .replace(title.encode(), new.encode())
                .replace(m.BLUE.encode(), COLORS[plate.color].encode())
            )
        cfg = json.loads(files[bambu.SETTINGS])
        for k in ("filament_colour", "default_filament_colour", "extruder_colour"):
            cfg[k] = [COLORS[plate.color]]
        if plate.color == "orange":
            cfg.update(PLA)
            files[bambu.MODEL] = files[bambu.MODEL].replace(
                b"PETG filament", b"PLA filament"
            )
        files[bambu.SETTINGS] = json.dumps(cfg, sort_keys=True, ensure_ascii=False)
        path = out / (new + ".3mf")
        bambu.archive(path, files)
        job.update(
            color=plate.color,
            file=path.name,
            sha256=sha256(path.read_bytes()).hexdigest(),
        )
    job["material"] = "PLA" if plate.color == "orange" else "PETG"
    job["source"] = "blue" if out.name == "common" else out.name
    job["file"] = f"{out.name}/{job['file']}"
    for obj in job["objects"]:
        obj["source"] = parts[int(obj["stl"][:2])][0].parents[1].name
    return job


def projects(root):
    """Reject mismatched counts and stale shared component exports."""
    out = root / "plates"
    parts = {
        key: legacy.inventory(root / key, COMMON + heads(key)) for key in cam.SIZES
    }
    shared = parts["blue"]
    for plate in COMMON:
        for n in set(itertools.chain(*plate.rows)):
            assert all(
                kit[n][0].read_bytes() == shared[n][0].read_bytes()
                for kit in parts.values()
            ), n
        yield generate(plate, shared, out / "common"), shared
    for key, kit in parts.items():
        for plate in heads(key):
            yield generate(plate, kit, out / key), kit
    caps = legacy.inventory(root / "alternate", (replace(ALTERNATE, rows=((11, 12),)),))
    alternate = {4: shared[4], **caps}
    yield generate(ALTERNATE, alternate, out / "alternate"), alternate


def controls(job, d):
    """Check the settings and the actual objects Studio reports after slicing."""
    result = json.loads((d / "result.json").read_text())
    [data] = result["sliced_plates"]
    cfg = json.loads((d / "effective.json").read_text())
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == ["0.4"]
    assert cfg["filament_type"][0] == job["material"]
    assert cfg["filament_colour"][0].upper() == COLORS[job["color"]].upper()
    assert (
        cfg["curr_bed_type"] == "Textured PEI Plate"
        and cfg["print_sequence"] == "by layer"
    )
    assert float(cfg["layer_height"]) == job["layer_mm"]
    assert float(cfg["brim_width"]) == job["brim_mm"]
    assert (cfg["enable_support"] == "1") == job["supports"]
    for key in ("nozzle_temperature", "textured_plate_temp", "filament_settings_id"):
        value = cfg[key][0]
        assert (
            value
            == (PLA if job["material"] == "PLA" else base.settings(COMMON[0]))[key][0]
        ), (key, value)
        job[key] = value
    [spool] = data["filaments"]
    assert spool["id"] == 1 and data["filament_change_times"] == 0
    assert not data["warning_message"], (job["file"], data["warning_message"])
    gcode = d / "plate_1.gcode"
    with gcode.open() as stream:
        header = "".join(itertools.islice(stream, 15))
    heights = re.search(r"; (?:object max height|max_z_height): ([0-9.,]+)", header)[
        1
    ].split(",")
    for source, printed, h in zip(
        job["objects"], data["objects"], heights, strict=True
    ):
        assert (
            source["object"] == printed["name"]
            and source["faces"] == printed["triangle_count"]
        )
        source["toolpath_height_mm"] = float(h)
        assert abs(source["height_mm"] - float(h)) <= 0.011, (source["object"], h)
    rows = list(base.paths(gcode))
    assert any(k == "Brim" for _, k, *_ in rows) == bool(job["brim_mm"])
    assert any(k.startswith("Support") for _, k, *_ in rows) == job["supports"]
    job.update(
        seconds=round(data["total_predication"], 3),
        grams=round(spool["total_used_g"], 4),
        warnings=data["warning_message"],
    )
    return rows


def frame(paths, x, y, layer, top):
    screws = [
        legacy.horizontal_clearance(paths, x + s * stack.HALF, 4.25, layer)
        for s in m.SIDES
    ]
    guide = prior.horizontal(paths, y, stem.ANCHOR + 4.25)
    thumb = prior.horizontal(paths, y, grip.CROSS + 4.25)
    assert min(screws) > screw.THREAD and min(guide, thumb) > 2.2, (
        screws,
        guide,
        thumb,
    )
    sampled = []
    for z in (25.0, 50.0, 80.0, 100.0, top - 2.0):
        q = paths.q[paths.layer(paths.z[np.argmin(abs(paths.z - z))])]
        sizes = np.max(q[:, :2] + q[:, 4:5] / 2, axis=0) - np.min(
            q[:, :2] - q[:, 4:5] / 2, axis=0
        )
        assert np.allclose(sizes, [3.8, 5.4], atol=0.08), (z, sizes)
        sampled.append(sizes)
    return {
        "axle_screw_bore_mm": round(min(screws), 4),
        "rail_pin_opening_mm": round(thumb, 4),
        "fixed_guide_pin_opening_mm": round(guide, 4),
        "rail_sampling_width_depth_mm": np.round(sampled, 4).tolist(),
    }


def hardware_checks(job, p):
    """Use all bead widths above each land, including arcs approximated as chords."""
    seat_height = stack.head_seat(job["source"] == "alternate") - stack.CAP
    checks = job["checks"]
    assert not p.support.any()
    bore = []
    heads = []
    nuts = []
    depths = []
    land_heights = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n == 4:
            continue
        assert n in (11, 12)
        cx, cy = obj["center"]
        for side in m.SIDES:
            x = cx + side * stack.HALF
            y = cy
            dist = p.distances(x, y)
            bore.append(float(2 * dist.min()))
            floor = p.z[p.model & (dist < 3.2)].max()
            # At 0.10 mm layers Studio snaps the 1.35 mm seat to 1.40 mm.
            assert abs(floor - seat_height) <= job["layer_mm"] / 2 + 0.001, (
                floor,
                seat_height,
            )
            land_heights.append(round(float(floor), 4))
            above = p.model & (p.z > floor + 0.001)
            depth = obj["toolpath_height_mm"] - floor
            depths.append(round(float(depth), 4))
            # Confirm a complete annular seating ledge under each fastener.
            angles = np.deg2rad(np.arange(0, 360, 3))
            pts = np.c_[np.cos(angles), np.sin(angles)] * 2.80 + [x, y]
            seat = p.q[p.layer(floor) & (dist < 3.3)]
            lines = sh.linestrings(seat[:, :4].reshape(-1, 2, 2))
            gaps = sh.distance(sh.points(pts)[:, None], lines) - seat[:, 4] / 2
            assert np.max(np.min(gaps, axis=1)) < 0.10
            if n == 11:
                heads.append(float(2 * dist[above].min()))
                assert depth > screw.HEAD_HEIGHT
            else:
                assert depth > screw.NUT_H
                # A round gauge alone misses extrusion at hex corners.
                nearby = above & (dist < 5.2)
                low, high = screw.NUT_AF, 9.0
                assert p.clearance(bars.nut_shape(x, y, low), nearby) > 0
                assert p.clearance(bars.nut_shape(x, y, high), nearby) < 0
                for _ in range(18):
                    af = (low + high) / 2
                    if p.clearance(bars.nut_shape(x, y, af), nearby) > 0:
                        low = af
                    else:
                        high = af
                nuts.append(float(low))
    assert len(bore) == 4 and min(bore) > screw.THREAD
    assert len(heads) == len(nuts) == 2 and min(heads) > screw.HEAD_DIAMETER
    checks.update(
        through_clear_diameters_mm=np.round(bore, 4).tolist(),
        screw_head_clear_diameters_mm=np.round(heads, 4).tolist(),
        nut_clear_across_flats_mm=np.round(nuts, 4).tolist(),
        seat_floor_height_mm=land_heights,
        pocket_depths_mm=depths,
        minimum_screw_head_radial_gap_mm=round(
            (min(heads) - screw.HEAD_DIAMETER) / 2, 4
        ),
        minimum_nut_flat_gap_mm=round((min(nuts) - screw.NUT_AF) / 2, 4),
        model_scope="Projected extrusion widths. No shrinkage, wear or physical fit test. The outer rings are intentionally exposed.",
    )


def groove_seats(job, p):
    """Sample the midpoint of each thin annular wall at 72 angles per groove layer."""
    radius = (stack.GROOVE_D + stack.BORE) / 4
    theta = np.deg2rad(np.arange(0, 360, 5))
    probes = radius * np.column_stack([np.cos(theta), np.sin(theta)])
    widths = []
    diameters = []
    layers = 0
    worse = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n not in (8, 10):
            continue
        x, y = obj["center"]
        z0 = (
            stack.GROOVES[-1] - stack.BRIDGE if n == 8 else stack.CAP - stack.GROOVES[1]
        )
        # Keep only complete 0.1 mm layers inside the flat part of the groove.
        local = p.model & (abs(p.q[:, 0] - x) < 4) & (abs(p.q[:, 1] - y) < 4)
        local &= abs(p.z - job["layer_mm"] / 2 - z0) < 0.3001
        zs = np.unique(p.z[local])
        assert len(zs) >= 5
        for h in zs:
            q = p.q[local & (p.z == h)]
            points = probes + [x, y]
            off = points[:, None, :] - q[None, :, :2]
            vector = q[:, 2:4] - q[:, :2]
            u = np.sum(off * vector, axis=2) / np.maximum(
                1.0e-12, np.sum(vector**2, axis=1)
            )
            d = (
                np.linalg.norm(off - u.clip(0, 1)[:, :, None] * vector, axis=2)
                - q[None, :, 4] / 2
            )
            worse.append(float(d.min(axis=1).max()))
            widths.extend(q[:, 4])
            diameters.append(
                (np.linalg.norm(q[:, :2] - [x, y], axis=1) + q[:, 4] / 2).max() * 2
            )
            layers += 1
    assert max(worse) < 0, (job["file"], max(worse))
    assert (
        min(diameters) > stack.GROOVE_D - 0.15
        and max(diameters) < stack.GROOVE_D + 0.15
    )
    return {
        "groove_min_diameter_mm": round(float(min(diameters)), 3),
        "groove_max_diameter_mm": round(float(max(diameters)), 3),
        "groove_layer_count_all_bushings": layers,
        "groove_samples": layers * len(probes),
        "groove_line_width_mm": [
            round(float(min(widths)), 3),
            round(float(max(widths)), 3),
        ],
    }


def lettering(paths, x, y, mesh, spec):
    """Check the front size and both rear channels in the printed thumb."""
    center = np.array([x, y + mesh.extents[1] / 2 + grip.STOP - grip.BADGE])
    numbers = cam.number(spec)
    heights = (
        round(grip.SIZE_FLOOR - grip.BACK, 3),
        round(grip.REAR_FLOOR + grip.BACK, 3),
    )
    levels = np.unique(paths.z[paths.model & (np.abs(paths.q[:, 0] - x) < 13)])

    def level(value):
        real = levels[np.argmin(np.abs(levels - value))]
        assert abs(real - value) < 0.01
        return real

    result = {}
    for name, region, bottom, top, rear in [
        ("front_size", numbers, heights[0], heights[0] + 0.6, False),
        ("rear_diamond", grip.back_badge(), 0.0, -heights[1], True),
        ("rear_frame", grip.rear_rim(), 0.0, 0.4, True),
    ]:
        probes = sh.points(sh.get_coordinates(region.buffer(-0.245).segmentize(0.105)))
        assert len(probes) > 15
        slices = []
        for k in np.arange(round(bottom / 0.2) + 1, round(top / 0.2) + 1):
            ref = old.local_slice(paths, level(k * 0.2), center, np.array([15.0, 15.0]))
            if rear:
                ref = sh.affinity.scale(ref, xfact=-1, origin=(0.0, 0.0))
            gap = sh.distance(probes, ref)
            assert min(gap) > 0.02, (name, k, min(gap))
            slices.append(float(min(gap)))
            if k == 1:
                window = sh.box(-13, -11, 13, 13)
                islands = [
                    p.area
                    for p in sh.get_parts(ref)
                    if window.covers(p) and p.area > 0.001
                ]
                assert len(islands) == 1 and islands[0] > 15, islands
                result["rear_center_first_layer_mm2"] = round(islands[0], 4)
        surface = old.local_slice(
            paths, level(top + 0.2 if rear else bottom), center, np.array([15.0, 15.0])
        )
        if rear:
            surface = sh.affinity.scale(surface, xfact=-1, origin=(0.0, 0.0))
        setbacks = sh.distance(probes, surface)
        assert float(max(setbacks)) < 0.16, (name, max(setbacks))
        result.update(
            {
                f"{name}_open_stroke_gap_mm": round(min(slices), 4),
                f"{name}_stroke_probes": len(slices) * len(probes),
                f"{name}_floor_max_gap_mm": round(float(max(setbacks)), 4),
            }
        )
    return result


def wire_paths(paths, job, n, x, y, spec):
    """Probe actual curved and straightened cables against full-width toolpaths."""
    part = fit.placement(n)
    height = part.solid.rotate(part.bed).bounding_box()
    height = height[5] - height[2]
    wire_count = 0
    clearance = []
    interior = []
    extra = []
    points = 0
    for side, hand in itertools.product((-1, 1), repeat=2):
        line = cam.lead(spec, 0.0, side, hand)[0]
        wire_count += 1
        samples = direct.bed_points(direct.resample(line, 0.10), part, (x, y))
        samples = samples[(samples[:, 2] > -1.25) & (samples[:, 2] < height + 1.25)]
        model = direct.surface_distances(paths, samples) - wire.WIRE / 2
        support = direct.surface_distances(paths, samples, True) - wire.WIRE / 2
        inside = (samples[:, 2] >= 0) & (samples[:, 2] <= height)
        assert min(model) > 0.05 and min(support) > 0.05, (
            n,
            side,
            hand,
            model.min(),
            support.min(),
            samples[np.argmin(model)],
        )
        clearance.append(model.min())
        extra.append(support.min())
        interior.append(model[inside].min())
        points += len(samples)
    if n == 3:
        # Include each projected tangent to the guide surface for all 47
        # positions. A second trace straightens the approach above the guide.
        samples = []
        for t in np.linspace(0, 1, 47):
            for side, hand in itertools.product((-1, 1), repeat=2):
                line = cam.lead(spec, t, side, hand)[0]
                k = np.argmin(np.abs(-line[:, 1] - stem.ENTRY))
                assert abs(-line[k, 1] - stem.ENTRY) < 1e-6
                for nodes in [line[max(k - 24, 0) : k + 1], line[[66, k]]]:
                    vec = direct.resample(nodes, 0.1)
                    samples.extend(vec[vec[:, 1] < -stem.ENTRY + 1.4])
        bed = direct.bed_points(np.array(samples), part, (x, y))
        margin = direct.surface_distances(paths, bed) - wire.WIRE / 2
        assert margin.min() > 0.05, margin.min()
        job["inlet_approach_gap_mm"] = round(margin.min(), 4)
        job["inlet_poses"] = 47
        job["inlet_centers_abs_x_z_mm"] = [stem.GUIDE_X, stem.GUIDE_Z]
        job["upper_crimp_station_mm"] = spec.upper
    return {
        "wire_count": wire_count,
        "probe_count": points,
        "probe_spacing_max_mm": 0.10,
        "wire_min_gap_by_lead_mm": np.round(clearance, 4).tolist(),
        "wire_min_gap_within_print_height_mm": round(min(interior), 4),
        "wire_min_gap_including_tails_mm": round(min(clearance), 4),
        "wire_to_brim_or_support_mm": round(min(extra), 4),
    }


def lobe(paths, obj, spec, hand, first):
    """Probe a full-size journal through the swept slot and both wire ports."""
    center = np.asarray(cam.lobe(spec).bounding_box()).reshape((2, 3)).mean(axis=0)[:2]
    orientation = np.array([hand, 1])

    def at(point):
        return obj["center"] + orientation * (point - center)

    pivot = at([-stack.HALF, 0])
    arc = np.array(
        [
            pivot + m.polar(stack.PITCH, u) * orientation
            for u in np.linspace(0, spec.sweep, 47)
        ]
    )
    # A polyline joins adjacent probes so that a bead between poses is also tested.
    sweeping = paths.clearance(sh.LineString(arc)) - stack.AXLE_R
    pivot_d = 2 * paths.radius(*pivot)
    locations = [
        at(cam.eye(spec, 0) + side * wire.PAIR * cam.axis(spec, 0)) for side in m.SIDES
    ]
    ports = [2 * paths.radius(*location) for location in locations]
    # A flare can open into a tread groove even when the nominal bore is
    # clear. Demand two enclosed holes in the same first-layer perimeter.
    surface = max(sh.get_parts(first), key=lambda poly: poly.area)
    holes = [sh.Polygon(h) for h in surface.interiors if sh.Polygon(h).area > 0.1]
    walls = []
    for location in locations:
        [opening] = [h for h in holes if h.contains(sh.Point(location))]
        other = [surface.exterior, *(h for h in holes if h is not opening)]
        wall = min(opening.distance(h) for h in other)
        assert wall > 0.40, (obj["object"], location, wall)
        walls.append(wall)
    assert pivot_d > 2 * stack.AXLE_R and min(ports) > wire.WIRE
    assert sweeping > 0, (obj["object"], sweeping)
    pin = at(cam.stud(spec, 0))
    radii = paths.radial_envelope(*pin, paths.z > stack.THICK + 0.001, 3.0)
    neck = [2 * r for z, r in radii.items() if 0.35 < z - stack.THICK < 1.35]
    lip = 2 * radii[max(radii)]
    assert len(neck) >= 9 and np.allclose(neck, cam.STUD_D, atol=0.08)
    assert abs(lip - cam.LIP_D) < 0.08 and lip - max(neck) > 0.7
    obj.update(
        pivot_clear_diameter_mm=round(pivot_d, 4),
        wire_port_clear_diameters_mm=np.round(ports, 4).tolist(),
        front_flare_first_layer_walls_mm=np.round(walls, 4).tolist(),
        slot_radial_margin_mm=round(sweeping, 4),
        slot_poses=len(arc),
        stud_diameter_mm=round(min(neck), 4),
        lip_diameter_mm=round(lip, 4),
        lip_radial_overhang_mm=round((lip - max(neck)) / 2, 4),
    )


def inspect(job, d, parts):
    return inspect_rows(job, controls(job, d), parts)


def inspect_rows(job, rows, parts):
    """Probe a kit group in its original print coordinates after slicing."""
    combined = legacy.Paths(rows)
    checks = job["checks"] = {}
    pins = []
    bushings = []
    spec = cam.SIZES.get(job["source"])
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = parts[n][2]
        # Isolate each object. Studio adjusts the last few layers of adjacent
        # parts independently, and each object has its own brim or support.
        margin = 11.9 if job["supports"] else job["brim_mm"] + 4.4
        dx, dy = mesh.extents[:2] / 2 + margin
        paths = legacy.Paths(
            [r for r in rows if abs(r[3][0] - x) < dx and abs(r[3][1] - y) < dy]
        )
        obj["bed_contacts_mm2"], obj["vertical_bores_mm"] = direct.profile_checks(
            paths, mesh, x, y
        )
        q = paths.q[paths.layer(0.2)]
        assert len(q) > 0
        first = sh.union_all(
            sh.buffer(sh.linestrings(q[:, :4].reshape(-1, 2, 2)), q[:, 4] / 2)
        )
        obj["first_layer_model_mm2"] = round(float(first.area), 3)
        assert first.area > 5, obj
        if n == 1:
            checks.update(frame(paths, x, y, job["layer_mm"], obj["height_mm"]))
        elif n == 2:
            checks.update(fit.thumb(paths, x, y, mesh, job["layer_mm"]))
            checks.update(lettering(paths, x, y, mesh, spec))
        elif n in (3, 5):
            checks.update(fit.slider(paths, n, x, y))
            checks.update(wire_paths(paths, job, n, x, y, spec))
            checks.update(fit.seat(paths, n, x, y))
            if n == 3:
                checks.update(fit.guide_pin(paths, x, y))
                checks.update(fit.diamond(paths, x, y, job))
            else:
                checks.update(prior.verify_splices(paths, x, y))
        elif n == 4:
            pins.append(fit.pin_size(paths, x, y))
        elif n in (6, 7):
            lobe(paths, obj, spec, 1 if n == 6 else -1, first)
        elif n in (8, 9, 10):
            bore = paths.radius(x, y) * 2
            assert bore > screw.THREAD
            bushings.append(bore)
            if n != 9:
                envelope = paths.radial_envelope(x, y, paths.z > 2.45, 3.7)
                journal = max(envelope.values()) * 2
                assert abs(journal - 2 * stack.AXLE_R) < 0.08
                obj["journal_max_diameter_mm"] = round(journal, 4)
    if pins:
        assert len(pins) == 2
        checks["both_pin_shaft_cap_diameters_mm"] = pins
        hardware_checks(job, combined)
    if bushings:
        assert len(bushings) == 12
        checks["min_screw_passage_mm"] = round(min(bushings), 4)
        checks.update(groove_seats(job, combined))
    print(job["file"], job["seconds"], job["grams"], flush=True)
    return job


def trial(item, out, env):
    job, parts = item
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        folder = Path(scratch)
        base.invoke(out / job["file"], folder, env)
        return inspect(job, folder, parts)


def summary(jobs):
    kits = {}
    for key in cam.SIZES:
        selected = [j for j in jobs if j["file"].split("/")[0] in ("common", key)]
        assert len(selected) == 5
        objects = [o for j in selected for o in j["objects"]]
        head = [o for o in objects if "lip_diameter_mm" in o]
        assert len(head) == 4
        journal = max(o.get("journal_max_diameter_mm", 0) for o in objects)
        slot_gap = (
            min(o["slot_radial_margin_mm"] for o in head) + stack.AXLE_R - journal / 2
        )
        assert slot_gap > 0, (key, slot_gap)
        frame, _, caps, handle, guide = [j["checks"] for j in selected]
        shaft, cap = np.max(caps["both_pin_shaft_cap_diameters_mm"], axis=0)
        shaft_gap = (
            min(
                frame["rail_pin_opening_mm"],
                frame["fixed_guide_pin_opening_mm"],
                guide["guide_pin_opening_mm"],
                handle["thumb_pin_clear_diameter_mm"],
            )
            - shaft
        )
        head_gap = (
            min(
                guide["pin_counterbore_clear_diameter_mm"],
                handle["thumb_counterbore_clear_diameter_mm"],
            )
            - cap
        )
        assert min(shaft_gap, head_gap) > 0, (key, shaft_gap, head_gap)
        kits[key] = {
            "files": [j["file"] for j in selected],
            "parts": len(objects),
            "projects": len(selected),
            "grams": round(sum(j["grams"] for j in selected), 4),
            "seconds": round(sum(j["seconds"] for j in selected), 3),
            "min_pin_diametral_margin_mm": round(float(shaft_gap), 4),
            "min_pin_head_diametral_margin_mm": round(float(head_gap), 4),
            "min_flare_first_layer_wall_mm": min(
                min(o["front_flare_first_layer_walls_mm"]) for o in head
            ),
            "min_pivot_radial_margin_mm": round(
                (min(o["pivot_clear_diameter_mm"] for o in head) - journal) / 2, 4
            ),
            "min_slot_radial_margin_mm": round(slot_gap, 4),
            "min_lobe_wire_port_mm": min(
                min(o["wire_port_clear_diameters_mm"]) for o in head
            ),
        }
    return {
        "slicer": "Bambu Studio " + base.settings(COMMON[0])["version"],
        "scope": "Offline A1 0.4 mm Studio slices. First layer areas estimate contact from projected model beads. Tests omit shrink, stringing, sag and wear. No physical fit or adhesion test.",
        "kit_counts": "Each size uses three common jobs and two color-specific jobs. Add the independent J07 sleeve. For 2 inch hardware substitute the alternate K06 for the common K06.",
        "by_size": kits,
        "jobs": jobs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument(
        "--slice-env",
        type=Path,
        required=True,
        help="Bambu Studio setup script exporting BS",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    with ThreadPoolExecutor(3) as pool:
        jobs = list(
            pool.map(
                lambda item: trial(item, out, args.slice_env.resolve()), projects(root)
            )
        )
    for job in jobs:
        assert sha256((out / job["file"]).read_bytes()).hexdigest() == job["sha256"]
        for obj in job["objects"]:
            src = root / obj["source"] / "stl" / obj["stl"]
            assert sha256(src.read_bytes()).hexdigest() == obj["source_sha256"]
    (out / "verification.json").write_text(
        json.dumps(summary(jobs), indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    main()
