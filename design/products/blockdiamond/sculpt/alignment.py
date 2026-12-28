"""Full-scale head, trigger and four direct cable gauges on two A4 pages.

Run python -m design.products.blockdiamond.sculpt.alignment from the checkout.
Coordinates in mm. Part numbers are independent of the print plate numbers.
"""

from io import BytesIO
from itertools import combinations

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from shapely.geometry import Polygon

from design.components.hardware import wire

from .. import model as m
from ..rings import head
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
from . import cam, cover


def marks(side, sign):
    """A and B pass through one upper tube. C meets a second lead under the bar."""
    pts, (upper, axis) = cam.lead(0, side, sign)
    low = np.array([0.0, -cam.SPLICE, side * cam.SPLICE_Z])
    assert pts.shape == (176, 3)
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


def sheet(number, title):
    page = Page(f"0{number} / 02", title)
    page.ax.texts[0].set_text("BLOCKDIAMOND    /    B4    /    STUDY 06")
    return page


def project(p, solid, x, y, side, fill, order):
    """Project the actual part geometry in the same view as the open lobes."""
    for loop in sorted(solid.project().to_polygons(), key=lambda a: -Polygon(a).area):
        body = Polygon(loop)
        assert body.is_valid
        p.contour(
            Polygon(loop * [side, 1.0]),
            x,
            y,
            GRAY,
            fill if body.exterior.is_ccw else "white",
            order,
            0.46,
        )


def head_view(p, x, y, side, *, sleeve=cover.sleeve):
    project(
        p, cam.bridge().trim_by_plane((0, 1, 0), -cam.BASE - 3.5), x, y, side, BG, 1
    )
    project(p, cam.guide(), x, y, side, "#DDEBFA", 2)
    project(p, cam.upper_pin(), x, y, side, "#a8b8c5", 3)
    helix = sleeve(cam.GUARD).rotate((-90, 0, 0)).translate((0, -cam.BAR, 0))
    project(p, helix.trim_by_plane((0, 0, side), 0.0), x, y, side, "#E1E6ED", 3)
    project(p, cam.trigger(), x, y, side, "#DFE6EC", 4)
    project(p, cam.splice(0, side), x, y, side, PALE, 5)
    for sign, name, edge, fill in [
        (-1, "Inner", BLUE, "#DCE9F9"),
        (1, "Outer", TEAL, "#E0F2EB"),
    ]:
        path, _ = cam.lead(0, side, sign)
        p.paths(path[:, :2] * [side, -1] + [x, y], edge, wire.WIRE * 72 / 25.4, 6)
        p.lobe(x, y, side * sign, edge, fill, 8 + sign)
        p.text(x + side * sign * 23, y - 24.7, name, 8.3, edge, True, "center")
    ring = head.ring_path(0, side, 1)[:, :2] * [side, -1] + [x, y]
    p.paths(ring, RUST, head.RING_D * 72 / 25.4, 16)
    for s in m.SIDES:
        xx = x + s * m.HALF
        p.circle(xx, y, m.AXLE_R, "white", INK, 0.5, 19)
        for dx, dy in [(3.6, 0), (0, 3.6)]:
            p.ax.plot(
                [xx - dx, xx + dx], [y - dy, y + dy], color=INK, lw=0.44, zorder=21
            )
    for a, b in [(-29, -11), (11, 29)]:
        p.line(x + a, y, x + b, y, GRAY, 0.45, True)
    for station, start in [(cam.ENTRY, 8.3), (cam.TOP, 9.0), (cam.BAR, 9.0)]:
        p.line(x + start, y + station, x + 26, y + station, GRAY, 0.45)
    p.dim(x + 26, y, y + cam.ENTRY, f"{cam.ENTRY:.2f}")
    p.dim(x + 26, y + cam.TOP, y + cam.BAR, f"{cam.GUARD:.2f}")
    for a, b, name in [
        (cam.ENTRY, cam.TOP, "03  Guide"),
        (cam.TOP, cam.BAR, "13  Spiral"),
        (cam.BAR, cam.BASE, "05  Trigger"),
    ]:
        p.text(x - 15, y + (a + b) / 2, name, 8, SUB, False, "right")
    p.line(x + 9, y + cam.BASE, x + 34, y + cam.BASE, GRAY, 0.55)
    p.text(x + 22, y + cam.BASE - 3.5, f"{cam.BASE:.2f} base", 7.9, INK, True, "center")


def open_sheet(*, sleeve=cover.sleeve):
    p = sheet(1, "Set the open position")
    p.text(12, 47, "A    Sight along the axles, stem down", 11.7, INK, True)
    p.text(
        198,
        47,
        f"{2 * head.outline().bounds[2]:.2f} span    /    {2 * m.HALF:.2f} pitch",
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
        head_view(p, x, 85.5, side, sleeve=sleeve)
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
        "Pin the guide at 31.40 mm. Its upper face is at 25.80 mm. Set the base of trigger 05 at 81.00 mm.",
        8.55,
        SUB,
    )
    p.text(
        12,
        187,
        "The caps are hidden to show the outer O-rings in orange. The spiral seats are 33.00 mm apart inside the rims.",
        8.45,
        SUB,
    )
    p.rule(192)
    p.text(12, 199, "B    Sort the loose lobes with their studs up", 11.5, INK, True)
    for x, label, sign in [(33, "07  ·  Left", -1), (68, "06  ·  Right", 1)]:
        p.text(x, 206, label, 8.7, BLUE, True, "center")
        p.lobe(x - sign * 4, 230.8, sign, INK, BG, 4)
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
        "Fit one spacer or bushing on each axle at every station. Numbers refer to parts. Use pin 04 twice, at the guide and the thumb.",
        8.55,
        SUB,
    )
    return p


def underside(p, x, y):
    # Viewed from the thumb towards the head. Cap 11 is at the top of the page.
    project(p, cam.trigger().rotate((-90, 0, 0)), x, y, 1, BG, 2)
    for side, cap in [(1, 11), (-1, 12)]:
        y0 = y - side * cam.SPLICE_Z
        project(p, cam.splice(0, side).rotate((-90, 0, 0)), x, y, 1, PALE, 4)
        for sign, hue in [(-1, BLUE), (1, TEAL)]:
            path, _ = cam.lead(0, side, sign)
            end = path[-19:, [0, 2]] * [1, -1] + [x, y]
            p.paths(end, hue, wire.WIRE * 72 / 25.4, 8)
            p.circle(*end[0], 0.63, "none", hue, 0.48)
        p.line(x + 5, y0, x + 14, y0, GRAY, 0.47)
        p.text(x + 15.5, y0, f"Cap {cap}", 8.1, INK, True)
    p.text(x, y - 38.5, "Cap 11 ↑", 8.1, SUB, True, "center")
    p.text(x, y + 38.5, "Cap 12 ↓", 8.1, SUB, True, "center")
    p.text(x - 12.5, y - 5.4, "1 + 2", 8.2, INK, True, "right")
    p.text(x - 12.5, y + 5.4, "3 + 4", 8.2, INK, True, "right")


def wire_sheet():
    p = sheet(2, "Mark four direct cables")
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
        values, length = marks(side, sign)
        other, dist = marks(-side, sign)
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
        "The marks split the spare stock equally. Use the open stops and trigger height on page 1 for the final adjustment.",
        8.35,
        SUB,
    )
    p.rule(168)
    p.text(12, 175, "E    Two shared crimps under trigger 05", 11.5, INK, True)
    underside(p, 40, 220.5)
    for i, (text, bold) in enumerate(
        [
            ("At each lobe", True),
            ("Feed the zero end through a tube and the hole nearer the pivot.", False),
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


def generate():
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    cam.OUT.mkdir(exist_ok=True, parents=True)
    with PdfPages(
        cam.OUT / "alignment.pdf",
        metadata={
            "Title": "BlockDiamond B4 Study 06 · Open position and direct wire gauges",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for draw in [open_sheet, wire_sheet]:
            p = draw()
            p.fig.canvas.draw()
            for a, b in combinations(p.ax.texts, 2):
                assert not a.get_window_extent().overlaps(b.get_window_extent()), (
                    a.get_text(),
                    b.get_text(),
                )
            # Reuse the common A4 scale checks without writing extra previews.
            p.finish(pdf, BytesIO())
    for sign in m.SIDES:
        print("Inner" if sign < 0 else "Outer", marks(1, sign))


if __name__ == "__main__":
    generate()
