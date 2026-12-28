"""Study 07. Registered cap comparisons and projections of the assembled models.

Use python -m design.products.blockdiamond.isosceles.render from the checkout.
Only the two assembly GLBs and Study 06's open GLB provide the render meshes.
"""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np
import shapely as sh
from matplotlib.patches import Polygon

from .. import render as studio
from ..direct import render as direct
from ..sculpt import render as earlier

ROOT = studio.BASE / "isosceles"
PREVIOUS = studio.BASE / "sculpt" / "open.glb"
VIEWS = (
    "caps",
    "clearance",
    "marks",
    "guide",
    "compare",
    "motion",
    "detail",
    "hero",
    "crimps",
    "reveal",
)
TEAL = "#006e67"
INK, BLUE, SUB = earlier.INK, earlier.BLUE, earlier.SUB
plt = studio.plt


def camera(items, matrix, x=0.0, y=0.0):
    for part in items:
        part.shape.apply_transform(matrix)
    dz = 0.05 - direct.box(items)[0, 2]
    for part in items:
        part.shape.apply_translation((x, y, dz))


def section(part, depth):
    """Slice the mesh from its inner face, in the assembly XY coordinate frame."""
    z0, z1 = part.shape.bounds[:, 2]
    z = z0 + depth if part.number == 11 else z1 - depth
    wire = studio.tm.intersections.mesh_plane(part.shape, [0, 0, 1], [0, 0, z])
    for precision in (5, 4, 3):
        seg = np.round(wire[:, :, :2], precision)
        poly = sh.build_area(sh.multilinestrings(sh.linestrings(seg)))
        if poly.geom_type == "Polygon" and poly.is_valid and poly.area > 15:
            return poly.simplify(0.001)
    raise ValueError(f"Open outline in {part.name} at {z:.3f} mm")


def cap_data(items, number=11):
    part = next(p for p in items if p.number == number)
    fasteners = sorted(p.shape.bounds.mean(axis=0)[0] for p in items if p.number == 14)
    assert abs(sum(fasteners)) < 1.0e-4 and len(fasteners) == 2
    shape = section(part, 0.23)
    outline = sh.Polygon(shape.exterior)
    lo, tip, hi, top = outline.bounds
    pts = sh.get_coordinates(outline.exterior)
    x = pts[abs(pts[:, 1] - tip) < 0.0001, 0]
    center = (x.min() + x.max()) * 0.5
    mirror = sh.affinity.scale(outline, xfact=-1, origin=(0, 0))
    return outline, {
        "width": round(hi - lo, 4),
        "height": round(top - tip, 4),
        "tip_y": round(tip, 4),
        "lateral_clearance": round(
            float(
                min(abs(part.shape.bounds[:, 2]))
                - max(abs(direct.box([q for q in items if q.number == 3])[:, 2]))
            ),
            4,
        ),
        "tip_x": round(float(center), 4),
        "axle_centers": np.round(fasteners, 4).tolist(),
        "mirror_distance": round(sh.hausdorff_distance(outline, mirror), 5),
        "mirror_difference_mm2": round(outline.symmetric_difference(mirror).area, 5),
    }


def pair(args, mode):
    """Two models, one camera. The view down the axles has zero pitch and yaw."""
    width, yaw, pitch, field, top, bottom = {
        "compare": (1540, -53, 4, 166, 31, -178),
        "caps": (1740, 0, 0, 108, 24.7, -27.0),
    }[mode]
    groups = [
        studio.read_parts(path) for path in (args.before, args.source / "open.glb")
    ]
    measures = [earlier.measurements(items) for items in groups]
    guard = [cap_data(items)[1] for items in groups]
    if mode == "caps":
        bottom = min(bottom, guard[1]["tip_y"] - 3.7)
    width = args.width or width
    matrix = studio.rotate(pitch, 0) @ studio.rotate(yaw, 1)
    refs = []
    axes = []
    allparts = []
    for sign, items, path in zip(
        (-1, 1), groups, (args.before, args.source / "open.glb"), strict=True
    ):
        refs.append(earlier.source_record(path, items))
        xy = (sign * field / 4, -(top + bottom) / 2)
        axes.append(xy)
        camera(items, matrix, *xy)
        low, high = direct.box(items)
        assert high[0] - xy[0] < field / 4 and low[0] - xy[0] > -field / 4
        if mode == "compare":
            assert low[1] > -(top - bottom) / 2 and high[1] < (top - bottom) / 2
        allparts.extend(items)
    return allparts, {
        "width_px": width,
        "height_px": round(width * (top - bottom) / field),
        "sources": refs,
        "measurements_mm": measures,
        "guard_section_mm": guard,
        "spp": args.spp,
        "axle_xy_mm": axes,
        "field_mm": field,
        "rotation_degrees": [[0, pitch, yaw]] * 2,
    }


def marks(args, mode):
    """Match front and rear views even if the reverse is entirely unmarked."""
    paths = [args.before, args.source / "open.glb", args.source / "open.glb"]
    width = (args.width or 1860) // 3
    field = 43.0 if mode == "marks" else 35.2
    canvas = []
    meta = {
        "sources": [],
        "width_px": width * 3,
        "height_px": round(width * 0.82),
        "spp": args.spp,
        "panel_field_mm": field,
        "panels": [],
    }
    for ix, (path, yaw) in enumerate(zip(paths, (90, 90, -90), strict=True)):
        items = studio.read_parts(path)
        if ix < 2:
            meta["sources"].append(earlier.source_record(path, items))
        ref = next(p for p in items if p.number == 2)
        origin = ref.shape.bounds[1, 1] - 17.4 if mode == "marks" else -31.4
        ink = [
            p.label
            for p in items
            if p.number == 18
            and abs(p.shape.bounds.mean(axis=0)[1] - origin) < 12.0
            and p.shape.bounds.mean(axis=0)[0] * yaw < 0
        ]
        meta["panels"].append(
            {"yaw": yaw, "y_mm": round(float(origin), 4), "paint": ink}
        )
        camera(items, studio.rotate(yaw, 1), 0, -origin)
        canvas.append(
            earlier.rendered(
                items, {**meta, "width_px": width, "field_mm": field}, "markings"
            )
        )
    return np.concatenate(canvas, axis=1), meta


def close(args):
    """A three-quarter view of both the guard and the uninterrupted cable path."""
    path = args.source / "open.glb"
    items = studio.read_parts(path)
    angles = [-26, 12, -31]
    matrix = (
        studio.rotate(angles[0], 2)
        @ studio.rotate(angles[1], 0)
        @ studio.rotate(angles[2], 1)
    )
    xy = -(matrix @ np.array([0.0, -12, 0, 1]))[:2]
    camera(items, matrix, *xy)
    w = args.width or 1370
    return items, {
        "width_px": w,
        "height_px": round(w * 0.78),
        "field_mm": 111.0,
        "spp": args.spp,
        "axle_xy_mm": [xy.tolist()],
        "rotation_degrees": [angles],
        "sources": [earlier.source_record(path, items)],
    }


def motion(args, rgb, parts, meta):
    """Keep both leaders below the new guard tips and on the exposed guide walls."""
    width = meta["field_mm"]
    height = rgb.shape[0] * width / rgb.shape[1]
    axles = np.asarray(meta["axle_xy_mm"])
    assert np.isclose(axles[1, 1], axles[0, 1])
    open_y = (
        axles[0, 1]
        + meta["center_stations_mm"][0]["guard"]
        - meta["center_stations_mm"][0]["guard_length"]
    )
    closed_y = open_y - meta["motion_mm"]["trigger"]
    guide_parts = sorted(
        [p for p in parts if p.number == 3], key=lambda p: p.shape.centroid[0]
    )
    assert len(guide_parts) == 2
    guide_y = guide_parts[0].shape.bounds[:, 1].mean()
    dpi = rgb.shape[1] / 10.2
    # Determine near edges at the leader elevation. The 06 and 07 caps are
    # longer than the arm-shaped covers, so the top rim is partly hidden.
    walls = []
    for sign, g in zip((-1, 1), guide_parts, strict=True):
        seg = studio.tm.intersections.mesh_plane(g.shape, [0, 1, 0], [0, guide_y, 0])
        walls.append(float((np.max if sign < 0 else np.min)(seg[:, :, 0])))
    meta["guide_leaders_mm"] = {
        "station": round(float(axles[0, 1] - guide_y), 4),
        "near_walls": walls,
    }
    for trace, name in ((False, "motion.png"), (True, "path-motion.png")):
        header = 12.6
        fig = plt.figure(figsize=(10.2, 10.2 * (height + header) / width), dpi=dpi)
        axis = fig.add_axes(
            (0, 0, 1, 1),
            xlim=(-width / 2, width / 2),
            ylim=(-height / 2, height / 2 + header),
        )
        axis.set_axis_off()
        axis.imshow(
            rgb,
            extent=(-width / 2, width / 2, -height / 2, height / 2),
            interpolation="none",
            alpha=0.29 if trace else 1.0,
        )

        def tx(x, y, text, sz, c, bold=True, axis=axis):
            axis.text(
                x,
                y,
                text,
                ha="center",
                va="center",
                color=c,
                weight="bold" if bold else "normal",
                fontsize=sz,
            )

        if trace:
            wires = sorted(
                [direct.mids(p) for p in parts if direct.is_lead(p)],
                key=lambda p: p[0, 0],
            )
            assert len(wires) == 8
            records = []
            for q, color in zip(wires, direct.ROUTES * 2, strict=True):
                records.append(
                    {
                        "color": color,
                        "stations": len(q),
                        "path_length_mm": round(
                            float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum()), 4
                        ),
                    }
                )
                for col, extra in [("white", 0.90), (color, 0)]:
                    axis.plot(
                        *q[:, :2].T,
                        c=col,
                        lw=72 * 10.2 * 0.61 / width + extra,
                        solid_joinstyle="round",
                        solid_capstyle="round",
                    )
            assert all(
                abs(a["path_length_mm"] - b["path_length_mm"]) < 0.001
                for a, b in zip(records[:4], records[4:], strict=True)
            )
            meta["projected_leads"] = records
        for i, x in enumerate(axles[:, 0]):
            tx(
                x,
                height / 2 + 0.68 * header,
                ("Released", "Pulled")[i],
                15,
                INK if not i else BLUE,
            )
            length = meta["center_stations_mm"][i]["guard_length"]
            subtitle = (
                ("Four direct cables", "Two crimps under the trigger")[i]
                if trace
                else f"{length:.2f} mm between spiral seats"
            )
            tx(x, height / 2 + 0.28 * header, subtitle, 10.6, SUB, False)
            direction = -1 if not i else 1
            anchor = walls[i] - direction * 0.6
            axis.plot(
                [anchor, direction * 10.2],
                [guide_y] * 2,
                color=TEAL,
                lw=1,
                ls=(0, (2.4, 2.6)),
            )
            axis.plot(anchor, guide_y, "o", ms=3, color=TEAL)
            y = (open_y, closed_y)[i]
            axis.plot(
                [x - direction * 10.5, direction * 2.1],
                [y] * 2,
                color=BLUE,
                lw=0.8,
                ls=(0, (2.4, 2.6)),
            )
            axis.plot([-2.1, 2.1], [y] * 2, color=BLUE, lw=1)
        axis.plot(
            [0, 0],
            [height / 2 + header * 0.2, height / 2 + header * 0.8],
            c="#c0ced9",
            lw=0.8,
        )
        axis.plot([-width / 2, width / 2], [height / 2] * 2, c="#c0ced9", lw=0.8)
        tx(0, guide_y, "Fixed guide", 11.1, TEAL)
        axis.annotate(
            "",
            (0, closed_y),
            (0, open_y),
            arrowprops={
                "arrowstyle": "<->",
                "lw": 1.35,
                "color": BLUE,
                "shrinkA": 1.2,
                "shrinkB": 1.2,
            },
        )
        tx(0, open_y + 7.4, "Trigger travel", 10.4, SUB, False)
        tx(0, open_y + 3.8, f"{meta['motion_mm']['trigger']:.2f} mm", 12.1, BLUE)
        fig.savefig(args.output / name, dpi=dpi, facecolor="white")
        plt.close(fig)


def clearance(args):
    """Two orthogonal views, at the same scale, show the space between the three parts."""
    source = args.source / "open.glb"
    w = args.width or 1560
    field = 124.0
    upper, lower = 7.25, -41.0
    h = round(w * (upper - lower) / field)
    copies = []
    shifts = []
    for sign, yaw in [(-1, 0), (1, -90)]:
        items = studio.read_parts(source)
        dx, dy = sign * field / 4, -(upper + lower) / 2
        camera(items, studio.rotate(yaw, 1), dx, dy)
        copies.extend(items)
        shifts.append((dx, dy))
    guide = next(p for p in items if p.number == 3)
    caps = sorted(
        [p for p in items if p.number in (11, 12)],
        key=lambda x: x.shape.bounds.mean(axis=0)[0],
    )
    left, right = caps
    gap0 = guide.shape.bounds[0, 0] - left.shape.bounds[1, 0]
    gap1 = right.shape.bounds[0, 0] - guide.shape.bounds[1, 0]
    assert abs(gap0 - gap1) < 0.001 and gap0 > 0
    tip = left.shape.bounds[0, 1] - dy
    rim = guide.shape.bounds[1, 1] - dy
    o = rim - tip
    meta = {
        "sources": [earlier.source_record(source, items)],
        "field_mm": field,
        "width_px": w,
        "height_px": h,
        "axle_xy_mm": shifts,
        "spp": min(args.spp, 64),
        "rotation_degrees": [[0, 0, 0], [0, 0, -90]],
        "side_overlap_mm": round(float(o), 4),
        "gap_along_axles_mm": [round(float(gap0), 4), round(float(gap1), 4)],
    }
    rgb = earlier.rendered(copies, meta, "markings")
    studio.mi.Bitmap(np.ascontiguousarray(rgb)).write(
        str(args.output / "clearance.jpg"), quality=96
    )
    (args.output / "clearance.json").write_text(json.dumps(meta, indent=2) + "\n")
    height = upper - lower + 20.0
    fig = plt.figure(figsize=(10.2, 10.2 * height / field))
    ax = fig.add_axes(
        (0, 0, 1, 1), xlim=(-field / 2, field / 2), ylim=(lower - 9, upper + 11)
    )
    ax.set_axis_off()
    ax.imshow(
        rgb,
        extent=(-field / 2, field / 2, lower, upper),
        interpolation="none",
        aspect="auto",
    )

    def label(x, y, t, c, size=12, strong=True):
        ax.text(
            x,
            y,
            t,
            ha="center",
            va="center",
            fontsize=size,
            weight="bold" if strong else "normal",
            color=c,
        )

    label(-dx, upper + 5.7, "Side    /    Along the axles", INK, 14)
    label(dx, upper + 5.7, "Front    /    Across the guide", BLUE, 14)
    label(
        -dx,
        lower - 4.45,
        f"The tip projects {o:.2f} mm below the guide rim.",
        SUB,
        10.6,
        False,
    )
    label(
        dx,
        lower - 4.45,
        f"The guide clears each guard by {gap0:.2f} mm.",
        TEAL,
        10.6,
        True,
    )
    for start, end in [
        (left.shape.bounds[1, 0], guide.shape.bounds[0, 0]),
        (guide.shape.bounds[1, 0], right.shape.bounds[0, 0]),
    ]:
        y = tip - 4.3
        for x in [start, end]:
            ax.plot([x, x], [rim - 0.50, y - 1.0], ls=(0, (2, 2)), lw=0.85, color=TEAL)
        ax.annotate(
            "",
            (end, y),
            (start, y),
            arrowprops={
                "arrowstyle": "<->",
                "shrinkA": 0,
                "shrinkB": 0,
                "mutation_scale": 10,
                "color": TEAL,
                "lw": 1.1,
            },
        )
        label((start + end) * 0.5, y - 3.0, f"{end - start:.2f}", TEAL, 9.3)
    ax.plot([0, 0], [lower, upper], lw=2.05, color="white")
    for fmt in ["pdf", "png"]:
        fig.savefig(args.output / ("clearance." + fmt), dpi=180, facecolor="white")
    plt.close(fig)


def make(args, mode):
    if mode == "clearance":
        return clearance(args)
    t = monotonic()
    output = args.output / mode
    if mode in ("marks", "guide"):
        rgb, meta = marks(args, mode)
    else:
        if mode in ("compare", "caps"):
            parts, meta = pair(args, mode)
        elif mode == "hero":
            parts, meta = earlier.hero(args)
        elif mode == "detail":
            parts, meta = close(args)
        else:
            parts, meta = direct.layout(args, mode)
        light = "markings" if mode in ("caps", "detail", "crimps") else mode
        rgb = earlier.rendered(parts, meta, light)
    studio.mi.Bitmap(np.ascontiguousarray(rgb)).write(
        str(output.with_suffix(".jpg")), quality=96
    )
    png = output.with_suffix(".png")
    if mode == "caps":
        a, b = meta["guard_section_mm"]
        earlier.panel_strip(
            png,
            rgb,
            ("06    /    Offset tip", "07    /    Centered tip"),
            [
                f"{abs(a['tip_x']):.2f} mm horizontal offset",
                f"{abs(b['tip_x']):.2f} mm horizontal offset",
            ],
        )
    elif mode == "compare":
        earlier.panel_strip(
            png, rgb, ("06    /    Earlier B4", "07    /    Revised B4")
        )
    elif mode in ("marks", "guide"):
        earlier.panel_strip(
            png, rgb, ("06    /    Back", "07    /    Back", "07    /    Front")
        )
    elif mode == "motion":
        a, b = meta["center_stations_mm"]
        meta["motion_mm"]["guard_length"] = round(
            b["guard_length"] - a["guard_length"], 4
        )
        assert max(abs(meta["motion_mm"][key]) for key in ("nose", "guard")) < 1.0e-4
        assert (
            abs(meta["motion_mm"]["guard_length"] - meta["motion_mm"]["trigger"])
            < 1.0e-3
        )
        motion(args, plt.imread(output.with_suffix(".jpg")), parts, meta)
    elif mode == "reveal":
        earlier.annotate(png, rgb, ("Spiral in place", "Spiral removed"))
    output.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print(
        mode, meta["width_px"], meta["height_px"], round(monotonic() - t, 2), flush=True
    )


def fine_shape(items, number):
    """Use the actual inside face to locate the tip, sides and fastener holes."""
    part = next(p for p in items if p.number == number)
    a = section(part, 0.23)
    b = section(part, np.ptp(part.shape.bounds[:, 2]) - 0.30)
    return a, b


def guard_measurements(args):
    """Fit the two long straight sides of the new cap directly to its CAD section."""
    items = studio.read_parts(args.source / "open.glb")
    raw, body = fine_shape(items, 11)
    _shell, mm = cap_data(items)
    _, rear = cap_data(items, 12)
    assert mm["mirror_distance"] < 0.003 and rear["mirror_distance"] < 0.003, (mm, rear)
    assert abs(mm["tip_x"]) < 0.001 and abs(rear["tip_x"]) < 0.001
    xy = np.asarray(raw.simplify(0.002).exterior.coords)
    dx, dy = np.diff(xy, axis=0).T
    xs = (xy[:-1, 0] + xy[1:, 0]) / 2
    ys = (xy[:-1, 1] + xy[1:, 1]) / 2
    sides = []
    for sign in [-1, 1]:
        mask = (xs * sign > 0) & (np.abs(dx) > 2) & (np.abs(dy) > 3) & (ys < -4)
        assert mask.any()
        i = np.argmax(mask * np.hypot(dx, dy))
        left, right = xy[i], xy[i + 1]
        if left[1] < right[1]:
            left, right = right, left
        sides.append([left, right])
    sides = np.array(sides)
    length = np.linalg.norm(sides[:, 0] - sides[:, 1], axis=1)
    assert (
        np.ptp(length) < 0.005 and abs(sides[0] + sides[1] * [1, -1]).max() < 0.005
    ), sides
    vector = sides[:, 1] - sides[:, 0]
    slopes = vector[:, 1] / vector[:, 0]
    intercepts = sides[:, 1, 1] - sides[:, 1, 0] * slopes
    tip = float(intercepts.mean())
    assert np.ptp(intercepts) < 0.003, intercepts
    ridge = (
        (np.abs(dy) < 0.002)
        & (np.abs(dx) > 0.5)
        & (ys < -0.15)
        & (ys > tip + 3)
        & (np.abs(xs) > 4)
    )
    assert ridge.any(), xy
    base = float(ys[np.argmax(ridge * np.abs(dx))])
    half = (base - tip) / abs(slopes).mean()
    corner = np.array([[-half, base], [0, tip], [half, base]])
    legs = np.linalg.norm(np.diff(corner, axis=0), axis=1)
    mm.update(
        {
            "base_y": round(float(base), 4),
            "virtual_corners": corner.round(4).tolist(),
            "side_tangencies": sides.round(4).tolist(),
            "straight_section_lengths": length.round(4).tolist(),
            "corner_to_corner_legs": legs.round(4).tolist(),
            "triangle_height": round(float(base - tip), 4),
            "triangle_base": round(float(2 * half), 4),
            "rear_mirror_distance": rear["mirror_distance"],
        }
    )
    return raw, body, mm


def geometry(args):
    """Dimension the underlying triangle and mark both equal edges on the cap."""
    part, hub, g = guard_measurements(args)
    vertices = np.array(g["virtual_corners"])
    sides = np.array(g["side_tangencies"])
    _x0, y0, x1, y1 = part.bounds
    w = g["triangle_base"]
    span = g["triangle_height"]
    fig = plt.figure(figsize=(9.6, 5.05), facecolor="#f6f9fb")
    ax = fig.add_axes((0.022, 0.04, 0.58, 0.92), aspect="equal")
    ax.set_axis_off()
    top = y1 + 7.6
    floor = min(y0, vertices[1, 1]) - 2.9
    extent = max(x1 + 6, w / 2 + 5, (top - floor) * 0.58)
    ax.set_xlim(-extent, extent)
    ax.set_ylim(floor, top)

    def line(x, y, u, v, color=SUB, lw=0.9, ls="-", z=6):
        ax.plot(
            [x, u], [y, v], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="round"
        )

    def fill(shape, c):
        ax.add_patch(Polygon(np.array(shape.exterior.coords), fc=c, ec="none"))

    fill(part, "#2a4966")
    fill(hub, "#142d45")
    for hole in hub.interiors:
        ax.add_patch(
            Polygon(np.asarray(hole.coords), fc="#f6f9fb", ec="#93adbf", lw=0.65)
        )
    for x in g["axle_centers"]:
        line(x - 1.0, 0, x + 1.0, 0, lw=0.7)
        line(x, -1.0, x, 1.0, lw=0.7)
    # Ticks use the actual straight spans. The reference corners lie on
    # the extensions of those sides when a small print radius is present.
    d = top - 3.05
    for x in [-w / 2, w / 2]:
        line(x, g["base_y"], x, d + 1, "#99aeba", 0.8)
    for sign in [-1, 1]:
        ax.annotate(
            "",
            (sign * w / 2, d),
            (sign * 5.7, d),
            arrowprops={
                "color": BLUE,
                "arrowstyle": "-|>",
                "lw": 0.95,
                "shrinkA": 0,
                "shrinkB": 0,
            },
        )
    ax.text(
        0,
        d,
        f"{w:.2f} mm",
        color=BLUE,
        ha="center",
        va="center",
        fontsize=11.3,
        weight="bold",
    )
    ax.plot(vertices[:, 0], vertices[:, 1], color="#34bda8", lw=1.48, zorder=7)
    line(-w / 2, g["base_y"], w / 2, g["base_y"], "#34bda8", 1.16, (0, (3, 3)))
    line(0, y1 + 0.65, 0, floor + 0.7, "#159480", 1, (0, (4, 2)))
    line(0, y1, 0, y0, "#e2f9f4", 1, (0, (4, 2)), 8)
    ax.scatter([0], [vertices[1, 1]], s=35, zorder=11, fc=TEAL, ec="white", lw=0.80)
    for sign, segment in zip((-1, 1), sides, strict=True):
        mid = segment.mean(axis=0)
        unit = (segment[1] - segment[0]) / np.linalg.norm(segment[1] - segment[0])
        outward = sign * np.array([-unit[1], unit[0]])
        p, q = mid - 0.93 * outward, mid + 0.93 * outward
        line(*p, *q, "#007462", 2.15, "-", 9)
        p = mid + 3.45 * outward
        theta = np.rad2deg(np.arctan2(outward[0], -outward[1]))
        ax.text(
            *p,
            f"{g['corner_to_corner_legs'][0]:.2f} mm",
            fontsize=10.8,
            weight="bold",
            color=TEAL,
            ha="center",
            va="center",
            rotation=theta,
        )
    fig.text(0.616, 0.862, "07   /   AXLE GUARDS", color=BLUE, size=10.5, weight="bold")
    fig.text(0.616, 0.769, "Two equal sides", color=INK, size=19.0, weight="bold")
    for row, (n, v) in enumerate(
        (
            ("Base width", w),
            ("Triangle height", span),
            ("Axle spacing", np.ptp(g["axle_centers"])),
            ("Tip offset", abs(g["tip_x"])),
        )
    ):
        y = 0.639 - row * 0.09
        fig.text(0.616, y, n, color=SUB, size=11.2)
        fig.text(
            0.951, y, f"{v:.2f} mm", color=INK, weight="bold", size=11.2, ha="right"
        )
    fig.text(
        0.616, 0.231, "The dashed line bisects the axle pair.", color=SUB, size=10.2
    )
    fig.text(
        0.616, 0.166, "Dimensions refer to the corners before", color=SUB, size=10.2
    )
    fig.text(0.616, 0.116, "the small edge radii are applied.", color=SUB, size=10.2)
    for fmt in ("pdf", "png"):
        fig.savefig(args.output / ("geometry." + fmt), dpi=195)
    plt.close(fig)
    record = {
        "sources": [
            earlier.source_record(
                args.source / "open.glb", studio.read_parts(args.source / "open.glb")
            )
        ],
        "section_depth_mm": 0.23,
        "shape_mm": g,
    }
    (args.output / "geometry.json").write_text(json.dumps(record, indent=2) + "\n")
    return g


def sheet(args):
    art = args.output
    dims = geometry(args)
    refs = {
        f"{p.parent.name}/{p.name}": p
        for p in (args.before, args.source / "open.glb", args.source / "closed.glb")
    }
    photos = {}
    records = {}
    for name in ["caps", "marks", "compare", "motion", "geometry"]:
        rec = json.loads((art / (name + ".json")).read_text())
        for ref in rec["sources"]:
            assert (
                sha256(refs[ref["file"]].read_bytes()).hexdigest() == ref["sha256"]
            ), name
        records[name] = rec
        photos[name] = plt.imread(
            art / (name + (".png" if name == "geometry" else ".jpg"))
        )
    assert records["compare"]["measurements_mm"] == records["caps"]["measurements_mm"]
    old, now = records["compare"]["measurements_mm"]
    for key in (
        "guide_face_to_seat",
        "guide_width",
        "spiral_length",
        "spiral_diameter",
    ):
        assert old[key] == now[key], key
    old_tip = records["caps"]["guard_section_mm"][0]["tip_x"]
    real_w = dims["width"]
    h = -dims["tip_y"]
    studio.mpl.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 210), ylim=(297, 0))
    ax.set_axis_off()

    def put(x, y, t, sz=8.7, c=INK, b=False, align="left"):
        ax.text(
            x,
            y,
            t,
            fontsize=sz,
            color=c,
            weight="bold" if b else "normal",
            ha=align,
            va="center",
        )

    def hr(y):
        ax.plot([13, 197], [y, y], lw=0.66, color="#a8bfce")

    def photo(name, x, y, w, h):
        img = photos[name]
        ratio = img.shape[0] / img.shape[1]
        dx = min(w, h / ratio)
        dy = dx * ratio
        px = x + (w - dx) / 2
        py = y + (h - dy) / 2
        ax.imshow(img, extent=(px, px + dx, py + dy, py), aspect="auto")
        return px, dx, py, dy

    put(13, 10.7, "BLOCKDIAMOND    /    B4    /    BLUE .3", 9, BLUE, True)
    put(197, 10.7, "STUDY  07", 9, INK, True, "right")
    hr(15.7)
    put(12.8, 25.7, "Two equal sides and a centered tip", 18, INK, True)
    put(
        13,
        35,
        "Both end caps use the same isosceles profile. The view along the axles shows the change at one scale.",
        9.15,
        SUB,
    )
    x, w, _y, _ht = photo("caps", 13, 48, 184, 87.7)
    put(x + w / 4, 43, "06    /    Offset tip", 10.4, INK, True, "center")
    put(x + 3 * w / 4, 43, "07    /    Centered tip", 10.4, BLUE, True, "center")
    put(
        x + w / 4,
        140.4,
        f"{abs(old_tip):.2f} mm left of the centerline",
        8.6,
        SUB,
        False,
        "center",
    )
    put(
        x + 3 * w / 4,
        140.4,
        "Directly below the axle midpoint",
        8.6,
        TEAL,
        True,
        "center",
    )
    hr(146.5)
    put(13, 154.7, "Cap geometry", 11.2, INK, True)
    photo("geometry", 13, 160, 113, 59.5)
    put(132, 165, "Rounded outline", 9.8, BLUE, True)
    for j, t in enumerate(
        (
            f"The finished profile is {real_w:.2f} mm wide.",
            f"The tip sits {h:.2f} mm below the axles.",
            "It overlaps the guide in this view.",
            "Along the axles the gap is at least",
            f"{dims['lateral_clearance']:.2f} mm on each side.",
        )
    ):
        put(132, 173 + j * 5.2, t, 8.5, SUB)
    put(132, 202, "Unchanged", 9.5, BLUE, True)
    put(
        132,
        209,
        f"{now['guide_face_to_seat']:.1f} mm guide from rim to seat.",
        8.5,
        SUB,
    )
    put(132, 214.3, f"{now['spiral_length']:.1f} mm spiral at rest.", 8.5, SUB)
    hr(223.3)
    put(13, 231.0, "Thumb rest", 10.8, INK, True)
    put(
        197,
        231.0,
        "The rear diamond replaces B4. White paint is optional.",
        8.2,
        SUB,
        False,
        "right",
    )
    x, w, _, _ = photo("marks", 13, 236, 184, 41.0)
    for j, t in enumerate(("06   /   Back", "07   /   Back", "07   /   Front")):
        put(x + (j + 0.5) * w / 3, 281.2, t, 8.7, BLUE if j else INK, True, "center")
    hr(286.1)
    put(
        13,
        291.2,
        "CAD projections. Confirm the fit and return on the first print.",
        7.65,
        SUB,
    )
    put(197, 291.2, "Souvenir only. Never for climbing.", 7.65, INK, True, "right")
    fig.savefig(
        art / "study.pdf",
        dpi=250,
        metadata={"Title": "BlockDiamond B4 · Study 07 · Centered axle guards"},
    )
    fig.savefig(art / "study.png", dpi=184)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("modes", nargs="*", default=list(VIEWS))
    p.add_argument("--source", type=Path, default=ROOT)
    p.add_argument("--before", type=Path, default=PREVIOUS)
    p.add_argument("--output", type=Path, default=ROOT / "art")
    p.add_argument("--width", type=int)
    p.add_argument("--spp", type=int, default=100)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--sheet-only", action="store_true")
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    studio.dr.set_thread_count(args.threads)
    if not args.sheet_only:
        for mode in args.modes:
            if mode not in VIEWS:
                p.error(mode)
            make(args, mode)
    if args.sheet_only or {"caps", "marks", "compare", "motion"} <= set(args.modes):
        sheet(args)


if __name__ == "__main__":
    main()
