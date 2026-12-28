"""Full-scale B4 O-ring head registration and two independent wire gauges.

Run python -m design.products.blockdiamond.rings.alignment from the repository
root. All drawing coordinates are millimeters on A4. No scaling at print time.
"""

import argparse
from pathlib import Path

import matplotlib as mpl
import numpy as np
from shapely import affinity

from design.components.hardware import wire

from .. import model as m
from . import cam, head

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as Curve

INK = "#142D3C"
SUB = "#465D6A"
GRAY = "#92A4AF"
RULE = "#B9CBD2"
BG = "#F0F4F6"
BLUE = "#1A589D"
TEAL = "#087358"
RUST = "#9E4E08"
PALE = "#FFE7BE"
SHORT = 120.0
LONG = 180.0
WIDTH = 210.0
HEIGHT = 297.0


def trigger_marks(blank=LONG):
    """Arc-length stations where the two tails cross the tube midplane."""
    pts, barrel = cam.loop()
    center = np.asarray(barrel.bounding_box()).reshape(2, 3).mean(0)
    ds = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    station = np.r_[0, np.cumsum(ds)]
    marks = []
    # The bight lies between two long runs. Use the first and last passages
    # of the wire through the center of the transverse splice under the grip.
    for i in (0, len(ds) - 1):
        p = pts[i]
        tangent = pts[i + 1] - p
        t = (center[0] - p[0]) / tangent[0]
        assert 0 < t < 1 and np.linalg.norm(center - p - t * tangent) < 0.4
        marks.append(station[i] + t * ds[i])
    assert station[-1] < blank
    marks = np.array(marks) + (blank - station[-1]) / 2
    return marks, float(station[-1])


def lead_marks(blank=SHORT):
    result = [
        wire.marks(cam.head_lead(0, s, h)[0], blank) for s in m.SIDES for h in m.SIDES
    ]
    marks, length = result[0]
    assert length < blank
    for pair, dist in result[1:]:
        assert np.allclose(marks, pair) and np.isclose(length, dist)
    return marks, length


class Page:
    def __init__(self, label, title):
        self.fig = plt.figure(figsize=(WIDTH / 25.4, HEIGHT / 25.4))
        self.ax = self.fig.add_axes((0, 0, 1, 1), xlim=(0, WIDTH), ylim=(HEIGHT, 0))
        self.ax.set_axis_off()
        self.text(12, 11, "BLOCKDIAMOND    /    B4    /    O-RING", 8.5, BLUE, True)
        self.text(
            198,
            11,
            label + "     /     A4     /     1 : 1     /     mm",
            8.1,
            SUB,
            True,
            "right",
        )
        self.rule(16)
        self.text(12, 25, title, 17.2, INK, True)
        self.text(
            12,
            34,
            "Print at 100% with Fit to page off. Measure the 50 mm bar before you use the sheet.",
            8.9,
            SUB,
        )
        self.text(170, 21, "50 mm check", 8, INK, True, "center")
        self.line(145, 25, 195, 25, INK, 0.95)
        for i in range(51):
            self.line(
                145 + i,
                25,
                145 + i,
                25 + (3 if i % 10 == 0 else 1.9 if i % 5 == 0 else 1),
                INK,
                0.64 if i % 5 == 0 else 0.30,
            )
        self.rule(40)
        self.rule(279)
        self.text(
            12,
            285,
            "Unprinted tabletop souvenir only. Never for climbing or load support.",
            8.2,
            INK,
            True,
        )
        self.text(198, 285, label, 8.1, SUB, True, "right")

    def text(self, x, y, body, size=9, color=INK, bold=False, align="left"):
        self.ax.text(
            x,
            y,
            body,
            ha=align,
            va="center",
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            zorder=24,
        )

    def line(self, x, y, u, v, color=RULE, width=0.55, dashed=False):
        self.ax.plot(
            [x, u],
            [y, v],
            lw=width,
            color=color,
            ls=(0, (3, 2)) if dashed else "-",
            solid_capstyle="butt",
            zorder=16,
        )

    def paths(self, p, color, width, order=14):
        self.ax.plot(
            *np.asarray(p).T,
            lw=width,
            color=color,
            solid_capstyle="round",
            solid_joinstyle="round",
            zorder=order,
        )

    def box(self, x, y, w, h, fill=BG, edge=GRAY):
        self.ax.add_patch(
            Rectangle((x, y), w, h, edgecolor=edge, facecolor=fill, lw=0.5, zorder=2)
        )

    def rule(self, y):
        self.line(12, y, 198, y, RULE, 0.7)

    def circle(self, x, y, r, fill="white", edge=INK, width=0.5, order=18):
        self.ax.add_patch(
            Circle((x, y), r, facecolor=fill, edgecolor=edge, lw=width, zorder=order)
        )

    def contour(self, shape, x, y, color, fill, order=2, weight=0.5):
        verts = []
        codes = []
        for ring in (shape.exterior, *shape.interiors):
            pos = np.asarray(ring.coords) * [1, -1] + [x, y]
            verts.extend(pos)
            codes.extend(
                [Curve.MOVETO] + [Curve.LINETO] * (len(pos) - 2) + [Curve.CLOSEPOLY]
            )
        self.ax.add_patch(
            PathPatch(
                Curve(np.asarray(verts), codes),
                facecolor=fill,
                edgecolor=color,
                lw=weight,
                zorder=order,
                joinstyle="round",
            )
        )

    def dim(self, x, y, b, label, left=False):
        self.line(x, y, x, b, SUB, 0.52)
        for q in [y, b]:
            self.line(x - 1.3, q, x + 1.3, q, SUB, 0.65)
        self.text(
            x + (-2.2 if left else 2.2),
            (y + b) / 2,
            label,
            7.9,
            SUB,
            True,
            "right" if left else "left",
        )

    def lobe(self, x, y, hand, edge, fill, order):
        outline = affinity.scale(head.outline(), xfact=hand, yfact=1, origin=(0, 0))
        self.contour(outline, x, y, edge, fill, order, 0.58)
        for p in [-1, 1]:
            eye = m.cable_eye(0) + p * m.polar(wire.PAIR, m.START)
            ex, ey = x + hand * eye[0], y - eye[1]
            self.circle(ex, ey, wire.PORT / 2, "white", INK, 0.48, 17)
            self.circle(ex, ey, 0.16, INK, INK, 0.12, 18)
        sx, sy = head.stud(0)
        self.circle(x + hand * sx, y - sy, head.LIP_D / 2, PALE, RUST, 0.65, 18)
        self.circle(x + hand * sx, y - sy, head.STUD_D / 2, "none", RUST, 0.4, 19)

    def span(self, x, y, leg, angle):
        # t=0 and 1 are not interchangeable: the whole drawing registers to the open stops.
        p = cam.head_lead(0, angle, leg)[0]
        self.paths(p[:, [0, 1]] * [angle, -1] + [x, y], SUB, wire.WIRE * 72 / 25.4, 3)

    def head(self, x, y, side):
        self.box(x - 2.5, y, 5, cam.BASE + 1)
        self.box(x - 10, y + cam.ENTRY, 20, cam.SEAT - cam.ENTRY)
        self.box(x - 8.4, y + cam.SEAT, 16.8, cam.COVER, "#E9EFF4", GRAY)
        self.box(x - 10, y + cam.BAR, 20, cam.BASE - cam.BAR)
        for step in np.arange(3, cam.COVER - 1, 5.1):
            self.line(
                x - 8.35,
                y + cam.SEAT + step,
                x + 8.35,
                y + cam.SEAT + step + 1.6,
                GRAY,
                0.54,
            )
        for sign in [-1, 1]:
            inner = sign < 0
            self.span(x, y, sign, side)
            self.lobe(
                x,
                y,
                side * sign,
                BLUE if inner else TEAL,
                "#DCE9F9" if inner else "#E0F2EB",
                5 if inner else 7,
            )
            self.text(
                x + sign * side * 23,
                y - 24.7,
                "Inner" if inner else "Outer",
                8.3,
                BLUE if inner else TEAL,
                True,
                "center",
            )
        # Draw only the actual outer O-ring, through the omitted cover.
        path = head.ring_path(0, side, 1)[:, [0, 1]] * [side, -1] + [x, y]
        self.paths(path, RUST, head.RING_D * 72 / 25.4, 16)
        for direction in [-1, 1]:
            xx = x + direction * m.HALF
            self.circle(xx, y, m.AXLE_R, "white", INK, 0.5, 19)
            for dx, dy in [(3.6, 0), (0, 3.6)]:
                self.ax.plot(
                    [xx - dx, xx + dx], [y - dy, y + dy], color=INK, lw=0.44, zorder=21
                )
        self.line(x - 29, y, x - 11, y, GRAY, 0.4, True)
        self.line(x + 11, y, x + 29, y, GRAY, 0.4, True)
        self.line(x + 23, y + cam.ENTRY, x + 10, y + cam.ENTRY, GRAY, 0.4)
        self.dim(x + 23, y, y + cam.ENTRY, f"{cam.ENTRY:.1f}")
        for q in [cam.SEAT, cam.BAR]:
            self.line(x + 10, y + q, x + 23, y + q, GRAY, 0.4)
        self.dim(x + 23, y + cam.SEAT, y + cam.BAR, f"{cam.COVER:.2f}")
        self.text(
            x - 13,
            y + (cam.ENTRY + cam.SEAT) / 2,
            "Collar 03",
            7.7,
            SUB,
            False,
            "right",
        )
        self.text(
            x - 13, y + (cam.SEAT + cam.BAR) / 2, "Sleeve", 7.7, SUB, False, "right"
        )
        self.text(
            x - 13, y + (cam.BAR + cam.BASE) / 2, "Grip 05", 7.7, SUB, False, "right"
        )

    def draw_scale(self, y, length, marks, letters, color):
        x = (WIDTH - length) / 2
        self.line(x, y, x + length, y, INK, 0.8)
        for i in range(1, int(length)):
            self.line(
                x + i,
                y,
                x + i,
                y + (2 if i % 10 == 0 else 1.4 if i % 5 == 0 else 0.7),
                GRAY,
                0.32,
            )
        for value in [0, length]:
            self.line(x + value, y - 2.5, x + value, y + 3, INK, 0.72)
            self.text(x + value, y - 5.5, f"{value:.0f}", 7.9, INK, True, "center")
        for value, letter in zip(marks, letters, strict=True):
            self.line(x + value, y - 3, x + value, y + 4, color, 1.0)
            self.text(
                x + value, y - 6.5, f"{letter} {value:.2f}", 8.1, color, True, "center"
            )
        return x

    def finish(self, pdf, out):
        # Verify that the axes use physical millimeters, including vertical scaling.
        d = self.ax.transData.transform(np.array([[0.0, 0.0], [50.0, 50.0]]))
        assert np.allclose(np.abs(d[1] - d[0]) * 25.4 / self.fig.dpi, [50, 50])
        self.fig.canvas.draw()
        area = self.fig.bbox
        for obj in self.ax.texts:
            b = obj.get_window_extent()
            assert (
                b.x0 > area.x0 and b.x1 < area.x1 and b.y0 > area.y0 and b.y1 < area.y1
            ), obj.get_text()
        pdf.savefig(self.fig)
        self.fig.savefig(out, dpi=170)
        plt.close(self.fig)


def open_sheet():
    p = Page("01 / 02", "Match the open head")
    p.text(12, 47, "A    Look along the axles with the stem down", 11.7, INK, True)
    p.text(
        198,
        47,
        f"{2 * head.outline().bounds[2]:.2f} span     /     {2 * m.HALF:.2f} pitch",
        8.0,
        SUB,
        True,
        "right",
    )
    p.line(105, 53, 105, 167)
    for side, x, title in [
        (1, 58, "Screw heads  ·  Cap 11  ·  Two 06"),
        (-1, 152, "Hex nuts  ·  Cap 12  ·  Two 07"),
    ]:
        p.text(x, 56, title, 9.1, INK, True, "center")
        p.head(x, 90, side)
    p.text(
        12,
        173,
        "Align both crosses with the screw axes. Check all four stop ends and each pair of cable holes.",
        8.75,
        INK,
        True,
    )
    p.text(
        12,
        179,
        "Caps omitted. The orange line shows the outer return ring. Axle, lobe and seat positions use CAD dimensions.",
        8.25,
        SUB,
    )
    p.text(
        12,
        185,
        "The stem and sleeve are schematic. The 27.60 mm dimension is the gap between the flat seats inside the two rims.",
        8.25,
        SUB,
    )
    p.rule(190)
    p.text(12, 197, "B    Sort the loose lobes with the studs up", 11.7, INK, True)
    for x, title, sign in [(33, "07  ·  Left", -1), (68, "06  ·  Right", 1)]:
        # The asymmetric crowns point away from each other.
        p.text(x, 205, title, 8.7, BLUE, True, "center")
        p.lobe(x + (-sign) * 4, 229.6, sign, INK, BG, 4)
    p.text(104, 207, "Two matching parts per side", 9.1, INK, True)
    p.text(104, 214, "Use two 06 lobes at the screw heads and two 07", 8.5)
    p.text(104, 220, "lobes at the nuts. Turn each inner stud toward the bridge.", 8.5)
    p.text(104, 228, "Inner stud → bridge. Outer stud → cap.", 8.5, TEAL, True)
    p.text(104, 235, "Seat each O-ring around its stud and the grooved", 8.5)
    p.text(104, 241, "bushing on the other axle. Keep the wire gap clear.", 8.5)
    p.rule(247)
    p.text(12, 254, "C    Check the stack from the bridge outward", 11.3, INK, True)
    p.text(
        12,
        262,
        "08 inner bushings → inner lobe → 09 spacers → outer lobe → 10 outer bushings → cap 11 or 12.",
        8.7,
        INK,
        True,
    )
    p.text(
        12,
        269,
        "Put one bushing or spacer on each axle at every station. Check that the caps sit square and the lobes turn freely.",
        8.2,
        SUB,
    )
    return p


def cables_sheet():
    p = Page("02 / 02", "Mark the wire blanks")
    marks, used = lead_marks()
    extra, longused = trigger_marks()
    assert np.allclose(lead_marks(180)[0], marks + 30)
    assert np.isclose(cam.BAR - cam.SEAT, 27.60) and np.isclose(cam.ENTRY, 27.00)
    p.text(12, 47, "D    Four short leads  ·  Ø0.61 mm wire", 11.8, INK, True)
    p.text(198, 47, "4 × 120 mm    /    8 new #2 tubes", 8.4, BLUE, True, "right")
    p.text(
        12,
        55,
        "Start at the lobe end. Mark each tube center on both passes. Do not cut the wire at the marks.",
        8.8,
    )
    x = p.draw_scale(71, SHORT, marks, "ABCD", BLUE)
    p.text(x, 78, "Lobe end", 8, SUB)
    p.text(x + SHORT, 78, "Collar end", 8, SUB, False, "right")
    p.text(
        105, 78, f"B to C  ·  {marks[2] - marks[1]:.2f} mm", 8.3, BLUE, True, "center"
    )
    p.text(12, 88, "Optional 180 mm stock for each short lead", 9.1, INK, True)
    p.text(
        12,
        94,
        "Use the second ruler only for a longer blank. Each center shifts 30 mm. The assembled lead length stays the same.",
        8.15,
        SUB,
    )
    p.draw_scale(109, LONG, marks + 30, "ABCD", BLUE)
    p.text(
        12,
        120,
        "A + B share the upper tube at the lobe. C + D share the lower tube at the blue collar.",
        8.9,
        BLUE,
        True,
    )
    p.text(
        12,
        126,
        "The U-turn sits on the stud face. The long strand exits nearer the pivot and runs down the wire gap.",
        8.35,
    )
    p.text(
        12,
        132,
        "At the collar, enter the nearer port first. Loop under the saddle and return through the farther port.",
        8.35,
    )
    p.text(
        12,
        138,
        f"The modeled wire path is {used:.2f} mm after trimming. The marks allow equal excess at both ends.",
        8.25,
        SUB,
    )
    p.rule(144)
    p.text(12, 151, "E    One long loop inside the spiral", 11.8, INK, True)
    p.text(198, 151, "1 × 180 mm    /    1 new #2 tube", 8.4, TEAL, True, "right")
    p.text(
        12,
        159,
        "Mark the two passes E and F. Bring them together in the same tube under the grip. Keep both tails free for now.",
        8.3,
    )
    p.draw_scale(175, LONG, extra, "EF", TEAL)
    p.text(
        105,
        182,
        f"E to F  ·  {np.ptp(extra):.2f} mm of wire around the loop",
        8.2,
        TEAL,
        True,
        "center",
    )
    lines, barrel = cam.loop()
    x0, y0 = 36.0, 198.0
    p.box(x0 - 10, y0, 20, cam.SEAT - cam.ENTRY)
    p.box(x0 - 8.4, y0 + cam.SEAT - cam.ENTRY, 16.8, cam.COVER, "#E9EFF4", GRAY)
    p.box(x0 - 10, y0 + cam.BAR - cam.ENTRY, 20, cam.BASE - cam.BAR)
    p.box(x0 - 2.5, y0 - 3.5, 5, cam.BASE - cam.ENTRY + 9, "#DFE7EB", GRAY)
    p.paths(
        lines[:, [0, 1]] * [1, -1] + [x0, y0 - cam.ENTRY], TEAL, wire.WIRE * 72 / 25.4
    )
    bounds = np.asarray(barrel.bounding_box()).reshape(2, 3)
    lo, hi = bounds
    p.ax.add_patch(
        Rectangle(
            (x0 + lo[0], y0 - cam.ENTRY - hi[1]),
            hi[0] - lo[0],
            hi[1] - lo[1],
            lw=0.45,
            edgecolor=INK,
            facecolor=PALE,
            zorder=16,
        )
    )
    p.dim(
        x0 + 14, y0 + cam.SEAT - cam.ENTRY, y0 + cam.BAR - cam.ENTRY, f"{cam.COVER:.2f}"
    )
    p.text(x0, 191, "Upper bight", 8.0, TEAL, True, "center")
    p.text(x0, 255, "One splice below", 8, TEAL, True, "center")
    p.text(70, 193, "Thread the loop before installing the thumb", 9.4, INK, True)
    for i, line in enumerate(
        [
            "1. Face cap 11. Seat the midpoint in the upper collar groove",
            "    toward you. Feed one end down each central hole.",
            "2. Pass both ends inside the sleeve on opposite sides of the rail.",
            "    Feed each end through the matching hole in the trigger.",
            "3. Keep the upper bight and the lower splice on the cap 11 side.",
            "    Seat the helix between the rims. Set the flat seats 27.60 mm apart.",
            "4. Insert the tails from opposite ends. Align E and F. Check for",
            "    crossed strands or a trapped turn before crimping the loop.",
        ]
    ):
        p.text(70, 201 + 6.1 * i, line, 8.4)
    p.text(
        70,
        253,
        f"Modeled trimmed wire path {longused:.2f} mm. The seat gap is a separate dimension.",
        8.0,
        SUB,
    )
    p.rule(259)
    p.text(
        12,
        265,
        "Before the final collar crimps, check the open outlines and place the collar face 27.00 mm below the axles.",
        8.25,
        INK,
        True,
    )
    p.text(
        12,
        272,
        "Remove slack without turning a lobe. Check each joint gently before cutting excess wire. Keep sharp tails clear.",
        8.35,
        SUB,
    )
    return p


def generate(folder: Path = cam.OUT):
    folder.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})
    with PdfPages(
        folder / "alignment.pdf", metadata={"Title": "B4 O-ring head and wire gauges"}
    ) as pdf:
        open_sheet().finish(pdf, folder / "alignment.png")
        cables_sheet().finish(pdf, folder / "wire-marks.png")
    print("Head leads", lead_marks(), "Trigger loop", trigger_marks())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=cam.OUT)
    generate(parser.parse_args().output)
