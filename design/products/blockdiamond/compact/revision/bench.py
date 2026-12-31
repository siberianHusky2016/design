"""Bench guide and full-size wire marks. Build after rendering and slicing."""

import json

import matplotlib as mpl
import numpy as np
from PIL import Image

mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection

from . import body, checks, head, protector
from .model import OUT
from .specs import BLUE as DEFAULT
from .specs import STROKE

INK = "#132c43"
BLUE = "#16569d"
SLATE = "#486175"
RUST = "#a6460d"
LINE = "#b9cbd5"
mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans"})


class Sheet:
    def __init__(self, page, title, spec=DEFAULT, output=OUT, shared=OUT):
        self.spec = spec
        self.output = output
        self.shared = shared
        self.fig = plt.figure(figsize=(210 / 25.4, 297 / 25.4), dpi=125)
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, 210), ylim=(297, 0))
        self.ax.axis("off")
        self.text(
            15,
            13,
            f"BLOCKDIAMOND   /   B4 {spec.label.upper()} {spec.size}     +     STUDY 12",
            8,
            BLUE,
            True,
        )
        self.text(
            195, 13, f"BENCH GUIDE     /     {page} OF 4", 8, SLATE, True, "right"
        )
        self.text(15, 26, title, 20, INK, True)
        self.rule(278)
        self.text(15, 284, "TABLETOP SOUVENIR ONLY", 8, RUST, True)
        self.text(
            195,
            284,
            "Never use for climbing or load support.",
            8,
            SLATE,
            False,
            "right",
        )

    def text(self, x, y, t, size=10, color=INK, bold=False, align="left"):
        self.ax.text(
            x,
            y,
            t,
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
            ha=align,
            va="center",
            zorder=10,
        )

    def rule(self, y):
        self.ax.plot([15, 195], [y, y], lw=0.7, color=LINE)

    def lines(self, y, items):
        for i, t in enumerate(items):
            self.text(15, y + i * 6.1, t, 9.5)

    def label(self, y, t):
        self.text(15, y, t, 12, BLUE, True)

    def art(self, name, left, top, width):
        root = self.output if name in ("whole-open", "pair") else self.shared
        with Image.open(root / "art" / (name + ".webp")) as im:
            self.ax.imshow(
                np.asarray(im),
                extent=(left, left + width, top + width * im.height / im.width, top),
                interpolation="lanczos",
                aspect="auto",
            )

    def save(self, pdf, n):
        self.fig.canvas.draw()
        tx = self.ax.transData
        assert np.allclose(
            tx.transform([50, 0]) - tx.transform([0, 0]), [50 / 25.4 * self.fig.dpi, 0]
        )
        for obj in self.ax.texts:
            rect = obj.get_window_extent().transformed(tx.inverted())
            assert rect.xmin >= 8 and rect.xmax <= 202, (obj.get_text(), rect)
        pdf.savefig(self.fig, dpi=225)
        self.fig.savefig(self.output / "art" / f"sheet-{n}.png", dpi=108)
        plt.close(self.fig)


def frame_supports(sheet):
    paths, o, _, _ = checks.placed("frame", 1, sheet.shared)
    # Orthographic elevation of the actual sliced paths, projected along X.
    for mask, color in [(~paths.model, "#d97e34"), (paths.model, "#32669a")]:
        q = paths.q[mask]
        points = np.stack([q[:, [1, 5]], q[:, [3, 5]]], axis=1)
        points[:, :, 0] = 15 + 1.48 * (4.7 + o[1] - points[:, :, 0])
        points[:, :, 1] = 210 - 1.48 * points[:, :, 1]
        sheet.ax.add_collection(
            LineCollection(
                points, colors=color, linewidths=0.45, rasterized=True, capstyle="round"
            )
        )


def start(pdf, jobs, **options):
    p = Sheet(1, "Print and check the fit", **options)
    p.art("whole-open", 12, 31, 186)
    material = "PLA lobes + PETG" if p.spec.key == "orange" else "PETG Basic"
    p.text(
        15,
        97,
        f"Bambu A1   /   {material}   /   0.4 mm nozzle   /   Textured PEI   /   100% scale",
        9,
        SLATE,
        True,
    )
    p.rule(103)
    for i, (k, label, note) in enumerate(
        [
            ("fit", "Fit  ·  optional", "Black    /    21 stem sample and 22 socket"),
            (
                "frame",
                "Frame",
                "White   /    01 stem with guide and four 08 half-axles",
            ),
            (
                "lobes",
                "Lobes",
                f"{p.spec.label} {p.spec.size}    /    Two 06 and two 07 lobes",
            ),
            (
                "grip",
                "Grip",
                "Black    /    02 loop, 05 trigger and end plates 11 and 12",
            ),
            ("guard", "Guard", "Black    /    13 cover on two removable rails"),
        ]
    ):
        job = jobs[k]
        y = 110 + 8.6 * i
        minutes = (
            f"{round(job['seconds'] / 60)} min" if "seconds" in job else "Unsliced"
        )
        weight = f"{job['grams']:.2f} g" if "grams" in job else "—"
        p.text(15, y, label, 9, BLUE, True)
        p.text(48, y, note, 8.75, INK)
        p.text(173, y, minutes, 8.7, SLATE, False, "right")
        p.text(195, y, weight, 8.7, SLATE, False, "right")
    p.rule(151)
    p.lines(
        158,
        [
            "Start with the two samples. Remove the supports and the brim after the plate cools.",
            f"Mark the stem {body.INSERTION:.2f} mm from its end. Push it to the mark by hand. Check for drag or rocking.",
            "If the fit needs sanding, stop before the full kit. Keep the marked loop off until the last step.",
        ],
    )
    if "gcode_sha256" in jobs["frame"]:
        frame_supports(p)
        p.text(15, 217, "FRAME   /   SIDE VIEW", 8, BLUE, True)
        p.text(
            195,
            217,
            "Orange shows removable supports and brim.",
            8,
            RUST,
            True,
            "right",
        )
    else:
        p.label(187, "Use one common set and four matching lobes")
        p.lines(
            197,
            [
                "Print Frame, Grip and Guard once per cam. Keep the supports on the frame and trigger.",
                f"Add one {p.spec.label} {p.spec.size} lobe plate. The Fit and Loop plates are optional.",
                "Check the sliced preview before printing. Check each of the four cuff windows after printing.",
            ],
        )
    p.label(230, "Clear the moving parts")
    p.lines(
        240,
        [
            "Peel support from the stem and bridge. Clear the two catches under the guide with care.",
            "Remove support from the trigger wings and both shallow crimp seats. Clear the two catches.",
            "Pass a piece of 0.61 mm wire through each guide and trigger hole. Check the bare trigger slide.",
            "Try one dry lobe pair on the shafts. Check both stops and the ring grooves before the crimps.",
            "If the parts bind or a catch turns white, stop. Replace damaged parts.",
        ],
    )
    p.save(pdf, 1)


def head_page(pdf, **options):
    p = Sheet(2, "Build the two lobe pairs", **options)
    p.text(
        15,
        38,
        "A4   /   Print at actual size. Check the 50 mm line before you mark any wire.",
        9,
        SLATE,
    )
    p.ax.plot([145, 195], [45, 45], color=INK, lw=0.8, solid_capstyle="butt")
    for x in (145, 195):
        p.ax.plot([x, x], [43, 47], color=INK, lw=0.65)
    p.text(141, 45, "50 mm", 8.5, INK, True, "right")
    p.label(49, "Four 180 mm wire blanks")
    for i, (s, label) in enumerate(
        [(-1, "Inner pair of wires"), (1, "Outer pair of wires")]
    ):
        y = 69 + 25 * i
        p.text(15, y - 10, label, 9, BLUE, True)
        p.ax.plot([15, 195], [y, y], color=SLATE, lw=0.6, solid_capstyle="butt")
        for x in range(0, 181, 5):
            p.ax.plot(
                [15 + x] * 2, [y, y + (2 if x % 10 == 0 else 1)], color=SLATE, lw=0.45
            )
        for x, a in [(0, "0"), (180, "180 mm")]:
            p.text(x + 15, y - 4, a, 8.2, SLATE, False, "left" if not x else "right")
        for mark, letter in zip(head.marks(s, spec=p.spec), "ABC", strict=True):
            x = 15 + mark
            p.ax.plot([x, x], [y - 3, y + 3], color=RUST, lw=1)
            p.text(x, y - 5.75, f"{letter}   {mark:.2f}", 8.8, RUST, True, "center")
    p.lines(
        104,
        [
            "Feed the zero end through a #2 tube and the lobe hole nearest the trigger.",
            "Loop over the saddle on the stud face. Return through the other hole and the same tube.",
            "Match A and B at the tube center. Crimp and check for slip. Trim only the short tail to 1 mm.",
        ],
    )
    p.art("pair", 12, 119, 186)
    for x, label in [
        (31, "01 Bridge"),
        (63, "06 Inner"),
        (104, "08 Half-axles"),
        (145, "06 Outer"),
        (174, "11 Plate"),
    ]:
        p.text(x, 204, label, 8.3, BLUE, True, "center")
    p.text(
        105,
        211,
        "Screw side shown apart. The diagram omits wires, O-rings and screws.",
        8,
        SLATE,
        False,
        "center",
    )
    p.label(222, "Seat the rings before you add the end plates")
    p.lines(
        231,
        [
            "Use both 06 lobes on the screw side and both 07 lobes on the nut side.",
            "Fit two half-axles per pair. Slide the lobes on from opposite ends. Point the studs apart.",
            "Keep the wires in the center gap. Fit one 11 × 1 mm O-ring per lobe.",
            "Loop each ring around its stud and the groove on the shaft through the curved slot.",
            "Insert two #6-32 × 2 in screws through plate 11, pair 06, the bridge, pair 07 and plate 12.",
            "Seat two plain nuts in the hex pockets. Tighten evenly by hand. Check each lobe separately.",
            "If a lobe binds, stop. Check the brim, O-ring position and cap seating.",
        ],
    )
    p.save(pdf, 2)


def finish(pdf, **options):
    p = Sheet(3, "Fit the cover and finish the wires", **options)
    p.art("guide-open", 15, 34, 84)
    p.art("loop-open", 106, 45, 89)
    p.text(57, 105, "Two catches on each cuff", 8.6, BLUE, True, "center")
    p.text(
        150, 105, f"{body.INSERTION:.2f} mm insertion depth", 8.6, BLUE, True, "center"
    )
    p.rule(111)
    p.label(120, "Orient the cover")
    p.lines(
        130,
        [
            "Let the bed cool. Face the printer. Mark the right end of cover 13 for the guide.",
            "Clip nine tabs on each side. Remove the rails. Check that each gap stays open.",
            "Feed the wires through the guide. Keep the same four positions inside the cover.",
            "Slide the marked end toward the guide. Face the textured flat toward the screw heads.",
            "Press the solid cuff into the guide. Thread the trigger and slide it onto the stem.",
            "Fit the second cuff. Check that all four teeth enter their windows. Keep glue off the cover.",
        ],
    )
    p.label(175, "Crimp one side at a time")
    p.lines(
        185,
        [
            "Hold the lobes open. Set the trigger underside 76 mm below the axle centers.",
            "Feed the two same-side ends into opposite ends of a fresh #2 tube.",
            "Align the C marks at its center. Adjust the marks for slack without moving the lobes.",
            "Keep the trigger still. Close this lobe pair by hand to feed about 11 mm of extra wire.",
            "Draw the tube clear. Align the marks again. Crimp from the outside, clear of the stem.",
            "Check for slip. Leave 1 mm tails. Ease the lobes open to seat the tube. Repeat on the other side.",
        ],
    )
    p.label(230, "Glue the thumb loop last")
    p.lines(
        240,
        [
            "Seat the loop without glue. Hold it in place. Check both pads and all four returns (page 4).",
            "Remove the loop. Apply PETG-compatible adhesive only to the last 15 mm of the stem tip.",
            "Seat the loop to the mark. Keep the stop pads clean. Let the adhesive cure fully.",
            "Check both cuffs, the loop and all six crimps after 100 unloaded cycles and an overnight rest.",
            "Stop for a loose joint, rubbing, a crack or a ring that leaves its groove.",
        ],
    )
    p.save(pdf, 3)


def features(pdf, **options):
    p = Sheet(4, "Check the stop and the cover", **options)
    p.text(
        15,
        38,
        "The colors identify the parts. The print uses black PETG for the loop, trigger and cover.",
        9,
        SLATE,
    )
    p.art("stop", 12, 50, 84)
    p.art("rest", 110, 50, 84)
    p.text(54, 46, "Full pull", 10, BLUE, True, "center")
    p.text(152, 46, "Thumb platform", 10, BLUE, True, "center")
    p.text(54, 114, "Teal stop pads   /   Gold crimps", 8.4, SLATE, True, "center")
    p.text(
        152,
        114,
        f"{body.REST_WIDTH:g} × {body.REST_DEPTH:g} mm with a {body.DISH:.2f} mm dish",
        8.4,
        SLATE,
        True,
        "center",
    )
    p.label(127, "Check the stop before glue")
    p.lines(
        137,
        [
            f"Insert the stem {body.INSERTION:.2f} mm. The first {body.INSERTION - body.DEPTH:.2f} mm guides the stem into the glue seat.",
            "Hold the loop against the seat. Start with a 2 mm pull. Release and check all four lobes.",
            f"Increase the pull slowly. Stop at the first resistance. The maximum nominal travel is {STROKE:.2f} mm.",
            "Only the trigger hub can touch the pads. Both crimps must stay free in their recesses.",
            "If a lobe reaches its slot end first, release the trigger. Never force it to touch the collar.",
            "If the cover binds, a catch lifts or the loop moves, stop. Check the parts before glue.",
        ],
    )
    p.rule(176)
    p.label(186, "Four dedicated windows")
    p.art("cuffs", 12, 192, 85)
    p.text(102, 203, "One window on each face of each cuff", 9, INK, True)
    for i, line in enumerate(
        [
            f"Each opening measures {protector.WINDOW:.2f} × {protector.WINDOW_Z:.2f} mm.",
            "Use the matching frame 01 and trigger 05.",
            "Keep the teeth clear of the spiral gaps.",
            "Press on the solid ends only.",
            "Check the two opposite faces at each end.",
            "If either tooth misses its window, stop.",
        ]
    ):
        p.text(102, 213 + i * 6.15, line, 8.9, SLATE)
    p.text(54, 247, "Two windows visible, two behind", 8.2, SLATE, True, "center")
    p.lines(
        259,
        [
            "Use the Stop view to see the contact faces. The Cover view shows the separate windows.",
            "The stop limits travel only with the loop fully seated and secure. Never pull on a loose loop.",
        ],
    )
    p.save(pdf, 4)


def detail_strip():
    """Three inspection views on one sheet for the print log."""
    fig = plt.figure(figsize=(12.6, 3.85), dpi=155, facecolor="#f4f7fa")
    for i, (name, title, caption) in enumerate(
        [
            (
                "stop",
                "Trigger stop",
                f"{STROKE:.2f} mm pull · Gold crimps stay clear",
            ),
            (
                "rest",
                "Thumb platform",
                f"{body.REST_WIDTH:g} × {body.REST_DEPTH:g} mm · {body.DISH:g} mm central dip",
            ),
            ("cuffs", "Cover sockets", "Two windows per end · Four in total"),
        ]
    ):
        x = (i + 0.5) / 3
        ax = fig.add_axes([x - 0.157, 0.17, 0.314, 0.69])
        with Image.open(OUT / "art" / (name + ".webp")) as im:
            ax.imshow(np.asarray(im))
        ax.axis("off")
        fig.text(
            x,
            0.91,
            title,
            ha="center",
            va="center",
            color=INK,
            fontsize=15,
            weight="bold",
        )
        fig.text(x, 0.088, caption, ha="center", va="center", color=SLATE, fontsize=11)
    fig.savefig(OUT / "art/Study-12-details.png")
    plt.close(fig)


def guide(output, shared, spec, jobs):
    name = "Blue-03-bench.pdf" if output == OUT else "bench.pdf"
    options = {"output": output, "shared": shared, "spec": spec}
    with PdfPages(
        output / name,
        metadata={"Title": f"B4 {spec.label} {spec.size} • Study 12 bench guide"},
    ) as pdf:
        start(pdf, jobs, **options)
        head_page(pdf, **options)
        finish(pdf, **options)
        features(pdf, **options)


def run():
    detail_strip()
    jobs = json.loads((OUT / "jobs.json").read_text())
    guide(OUT, OUT, DEFAULT, jobs)


if __name__ == "__main__":
    run()
