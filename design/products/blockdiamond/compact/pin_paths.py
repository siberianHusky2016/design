"""Check the A1 toolpaths for the two sprung guide pins and their common socket.

Use the matched layout.json and plate_1.gcode from the by-object slice.
Run with python -m design.products.blockdiamond.compact.pin_paths SLICE_DIR.
"""

import argparse
import json
from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise, product
from pathlib import Path

import numpy as np
import shapely as sh

from design.components.hardware import wire

from .. import plates as base
from ..fit import cam as stem
from ..rings.plates import Paths
from . import cam, plates


@dataclass
class Layer:
    low: float
    high: float
    poly: object
    rows: np.ndarray


def sections(paths, offset=0, region=(-1.0e4, 1.0e4)):
    """Half the bead width gives its radius. Adjacent layers bound the slab."""
    levels = np.unique(paths.z[paths.model])
    for lo, hi in zip(np.r_[0.0, levels[:-1]], levels, strict=True):
        if hi + offset < region[0] or lo + offset > region[1]:
            continue
        rows = paths.q[paths.layer(hi)]
        yield Layer(lo + offset, hi + offset, footprint(rows), rows)


def footprint(q):
    if not len(q):
        return sh.Polygon()
    return sh.union_all(
        sh.buffer(sh.linestrings(q[:, :4].reshape(-1, 2, 2)), q[:, 4] / 2, quad_segs=12)
    )


def collect(d):
    """All parts are centered on their mesh bounds on the saved A1 plate."""
    layout = json.loads((d / "layout.json").read_text())
    objects = [
        o
        for group in layout["groups"]
        for o in group["parts"]
        if int(o["name"][:2]) in (1, 3, 4)
    ]
    assert sorted(int(o["name"][:2]) for o in objects) == [1, 3, 4, 4]
    rows = list(base.paths(d / "plate_1.gcode"))
    mid = (
        np.asarray([row[3] for row in rows]) + np.asarray([row[4] for row in rows])
    ) / 2
    for obj in objects:
        assert obj["rotation"] == 0
        a, b, c, e = obj["bounds"]
        n = int(obj["name"][:2])
        dx, dy = (c + a) * 0.5, (e + b) * 0.5
        margin = 6.35 if n == 1 else 3.35
        hit = np.flatnonzero(
            (mid[:, 0] > a - margin)
            & (mid[:, 0] < c + margin)
            & (mid[:, 1] > b - margin)
            & (mid[:, 1] < e + margin)
        )
        local = []
        for i in hit:
            h, k, w, (x1, y1), (x2, y2), f = rows[i]
            local.append((h, k, w, (x1 - dx, y1 - dy), (x2 - dx, y2 - dy), f))
        p = Paths(local)
        assert not p.support.any(), obj["name"]
        yield n, obj["name"], p


def adhesion(p):
    a, b = list(sections(p, region=(0, 0.41)))[:2]
    brim = footprint(p.q[~p.model])
    assert not brim.is_empty and abs(a.high - 0.20) < 0.001
    return {
        "first_layer_islands": len(sh.get_parts(a.poly)),
        "contact_mm2": a.poly.area,
        "brim_gap_mm": a.poly.distance(brim),
        "first_over_brim_mm2": (a.poly & brim).area,
        "second_over_brim_mm2": (b.poly & brim).area,
    }


def wire_tests(guide):
    # This probe follows each real cable through the printed guide. It also
    # exercises the curved and straight approaches at 47 trigger positions.
    record = {}
    info = plates.wire_paths(guide, record, 3, 0, 0, cam.SIZES["blue"])
    return {**record, **info, "wire_diameter_mm": wire.WIRE}


def holes(layers):
    # A path in an infill void cannot substitute for a cable bore. Follow
    # the cable center through each layer and measure the enclosure.
    c = stem.fan_curve()
    result = {}
    for dx, dz in product((-1, 1), repeat=2):
        samples = []
        for lay in layers:
            s = (lay.low + lay.high) / 2 + stem.ANCHOR
            if s >= stem.TOP:
                continue
            pt = sh.Point(
                dx * np.interp(s, -c[:, 1], c[:, 0]),
                dz * np.interp(s, -c[:, 1], c[:, 2]),
            )
            rings = [sh.Polygon(h) for g in sh.get_parts(lay.poly) for h in g.interiors]
            cavity = [r for r in rings if r.contains(pt)]
            assert len(cavity) == 1, (s, dx, dz, pt, len(cavity))
            wall = next(
                g for g in sh.get_parts(lay.poly) if sh.Polygon(g.exterior).contains(pt)
            )
            open_d = 2 * cavity[0].boundary.distance(pt)
            # Measure the narrowest solid web to other macroscopic voids.
            borders = [wall.exterior] + [
                r.boundary for r in rings if r != cavity[0] and r.area > 0.25
            ]
            samples.append((open_d, min(cavity[0].distance(l) for l in borders)))
        result[f"X{dx:+d} Z{dz:+d}"] = {
            "enclosed_layers": len(samples),
            "min_centered_horizontal_diameter_mm": min(d for d, _ in samples),
            "min_same_layer_web_mm": min(w for _, w in samples),
        }
    return result


def supported(layers):
    """Find islands with no previous-layer landing."""
    contacts = []
    for lower, upper in pairwise(layers):
        for poly in sh.get_parts(upper.poly):
            if poly.area < 1.0e-5:
                continue
            contacts.append((lower.poly & poly).area)
    return {
        "layers": len(layers),
        "isolated_islands": sum(x < 0.0001 for x in contacts),
        "min_island_foot_mm2": min(contacts),
    }


def project(layers, lo, hi, sweep=False):
    """See the installed X/Z guide or rail from one Z slab of the pin.

    Every connected patch of a deposited layer between lo and hi projects
    to a closed X interval, extruded over the whole Y interval of that
    layer. Translating those intervals to the right gives the forbidden
    region for a pin moving in from the left at any insertion depth.
    """
    band = sh.box(-20, lo, 20, hi)
    seen = []
    for layer in layers:
        for patch in sh.get_parts(layer.poly & band):
            if patch.area < 1.0e-9:
                continue
            a, _, b, _ = patch.bounds
            seen.append(sh.box(a, -layer.high, 20 if sweep else b, -layer.low))
    return sh.union_all(seen)


def window(layers, x0, x1):
    """Opposing print boundaries in the central rectangular opening."""
    right, left = 10.0, -10.0
    top, bottom = 10.0, -10.0
    for lay in layers:
        for p in sh.get_parts(lay.poly & sh.box(x0, -6, x1, 6)):
            _, z0, _, z1 = p.bounds
            if z0 < 0 < z1:
                if lay.low > 0:
                    right = min(right, lay.low)
                elif lay.high < 0:
                    left = max(left, lay.high)
                else:
                    raise AssertionError(("blocked opening", x0, x1, lay.low))
            if lay.low <= 0 <= lay.high:
                if z0 > 0:
                    top = min(top, z0)
                elif z1 < 0:
                    bottom = max(bottom, z1)
    assert -6 < left < 0 < right < 6 and -6 < bottom < 0 < top < 6, (
        x0,
        x1,
        left,
        right,
        bottom,
        top,
    )
    return {
        "width_y_mm": right - left,
        "height_z_mm": top - bottom,
        "half_widths_y_mm": [right, -left],
        "half_heights_z_mm": [-bottom, top],
    }


def paired_fit(guide, rail):
    """Pass a hull of sampled rail sections through each guide layer."""
    slide = stem.slide()
    plain = []
    for level in (3.0, 12.0, 17.0) if rail.z.max() < 30 else (25.0, 50.0, 80.0, 100.0):
        q = rail.q[rail.layer(min(np.unique(rail.z), key=lambda z: abs(z - level)))]
        plain.append(footprint(q).convex_hull)
    body = sh.union_all(plain).convex_hull
    gap = min(body.distance(lay.poly) for lay in guide)
    assert gap > 0
    return {
        "min_hull_to_guide_mm": gap,
        "min_cad_to_guide_mm": min(slide.distance(lay.poly) for lay in guide),
    }


def bearing(pair, dx):
    return any(sh.intersects(sh.affinity.translate(a, xoff=dx), b) for a, b in pair)


def travel(pair, direction):
    """Find the first projected contact in each axial direction."""
    free = next(
        (
            x
            for x in [0.0, -0.015, -0.03, -0.05, -0.08, -0.12, 0.015, 0.03, 0.05, 0.08]
            if not bearing(pair, x)
        ),
        None,
    )
    if free is None:
        raise AssertionError("No seated position in layered assembly")
    block = direction * 0.8
    assert bearing(pair, block), ("No bearing", direction)
    for _ in range(18):
        mid = (free + block) * 0.5
        if bearing(pair, mid):
            block = mid
        else:
            free = mid
    return free


def profile(layers, x):
    """Measure each outer rail wall at the broadest cut through the pin bore."""
    results = []
    line = sh.LineString([(x, -4), (x, 4)])
    for lay in layers:
        if lay.low > 1.5 or lay.high < -1.5:
            continue
        pieces = [part for part in sh.get_parts(lay.poly & line) if part.length > 0.05]
        spans = []
        for sign in (-1, 1):
            side = [piece for piece in pieces if sign * piece.centroid.y > 0]
            assert side, ("Missing rail wall", x, lay.low, sign)
            spans.append(
                max(p.bounds[3] for p in side) - min(p.bounds[1] for p in side)
            )
        results.append(min(spans))
    return min(results)


def spring(poly, amount):
    from . import snap_guide as j

    if amount == 0:
        return poly

    def bend(xy):
        points = np.column_stack([xy[:, 0], xy[:, 1] - j.A, np.zeros(len(xy))])
        return j.bend(points, amount)[:, :2] + [0, j.A]

    return sh.transform(sh.segmentize(poly, 0.05), bend)


def prongs(layer):
    """Inspect the complete width of both beams, including their straight roots."""
    from . import snap_guide as j

    xs = np.linspace(j.ROOT + 0.15, j.SHOULDER - 0.25, 51)
    lines = sh.linestrings(
        np.stack(
            (np.c_[xs, np.full_like(xs, -4)], np.c_[xs, np.full_like(xs, 4)]), axis=1
        )
    )
    parts, ids = sh.get_parts(sh.intersection(lines, layer.poly), return_index=True)
    # Sum only deposited widths. Do not count gaps between adjacent beads.
    widths = []
    paths = layer.rows
    for sign in (-1, 1):
        side = sh.get_y(sh.centroid(parts)) * sign > 0
        widths.extend(np.bincount(ids[side], sh.length(parts)[side], minlength=len(xs)))
    counts = []
    for x in xs:
        seg = paths[(paths[:, 0] > x) != (paths[:, 2] > x)]
        ys = seg[:, 1] + (x - seg[:, 0]) * (seg[:, 3] - seg[:, 1]) / (
            seg[:, 2] - seg[:, 0]
        )
        counts.extend([int((ys > 0).sum()), int((ys < 0).sum())])
    return min(widths), min(counts)


def swept_profile(layers, lo, hi):
    """Sweep material parallel to X, from outside the guide through to the stop."""
    projected = project(layers, lo, hi)
    # The nearest material in each Y band is the complete obstruction
    # to an incoming pin over all axial translations.
    swept = project(layers, lo, hi, True)
    return projected, swept


def pin_inspect(pin, g, r):
    from . import snap_guide as j

    layers = list(sections(pin, -j.DEPTH / 2))
    xmin = (j.HEAD + j.END) * 0.5
    assembly = []
    tests = []
    spring_shapes = []
    beam = []
    hook = []
    z_clear = []
    for layer in layers:
        layer.poly = sh.affinity.translate(layer.poly, xoff=xmin)
        layer.rows[:, [0, 2]] += xmin
        a, b = layer.low, layer.high
        obstacle, travel_bands = swept_profile(g + r, a, b)
        bent = spring(layer.poly, j.SQUEEZE)
        assembly.append((layer.poly, obstacle))
        spring_shapes.append((bent, travel_bands))
        pin_tip = bent & sh.box(j.ROOT + 0.10, -4, j.END + 1, 4)
        margin = pin_tip.distance(travel_bands)
        free_tip = (layer.poly & sh.box(j.END - 0.20, -4, j.END + 1, 4)).distance(
            travel_bands
        )
        slit = sh.LineString([(j.ROOT + 0.10, 0), (j.END + 1, 0)])
        tests.append(
            (
                margin,
                free_tip,
                2 * pin_tip.distance(slit),
                2 * layer.poly.distance(slit),
            )
        )
        beam.append(prongs(layer))
        # At the center of the land compare each hook with its own receiving
        # lip. Keep the bed layer separate from the thicker middle courses.
        contact = (
            sh.LineString(
                [(j.SHOULDER + j.LAND * 0.5, -4), (j.SHOULDER + j.LAND * 0.5, 4)]
            )
            & layer.poly
        )
        throat = sh.LineString([(j.LEDGE - 0.18, -4), (j.LEDGE - 0.18, 4)]) & obstacle
        levels = []
        for sign in [-1, 1]:
            mask = sh.box(-10, 0, 10, 4) if sign > 0 else sh.box(-10, -4, 10, 0)
            ledge = throat & mask
            tip = contact & mask
            lip = tip.bounds[3] if sign > 0 else -tip.bounds[1]
            opening = ledge.bounds[1] if sign > 0 else -ledge.bounds[3]
            levels.append(lip - opening)
        hook.append(levels)
        # The throat width can differ at the rounded corners. Check for
        # clearance at both Z faces with an added 0.04 mm on each side.
        expanded = project(g + r, a - 0.04, b + 0.04, True)
        z_clear.append(pin_tip.distance(expanded))
    lo = travel(assembly, -1)
    hi = travel(assembly, 1)
    mins = np.min(tests, axis=0)
    # At the head stop the underside may be tangent. Back off 0.005 mm
    # so a shared face cannot be mistaken for a collision.
    assert not bearing(spring_shapes, hi - 0.005)
    # Interpolate the flexion before the flat hook land exits the throat,
    # and recheck contact while the arms open inside the recess.
    checks = []
    stations = np.r_[
        np.linspace(0.0, 0.15, 16),
        np.linspace(0.16, j.SHOULDER + j.LAND - j.SEAT, 48, endpoint=False),
        np.linspace(j.SHOULDER + j.LAND - j.SEAT, j.END - j.SEAT, 33),
    ]
    for dist in stations:
        paths = [(spring(a, j.squeeze(dist)), b) for a, b in assembly]
        if bearing(paths, hi - dist - 0.003):
            checks.append(float(dist))
    brim = sh.affinity.translate(footprint(pin.q[~pin.model]), xoff=xmin)
    slot = sh.box(j.ROOT, -j.GAP / 2, j.END, j.GAP / 2)
    inner = sh.box(j.ROOT, -j.GAP / 2, j.END - 1.0, j.GAP / 2)
    rear = min(l.poly.bounds[0] for l in layers) + lo
    nose = max(l.poly.bounds[2] for l in layers) + hi
    left = min(
        -l.poly.bounds[0] for l in g if -j.HEAD_HALF < l.high and l.low < j.HEAD_HALF
    )
    right = min(l.poly.bounds[2] for l in g if -j.TIP < l.high and l.low < j.TIP)
    return dict(
        left_stop_mm=lo,
        right_stop_mm=hi,
        end_play_mm=hi - lo,
        worst_head_recess_over_float_mm=left + rear,
        worst_tip_recess_over_float_mm=right - nose,
        min_pushed_y_clearance_mm=mins[0],
        min_clearance_with_0p04_z_expansion_mm=min(z_clear),
        nose_rest_clearance_mm=mins[1],
        min_squeezed_split_mm=mins[2],
        min_relaxed_split_mm=mins[3],
        brim_in_split_mm2=(brim & slot).area,
        brim_in_split_excluding_last_mm_mm2=(brim & inner).area,
        compressed_sweep_clear=True,
        insertion_samples=len(stations),
        transition_collision_positions_mm=checks,
        printed_height_mm=layers[-1].high - layers[0].low,
        min_beam_width_mm=min(w for w, _ in beam),
        min_beam_passes_per_arm=min(n for _, n in beam),
        min_hook_overlap_each_side_mm=np.min(hook, axis=0).tolist(),
        min_hook_overlap_body_layers_mm=float(np.min(hook[1:-1])),
        **supported(layers),
    )


def tidy(value):
    if isinstance(value, dict):
        return {k: tidy(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [tidy(v) for v in value]
    if isinstance(value, (float, np.floating)):
        return round(float(value), 4)
    if isinstance(value, np.integer):
        return int(value)
    return value


def inspect(rows, start):
    p = {n: a for n, name, a in rows}
    g = list(sections(p[3], stem.ENTRY - stem.ANCHOR))
    r = list(sections(p[1], start - stem.ANCHOR, (-4, 4)))
    guide = dict(front=window(g, 3.0, 3.9), back=window(g, -4.0, -3.0), **supported(g))
    rail = dict(
        bore=window(r, -1.0, 1.0),
        wall_center_mm=profile(r, 0),
        min_wall_center_2mm_mm=min(profile(r, v) for v in np.linspace(-1.0, 1.0, 21)),
        **paired_fit(g, p[1]),
    )
    rail["local_layers"] = supported(r)
    report = {"guide": guide, "rail": rail, "bed": {}, "pins": {}}
    for n, name, paths in rows:
        report["bed"][name] = adhesion(paths)
        if n == 4:
            report["pins"][name] = pin_inspect(paths, g, r)
            print(name, tidy(report["pins"][name]), flush=True)
    report.update(ports=holes(g), wire=wire_tests(p[3]))
    return tidy(report)


def run(d):
    layout = json.loads((d / "layout.json").read_text())
    (rail,) = (
        part
        for group in layout["groups"]
        for part in group["parts"]
        if part["name"].startswith("01_")
    )
    loaded = sha256((d / "plate_1.gcode").read_bytes()).hexdigest()
    report = inspect(list(collect(d)), rail.get("station_start", -4.25))
    report.update(
        gcode_sha256=sha256((d / "plate_1.gcode").read_bytes()).hexdigest(),
        scope="Full-width commanded bead strips over each layer. The keyed pin bends in its print plane. This is a geometric test. It excludes friction, torque, shrinkage, sag, recovery force and long-term wear.",
    )
    assert report["gcode_sha256"] == loaded, "Slice changed mid-audit"
    return report


def verify(report):
    assert all(b["first_layer_islands"] == 1 for b in report["bed"].values())
    assert report["wire"]["wire_count"] == 4 and report["wire"]["inlet_poses"] == 47
    assert all(
        info["min_centered_horizontal_diameter_mm"] > wire.WIRE
        and info["min_same_layer_web_mm"] > 0.3
        for info in report["ports"].values()
    )
    assert not report["guide"]["isolated_islands"]
    assert not report["rail"]["local_layers"]["isolated_islands"]
    assert report["rail"]["min_wall_center_2mm_mm"] > 1.0
    for name, pin in report["pins"].items():
        assert pin["min_beam_passes_per_arm"] >= 2 and pin["min_beam_width_mm"] > 0.9, (
            name
        )
        assert not pin["isolated_islands"] and pin["min_squeezed_split_mm"] > 0.10, name
        assert (
            pin["min_pushed_y_clearance_mm"] > 0 and pin["nose_rest_clearance_mm"] > 0
        ), name
        assert pin["min_clearance_with_0p04_z_expansion_mm"] > 0, name
        assert (
            pin["worst_head_recess_over_float_mm"] > 0
            and pin["worst_tip_recess_over_float_mm"] > 0
        ), name
        assert min(pin["min_hook_overlap_each_side_mm"]) > 0.10, name
        assert (
            0.0 < pin["end_play_mm"] < 0.25
            and not pin["transition_collision_positions_mm"]
        ), name


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--output", type=Path)
    opts = ap.parse_args()
    result = run(opts.folder)
    verify(result)
    print(result, flush=True)
    if opts.output:
        opts.output.write_text(json.dumps(result, indent=2) + "\n")
