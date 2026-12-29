"""Full-scale head, trigger and four direct cable gauges on two A4 pages.

Run python -m design.products.blockdiamond.compact.alignment from the checkout.
Coordinates in mm. Part numbers are independent of the print plate numbers.
"""

import json
from io import BytesIO
from itertools import combinations

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from shapely import affinity

from design.components.hardware import wire

from .. import assembly
from .. import model as m
from ..fit import cam as stem
from ..fit import cover
from ..fit.alignment import project
from ..rings.alignment import (
    BG,
    BLUE,
    GRAY,
    INK,
    PALE,
    RUST,
    SUB,
    TEAL,
    Page,
)
from . import cam, stack


def marks(spec, side, sign):
    """A and B pass through one upper tube. C meets a second lead under the bar."""
    pts, (upper, axis) = cam.lead(spec, 0, side, sign)
    low = np.array([0.0, -stem.SPLICE, side * stem.SPLICE_Z])
    assert pts.shape[1] == 3 and len(pts) > 67
    station = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]

    def at(i, center, normal):
        # Interpolate at the tube midplane, allowing the two strands to lie
        # on opposite sides of its axis. All three crossings are straight.
        d = pts[i + 1] - pts[i]
        t = np.dot(center - pts[i], normal) / np.dot(d, normal)
        assert 0 < t < 1
        assert np.isclose(np.linalg.norm(pts[i] + t * d - center), wire.STRANDS / 2)
        return station[i] + t * np.linalg.norm(d)

    positions = np.array(
        [
            at(0, upper, axis),
            at(65, upper, axis),
            at(len(pts) - 2, low, [1.0, 0.0, 0.0]),
        ]
    )
    length = station[-1]
    assert np.isclose(positions[0], 2.0) and np.isclose(length - positions[2], 2.0)
    assert length < cam.CABLE and np.all(np.diff(positions) > 0)
    return positions + (cam.CABLE - length) / 2, float(length)


def sheet(spec, number, title):
    page = Page(f"0{number} / 02", title)
    page.ax.texts[0].set_text(
        f"BLOCKDIAMOND  /  B4    •    STUDY 11    /    {spec.label.upper()} {spec.size}"
    )
    page.ax.texts[0].set_color(spec.color)
    return page


def draw_lobe(p, spec, x, y, hand, edge, fill, order):
    """The hand multiplier includes the sign flip for a view from the nut end."""
    contour = affinity.scale(cam.outline(spec), xfact=hand, yfact=1, origin=(0, 0))
    p.contour(contour, x, y, edge, fill, order, 0.58)
    for i in (-1, 1):
        # The two strands hug the inside of their bores as they turn.
        origin = cam.eye(spec, 0.0)
        direction = i * cam.axis(spec, 0.0)
        port = origin + wire.PAIR * direction
        core = origin + wire.ARCH * direction
        p.circle(x + hand * port[0], y - port[1], wire.PORT / 2, "white", INK, 0.50, 18)
        p.circle(x + hand * core[0], y - core[1], wire.WIRE / 2, INK, INK, 0.2, 19)
    sx, sy = cam.stud(spec, 0.0)
    p.circle(x + hand * sx, y - sy, cam.LIP_D / 2, PALE, RUST, 0.65, 18)
    p.circle(x + hand * sx, y - sy, cam.STUD_D / 2, "none", RUST, 0.4, 19)


def head_view(p, spec, x, y, side):
    project(
        p, cam.bridge().trim_by_plane((0, 1, 0), -stem.BASE - 3.5), x, y, side, BG, 1
    )
    project(p, stem.guide(), x, y, side, "#DDEBFA", 2)
    project(p, stem.upper_pin(), x, y, side, "#a8b8c5", 3)
    helix = cover.sleeve(stem.GUARD).rotate((-90, 0, 0)).translate((0, -stem.BAR, 0))
    project(p, helix.trim_by_plane((0, 0, side), 0.0), x, y, side, "#E1E6ED", 3)
    project(p, stem.trigger(), x, y, side, "#DFE6EC", 4)
    project(p, cam.splice(spec, 0, side), x, y, side, PALE, 5)
    for sign, name, edge, fill in [
        (-1, "Inner", BLUE, "#DCE9F9"),
        (1, "Outer", TEAL, "#E0F2EB"),
    ]:
        path, upper = cam.lead(spec, 0, side, sign)
        p.paths(path[:, :2] * [side, -1] + [x, y], edge, wire.WIRE * 72 / 25.4, 6)
        draw_lobe(p, spec, x, y, side * sign, edge, fill, 8 + sign)
        project(p, assembly.crimp(*upper), x, y, side, PALE, 12)
        p.text(x + side * sign * 17, y - 21.3, name, 8.3, edge, True, "center")
    ring = cam.ring_path(spec, 0, side, 1)[:, :2] * [side, -1] + [x, y]
    p.paths(ring, RUST, cam.RING_D * 72 / 25.4, 16)
    for s in m.SIDES:
        xx = x + s * stack.HALF
        p.circle(xx, y, stack.AXLE_R, "white", INK, 0.5, 19)
        for dx, dy in [(3.6, 0), (0, 3.6)]:
            p.ax.plot(
                [xx - dx, xx + dx], [y - dy, y + dy], color=INK, lw=0.44, zorder=21
            )
    for a, b in [(-29, -11), (11, 29)]:
        p.line(x + a, y, x + b, y, GRAY, 0.45, True)
    for station, start in [(stem.ENTRY, 6.1), (stem.TOP, 6.1), (stem.BAR, 6.1)]:
        p.line(x + start, y + station, x + 26, y + station, GRAY, 0.45)
    p.dim(x + 26, y, y + stem.ENTRY, f"{stem.ENTRY:.2f}")
    p.dim(x + 26, y + stem.TOP, y + stem.BAR, f"{stem.GUARD:.2f}")
    for a, b, name in [
        (stem.ENTRY, stem.TOP, "03  Guide"),
        (stem.TOP, stem.BAR, "13  Spiral"),
        (stem.BAR, stem.BASE, "05  Trigger"),
    ]:
        p.text(x - 15, y + (a + b) / 2, name, 8, SUB, False, "right")
    p.line(x + 9, y + stem.BASE, x + 34, y + stem.BASE, GRAY, 0.55)
    p.text(
        x + 22, y + stem.BASE - 3.5, f"{stem.BASE:.2f} base", 7.9, INK, True, "center"
    )


def open_sheet(spec):
    p = sheet(spec, 1, "Set the open position")
    p.text(12, 47, "A    Sight along the axles, stem down", 11.7, INK, True)
    p.text(
        198,
        47,
        f"{2 * cam.outline(spec).bounds[2]:.2f} span    /    {2 * stack.HALF:.2f} pitch",
        8.3,
        SUB,
        True,
        "right",
    )
    p.line(105, 53, 105, 170)
    for side, x, title in [
        (1, 58, "Screw heads   ·   Cap 11   ·   Two 06"),
        (-1, 152, "Hex nuts   ·   Cap 12   ·   Two 07"),
    ]:
        p.text(x, 55, title, 9.1, INK, True, "center")
        head_view(p, spec, x, 85.5, side)
    p.text(
        12,
        175,
        "Center the two axles on the crosses. Rest all four lobes on their open stops before setting cable tension.",
        8.7,
        INK,
        True,
    )
    p.text(
        12,
        181,
        f"Pin the guide at {stem.ANCHOR:.2f} mm. Its upper face is at {stem.ENTRY:.2f} mm. Set the base of trigger 05 at {stem.BASE:.2f} mm.",
        8.55,
        SUB,
    )
    p.text(
        12,
        187,
        f"Caps hidden. Brown shows the outer O-rings. Gold marks six crimps. The spiral seats are {stem.GUARD:.2f} mm apart.",
        8.45,
        SUB,
    )
    p.rule(192)
    p.text(12, 199, "B    Sort the loose lobes with their studs up", 11.5, INK, True)
    for x, label, sign in [(33, "07  ·  Left", -1), (68, "06  ·  Right", 1)]:
        p.text(x, 206, label, 8.7, BLUE, True, "center")
        draw_lobe(p, spec, x - sign * 3, 228.5, sign, INK, BG, 4)
    p.text(104, 208, "Use two matching lobes on each side", 9.0, INK, True)
    for i, line in enumerate(
        [
            "Use two 06 lobes on the screw side and two 07",
            "lobes on the nut side. Flip the inner lobe over.",
            "Inner stud → bridge.   Outer stud → cap.",
            "Seat each O-ring around its stud and the grooved",
            "bushing on the other axle. Leave the wire gap clear.",
        ]
    ):
        p.text(104, 215 + 6.1 * i, line, 8.55, TEAL if i == 2 else INK, i == 2)
    p.rule(247)
    p.text(12, 254, "C    Stack each side from the bridge out", 11.5, INK, True)
    p.text(
        12,
        262,
        "08 inner bushings → inner lobe → 09 spacers → outer lobe → 10 outer bushings → cap 11 or 12.",
        8.8,
        INK,
        True,
    )
    p.text(
        12,
        269,
        "Use short caps with 1½ in screws or long caps with 2 in screws. Guide and thumb pins use part 04.",
        8.55,
        SUB,
    )
    return p


def underside(p, spec, x, y):
    # Viewed from the thumb towards the head. Cap 11 is at the top of the page.
    project(p, stem.trigger().rotate((-90, 0, 0)), x, y, 1, BG, 2)
    for side, cap in [(1, 11), (-1, 12)]:
        y0 = y - side * stem.SPLICE_Z
        project(p, cam.splice(spec, 0, side).rotate((-90, 0, 0)), x, y, 1, PALE, 4)
        for sign, hue in [(-1, BLUE), (1, TEAL)]:
            path, _ = cam.lead(spec, 0, side, sign)
            end = path[-19:, [0, 2]] * [1, -1] + [x, y]
            p.paths(end, hue, wire.WIRE * 72 / 25.4, 8)
            p.circle(*end[0], 0.63, "none", hue, 0.48)
        p.line(x + 5, y0, x + 14, y0, GRAY, 0.47)
        p.text(x + 15.5, y0, f"Cap {cap}", 8.1, INK, True)
    p.text(x, y - 38.5, "Cap 11 ↑", 8.1, SUB, True, "center")
    p.text(x, y + 38.5, "Cap 12 ↓", 8.1, SUB, True, "center")
    p.text(x - 12.5, y - 5.4, "1 + 2", 8.2, INK, True, "right")
    p.text(x - 12.5, y + 5.4, "3 + 4", 8.2, INK, True, "right")


def wire_sheet(spec):
    p = sheet(spec, 2, "Mark four direct cables")
    p.text(12, 47, "D    Four 180 mm blanks", 11.8, INK, True)
    p.text(
        198,
        47,
        "Ø0.61 mm beading wire    /    6 fresh #2 tubes",
        8.6,
        BLUE,
        True,
        "right",
    )
    p.text(
        12,
        54,
        "Place the lobe end at zero on each ruler. Mark A, B and C at the tube centers. Keep the full blanks for assembly.",
        8.45,
        SUB,
    )
    for i, (side, sign) in enumerate([(1, -1), (1, 1), (-1, -1), (-1, 1)]):
        values, length = marks(spec, side, sign)
        other, dist = marks(spec, -side, sign)
        assert np.allclose(other, values) and np.isclose(length, dist)
        color = BLUE if sign < 0 else TEAL
        cap, part = (11, "06") if side == 1 else (12, "07")
        label = "Inner" if sign < 0 else "Outer"
        y = 74 + i * 24
        p.text(
            15,
            y - 13.0,
            f"{i + 1}    Cap {cap}    /    {label} lobe {part}",
            8.9,
            color,
            True,
        )
        p.text(
            195,
            y - 13.0,
            f"B to C  {values[2] - values[1]:.2f} mm    ·    Trimmed path  {length:.2f} mm",
            8.05,
            SUB,
            False,
            "right",
        )
        p.draw_scale(y, cam.CABLE, values, "ABC", color)
    p.text(
        12,
        156,
        "A and B meet in one upper tube at the lobe. At C, pair an inner and outer wire from the same cap side.",
        8.7,
        INK,
        True,
    )
    p.text(
        12,
        162,
        "Use the open stops and trigger height on page 1 to set tension. The marks split the spare stock equally.",
        8.35,
        SUB,
    )
    p.rule(168)
    p.text(12, 175, "E    Two shared crimps under trigger 05", 11.5, INK, True)
    underside(p, spec, 40, 220.5)
    for i, (text, bold) in enumerate(
        [
            ("At each lobe", True),
            (
                "Feed the zero end through a tube and the hole nearer the trigger.",
                False,
            ),
            ("Turn over the stud-side saddle and back through the other hole.", False),
            (
                "Return through the tube. Match A and B, crimp and check the joint.",
                False,
            ),
            ("At the guide", True),
            ("Feed each wire through its own passage in the pinned guide", False),
            (
                "and trigger. Check that the wires slide and the spiral stays seated.",
                False,
            ),
            ("At the two underside pockets", True),
            ("Look from the thumb toward the head, screw side up. For each", False),
            ("pair, feed the two ends into one tube from opposite directions.", False),
            ("Align both C marks. Set the trigger and open lobes on page 1.", False),
            ("Remove slack without moving a lobe. Crimp and check each pair.", False),
        ]
    ):
        p.text(
            71,
            185 + i * 6.4,
            text,
            8.45 if not bold else 9.3,
            INK if not bold else BLUE,
            bold,
        )
    p.rule(262.5)
    p.text(
        12,
        268,
        "Check each joint before trimming. Leave each tail 2.00 mm from the tube center, about 1 mm beyond the end.",
        8.45,
        INK,
        True,
    )
    p.text(
        12,
        274,
        "Keep both lower tubes in their pockets. Stop for sharp ends, a slipping joint, binding or incomplete return.",
        8.4,
        SUB,
    )
    return p


def generate(spec):
    """The support bar option changes axial length only, so both versions share these marks."""
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    folder = cam.OUT / spec.key
    folder.mkdir(exist_ok=True, parents=True)
    with PdfPages(
        folder / "alignment.pdf",
        metadata={
            "Title": f"BlockDiamond B4 Study 11 · {spec.label} {spec.size} · Open position and four wire rulers",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for draw in [open_sheet, wire_sheet]:
            p = draw(spec)
            p.fig.canvas.draw()
            for a, b in combinations(p.ax.texts, 2):
                assert not a.get_window_extent().overlaps(b.get_window_extent()), (
                    a.get_text(),
                    b.get_text(),
                )
            p.finish(pdf, BytesIO())
    report = {
        "name": f"{spec.label} {spec.size}",
        "blank_length_mm": cam.CABLE,
        "notes": "A and B share one upper tube. Pair both C marks on each side in one tube below the trigger. Use the open stops to adjust the final tension.",
        "axle_pitch_mm": stack.PITCH,
        "open_span_mm": round(2 * cam.outline(spec).bounds[2], 4),
        "guide_face_mm": stem.ENTRY,
        "trigger_base_mm": stem.BASE,
        "flat_seats_mm": round(stem.GUARD, 2),
        "wire_diameter_mm": wire.WIRE,
        "tube_count": 6,
        "wires": [],
    }
    for i, (side, sign) in enumerate([(1, -1), (1, 1), (-1, -1), (-1, 1)], 1):
        pts, length = marks(spec, side, sign)
        report["wires"].append(
            {
                "wire": i,
                "cap": 11 if side == 1 else 12,
                "lobe": "inner" if sign < 0 else "outer",
                "part": "06" if side == 1 else "07",
                "marks_mm": dict(zip("ABC", pts.round(4).tolist(), strict=True)),
                "trimmed_length_mm": round(length, 4),
            }
        )
    (folder / "wire-marks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(spec.label, report["wires"][:2], flush=True)


if __name__ == "__main__":
    for spec in cam.SIZES.values():
        generate(spec)
