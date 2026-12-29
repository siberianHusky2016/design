"""Four A4 bench cards for the prototype. All drawing coordinates are mm."""

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from design.products.toytem.parts.lines import crimp_spacing

from . import interfaces as dims
from .bench import GRAY, INK, LIGHT, RED, TEAL, keeper_page
from .motion import differential, pin_travel, rocker
from .parts import spring as sp
from .parts.frame import cable_guide
from .parts.geometry import cut, rot


def build(cam, destination, *, head_only=False):
    """Draw the A4 head setup sheets and, optionally, the trigger sheets."""
    label_text = cam.title.removeprefix("Toytem ").upper()
    pages = 2 if head_only else 4
    preload = cam.spring_spec.preload
    phase = cam.spec.clock_deg
    grip = cam.grip
    screw_label = "Keeper 02" if head_only else "Trigger screw"

    fig = Figure(figsize=(210 / 25.4, 297 / 25.4))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, 210), ylim=(297, 0))
    ax.axis("off")

    def label(x, y, s, size=9, c=INK, b=False, align="left"):
        ax.text(
            x,
            y,
            s,
            va="center",
            ha=align,
            fontsize=size,
            color=c,
            weight="bold" if b else "normal",
        )

    def line(x, y, xx, yy, c=LIGHT, lw=0.8, ls="-"):
        ax.plot([x, xx], [y, yy], color=c, lw=lw, ls=ls, solid_capstyle="butt")

    def title(n, y, s):
        label(13, y, n, 11, RED, True)
        label(24, y, s, 12, INK, True)

    label(
        13,
        13,
        f"TOYTEM    /    {label_text}                                      CABLE SETUP    /    1 OF {pages}",
        8,
        RED,
        True,
    )
    label(13, 25, "Set the four pull lines", 21, INK, True)
    label(13, 34, "A4 at 100%. Measure the bar first. Keep this sheet flat.", 9, GRAY)
    line(147, 24, 197, 24, INK, 1.4)
    for x in range(147, 198, 5):
        line(x, 24, x, 24 - (3 if x % 10 == 7 else 1.6), INK, 1)
    label(172, 30, "50 mm", 9, INK, True, "center")
    line(13, 41, 197, 41)

    title("01", 49, "Stack the head")
    label(197, 49, f"{screw_label.upper()} FACING YOU", 8, GRAY, True, "right")
    label(
        13,
        57,
        "Start at the flange. Face the cable recesses toward the frame. See page 2 for the spring keys.",
        9,
    )
    widths = [11, 21, 13, 21, 21, 21, 13, 21, 11]
    elems = ["04", "09", "06", "08", "01", "10", "07", "11", "05"]
    desc = [
        "Flange",
        "Outer",
        "Spring",
        "Inner",
        "Frame",
        "Inner",
        "Spring",
        "Outer",
        "Cap",
    ]
    x = (210 - sum(widths) - 8 * 1.7) / 2
    for n, (w, num, d) in enumerate(zip(widths, elems, desc)):
        dark = n % 2 == 0
        ax.add_patch(
            FancyBboxPatch(
                (x, 63),
                w,
                11,
                boxstyle="round,pad=0,rounding_size=1.2",
                ec=INK if dark else "#acbabd",
                fc=INK if dark else "#edf1f2",
                lw=0.65,
            )
        )
        label(x + w / 2, 68.5, num, 10, "white" if dark else INK, True, "center")
        label(x + w / 2, 79, d, 8, GRAY, False, "center")
        x += w + 1.7
    label(13, 87, "SCREW HEAD   /   FRONT", 8, RED, True)
    label(197, 87, "REAR   /   HEX NUT", 8, RED, True, "right")
    label(
        105,
        87,
        f"04 + 05    /    {cam.axle_spec.span:.2f} mm across rims",
        8.2,
        INK,
        True,
        "center",
    )
    line(13, 93, 197, 93)

    title("02", 101, "Match each guide hole")
    label(197, 101, "ENLARGED    /    LOOK DOWN FROM THE AXLE", 8, GRAY, True, "right")
    # View down from the axle. The sketch's horizontal axis is -Z.
    # Take the real waist and end profiles at the center of the guide.
    outline = max(
        cable_guide()
        .rotate((90, 0, 0))
        .slice((dims.GUIDE + dims.EXIT) / 2)
        .to_polygons(),
        key=len,
    )
    along, across = np.asarray(outline).T
    ax.fill(68 + 2 * across, 128.5 + 2 * along, fc="#f0f4f5", ec="#9aabae", lw=0.85)
    for side, nums in [(1, ("08", "09")), (-1, ("10", "11"))]:
        for j, num in enumerate(nums):
            x = 68 - side * dims.LANES[j] * 2
            label(x, 110, num, 9, INK, True, "center")
            y = 128.5 + 2 * dims.PULL_X * (1 if j == 0 else -1)
            ax.add_patch(Circle((x, y), 3.1, facecolor=RED, edgecolor="none"))
            label(x, y, "P", 8, "white", True, "center")
    ax.add_patch(Rectangle((62, 115.7), 12, 12.8, fc=INK, ec="none"))
    label(68, 148, f"{screw_label} on this side", 8, GRAY, True, "center")
    label(129, 116, "P   Pull line", 10, RED, True)
    label(129, 123, "One cable per hole.", 8.5)
    label(129, 129, "08 and 10 go to trigger 02.", 8.5)
    label(129, 135, "09 and 11 go to trigger 03.", 8.5)
    label(129, 143, "Trigger loops", 10, TEAL, True)
    label(129, 149, "Down the higher hole, up the lower.", 8.5)
    line(13, 155, 197, 155)

    title("03", 163, "Set the open position before you crimp")
    label(197, 163, "ACTUAL SIZE", 8, GRAY, True, "right")
    label(
        13,
        171,
        "Look along the axle from the screw head. Align the axle centers. Keep the trigger at the upper stop.",
        9,
    )
    for cx, t, text in [
        (47, 0, f"OPEN   /   {cam.pair_span(0, 0, 1):.1f} mm"),
        (114, 1, f"PULLED   /   {cam.pair_span(1, 0, 1):.1f} mm"),
    ]:
        cy = 195
        for j, (sign, c) in enumerate([(-1, TEAL), (1, RED)]):
            theta = cam.angles(t, 0, 1)[j]
            p = np.array(cam.lobe_profile().exterior.coords) @ rot(theta).T
            half = -np.min(p[:, 0])
            ax.fill(cx + sign * p[:, 0], cy - p[:, 1], c, alpha=0.075, linewidth=0)
            ax.plot(
                cx + sign * p[:, 0],
                cy - p[:, 1],
                c,
                lw=0.85,
                ls="--" if sign < 0 else "-",
            )
            xy = rot(theta) @ dims.PULL
            ax.add_patch(Circle((cx + sign * xy[0], cy - xy[1]), 0.8, fc=c, ec="none"))
            line(cx - sign * half, 175.8, cx - sign * half, 225, GRAY, 0.55, ":")
        ax.add_patch(Circle((cx, cy), 3.76, fc="white", ec=INK, lw=0.65))
        line(cx - 5.5, cy, cx + 5.5, cy, INK, 0.65)
        line(cx, cy - 5.5, cx, cy + 5.5, INK, 0.65)
        label(cx, 230, text, 8.5, INK, True, "center")
    label(147, 182, "Outer lobes", 9, RED, True)
    label(147, 188, "Solid outline", 8.5, GRAY)
    label(147, 198, "Inner lobes", 9, TEAL, True)
    label(147, 204, "Dashed outline", 8.5, GRAY)
    label(147, 215, "Both dots mark the", 8.5)
    label(147, 221, "pull-hole centers.", 8.5)
    line(13, 237, 197, 237)

    title("04", 245, "Mark the crimp centers")
    label(197, 245, "CRIMP CENTERS   /   ACTUAL SIZE", 8, GRAY, True, "right")
    for j, name in enumerate(("08 + 10   INNER", "09 + 11   OUTER")):
        spacing = crimp_spacing(j)

        y = 255 + j * 12
        line(15, y, 15 + spacing, y, INK, 1)
        for x in (15, 15 + spacing):
            ax.add_patch(Rectangle((x - 1.3, y - 1.2), 2.6, 2.4, fc=RED, ec="none"))
            line(x, y - 3, x, y + 3, RED, 0.7)
        label(92, y, f"{spacing:.1f} mm", 9, INK, True)
        label(117, y, name, 8.5, RED, True)
        label(
            156,
            y,
            (("Keeper 02" if head_only else "Screw side 02"), "Back 03")[j],
            8.5,
            GRAY,
        )
    line(13, 275, 197, 275)
    label(
        13,
        282,
        "TABLETOP TOY ONLY    /    Never climb on it or use it to support weight.",
        9,
        RED,
        True,
    )
    with PdfPages(
        destination,
        metadata={
            "Title": f"Toytem {label_text} • Cable and spring setup",
            "CreationDate": None,
        },
    ) as pdf:
        pdf.savefig(fig)
        ax.clear()
        ax.set(xlim=(0, 210), ylim=(297, 0))
        ax.axis("off")
        label(
            13,
            13,
            f"TOYTEM    /    {label_text}                       SPRING ASSEMBLY     /     2 OF {pages}",
            8,
            RED,
            True,
        )
        label(13, 25, "Fit both ends of each spring", 20, INK, True)
        label(
            13,
            34,
            (
                f"Use both {preload:g}° trial springs with Blue V5.4.1 or V5.4.2 lobes. Replace any cracked lobe."
                if head_only
                else f"Use the matching {cam.spring_spec.width:.2f} × {cam.spring_spec.depth:.2f} mm springs and V{cam.version} lobes. Replace any cracked lobe."
            ),
            9,
            GRAY,
        )
        line(13, 41, 197, 41)
        title("01", 49, "Sort the springs")
        label(197, 49, "ACTUAL SIZE   /   TAB FACING UP", 8, GRAY, True, "right")

        def draw(x, y, shape, scale, color):
            for contour in shape.to_polygons():
                ax.fill(
                    x + scale * contour[:, 0], y - scale * contour[:, 1], fc=color, lw=0
                )

        for sign, xx, num in ((1, 29, "06"), (-1, 122, "07")):
            part = sp.printable(sign, cam.spring_spec)
            draw(xx, 70, part.slice(1.5), 1, INK)
            draw(xx, 70, part.slice(4.5), 1, RED)
            label(
                xx + 18,
                63,
                num + ("    Screw end" if sign > 0 else "    Nut end"),
                10,
                INK,
                True,
            )
            label(
                xx + 18,
                70,
                "Between 09 and 08" if sign > 0 else "Between 11 and 10",
                9,
                GRAY,
            )
            label(xx + 18, 77, "Tip tab in red", 8.7, RED)
        label(
            13,
            91,
            (
                "Fit the hub around the outer lobe key. Face the tab toward the frame. Seat the tab by hand only."
            ),
            9,
        )
        line(13, 98, 197, 98)
        title("02", 106, "Engage the keys without forcing them")
        label(197, 106, "ENLARGED", 8, GRAY, True, "right")
        label(
            13,
            114,
            (
                "Look from the axle screw toward the nut. Use the new pair together. Do not wind the original springs farther."
                if head_only
                else "Look from the axle screw toward the nut. Match the key positions below. Only the lobe seats change."
                if phase
                else "Look from the axle screw toward the nut. Both pairs have the same orientation from this end."
            ),
            9,
        )
        for i, deg in enumerate([0, preload]):
            xx, yy, scale = 58 + 94 * i, 153, 2.25
            spring = cam.spring(deg)
            draw(xx, yy, spring.slice(1.65), scale, INK)
            draw(
                xx,
                yy,
                cut(sp.hub_key(), 0, 1).rotate((0, 0, phase)).slice(0.5),
                scale,
                TEAL,
            )
            draw(xx, yy, spring.slice(-1), scale, RED)
            center = np.radians(sp.TIP + 14 + phase + preload - deg)
            line(
                xx + 4 * np.cos(center),
                yy - 4 * np.sin(center),
                xx + 34 * np.cos(center),
                yy - 34 * np.sin(center),
                RED,
                0.95,
                ":",
            )
            label(
                xx,
                189,
                "FREE   /   FIT FIRST" if not i else f"OPEN   /   {preload:g}° PRELOAD",
                9,
                INK,
                True,
                "center",
            )
        label(105, 148, f"{preload:g}°", 10, RED, True, "center")
        ax.annotate(
            "",
            (114, 155),
            (96, 155),
            arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.5},
        )
        label(105, 162, "clockwise", 7.5, GRAY, False, "center")
        label(13, 199, "Teal   Outer lobe key", 9, TEAL, True)
        label(106, 199, "Red   Tab in the inner lobe", 9, RED, True)
        label(
            13,
            208,
            "Hold the outer lobe still. Turn the inner lobe until its slot drops onto the free spring tab.",
            9,
        )
        label(
            13,
            215,
            f"Then turn the inner lobe clockwise {preload:g}° to the open outline on page 1. The spring now pushes back.",
            9,
        )
        line(13, 223, 197, 223)
        title("03", 231, "Check the return before you crimp")
        for row, text in enumerate(
            (
                (
                    "Use the 2 in screw. Seat 05 against 04. Check full nut engagement and a flush screw tip."
                ),
                "Hold one lobe still. Rotate its mate a few degrees farther closed. Release it slowly.",
                "The spring must push the pair apart. If it slips or sticks, check both keys and the gaps.",
                "Repeat with the other pair. Align the lobes with page 1 before fixing the lower crimps.",
                (
                    "If a tab binds, stop. Check the pocket and tip for excess plastic. Never hammer the tab."
                ),
            )
        ):
            label(13, 240 + 7 * row, text, 9)
        line(13, 275, 197, 275)
        label(
            13,
            282,
            "TABLETOP TOY ONLY    /    Wear eye protection. Never climb on it or support weight.",
            9,
            RED,
            True,
        )
        pdf.savefig(fig)
        if head_only:
            return

        ax.clear()
        ax.set(xlim=(0, 210), ylim=(297, 0))
        ax.axis("off")
        label(
            13,
            13,
            f"TOYTEM    /    {label_text}                         ROCKING TRIGGER    /    3 OF 4",
            8,
            RED,
            True,
        )
        label(13, 25, "Fit and test the rocking trigger", 20, INK, True)
        label(
            13,
            34,
            ("Face the center screw recess on 02. The axle screw is on your left."),
            9,
            GRAY,
        )
        line(13, 41, 197, 41)
        title("01", 49, "Capture both pins")
        label(197, 49, "SECTION ALONG A PIN    /    ENLARGED", 8, GRAY, True, "right")
        # Transverse section through one pin at the upper stop. Resolve the
        # annular walls into their actual sliced polygons, then pull apart.
        for name, obj, x_offset, color in [
            ("Back 03", grip.wing(False), -5, INK),
            ("Rail 01", cam.frame(), 0, TEAL),
            ("Face 02", grip.wing(True), 5, INK),
        ]:
            for loop in obj.slice(dims.RADIUS).to_polygons():
                pts = np.array(loop)
                # Clip to the local detail; drawing plane is X,Y at +Z.
                from shapely import Polygon, box

                clip = Polygon(pts).intersection(
                    box(-12, dims.PIVOT_Y - 5.55, 12, dims.PIVOT_Y + 5.55)
                )
                for poly in getattr(clip, "geoms", [clip]):
                    if poly.is_empty or poly.geom_type != "Polygon":
                        continue
                    xx, yy = np.asarray(poly.exterior.coords).T
                    ax.fill(
                        69 + 3.7 * (xx - dims.RAIL_X + x_offset),
                        82 - 3.7 * (yy - dims.PIVOT_Y),
                        fc=color,
                        lw=0,
                    )
        ax.add_patch(
            Rectangle(
                (69 - 4.2 * 3.7, 82 - 1.8 * 3.7),
                8.4 * 3.7,
                3.6 * 3.7,
                fc=RED,
                ec="none",
            )
        )
        label(69, 82, "14 / 15", 8, "white", True, "center")
        for x, txt in [(28, "03"), (69, "01"), (110, "02")]:
            label(x, 56.5, txt, 9, GRAY, True, "center")
        label(128, 62, "Two identical pins", 10, RED, True)
        label(128, 70, "Each pin runs through one slot.", 8.5)
        label(128, 77, "Its ends sit in the two sockets.", 8.5)
        label(128, 87, "Point the short neck toward 03.", 8.5)
        label(
            128,
            94,
            "Slide 02 over the keys. See page 4.",
            8.5,
        )
        label(
            13,
            105,
            "Remove the frame and pin brims. Keep both trigger faces and plug 16 free of brim.",
            9,
        )
        label(
            13,
            111,
            "Remove loose strands from the sockets and wing edges. Keep both steps at each socket mouth.",
            9,
        )
        line(13, 117, 197, 117)
        title("02", 125, "Hold the right pin up and press the left wing")
        label(
            13,
            134,
            "The trigger can tilt in either direction. The seam must stay closed at both ends.",
            9,
        )
        # True-scale grip silhouettes and pin locations at the two extremes.
        for xx, q in [(54, 0), (153, dims.MAX_TILT)]:
            t = differential(q) / dims.STROKE
            for side, c in ((1, RED), (-1, TEAL)):
                xp = xx - side * dims.RADIUS
                ax.add_patch(
                    FancyBboxPatch(
                        (xp - dims.TRACK_R, 152 - 4.60 - dims.TRACK_R),
                        dims.TRACK_R * 2,
                        23.30 + 2 * dims.TRACK_R,
                        boxstyle="round,pad=0,rounding_size=3.5",
                        fc=LIGHT,
                        ec="none",
                    )
                )
                ax.add_patch(
                    FancyBboxPatch(
                        (xp - dims.SLOT_HALF, 150.2),
                        2 * dims.SLOT_HALF,
                        21.6,
                        boxstyle="round,pad=0,rounding_size=1.52",
                        fc="white",
                        ec=GRAY,
                        lw=0.55,
                    )
                )
            # Use the projected outline to include the rounded, tapered ends.
            s = rocker(grip.wing(True), t, q).rotate((0, -90, 0)).project()
            s += rocker(grip.wing(False), t, q).rotate((0, -90, 0)).project()
            contour = max(s.to_polygons(), key=len)
            u, v = np.asarray(contour).T
            ax.fill(xx + u, 152 - (v - dims.PIVOT_Y), fc=INK, alpha=0.74, lw=0)
            for side, c in ((1, RED), (-1, TEAL)):
                travel = pin_travel(t, q, side)
                px = xx - side * dims.RADIUS * np.cos(np.radians(q))
                ax.add_patch(Circle((px, 152 + travel), 1.8, fc=c, ec="white", lw=0.7))
                label(px, 188, f"{travel:.2f} mm", 8, c, True, "center")
            label(
                xx,
                196,
                "LEVEL" if q == 0 else f"{dims.MAX_TILT:g}° LEFT",
                9,
                INK,
                True,
                "center",
            )
        label(
            13,
            205,
            f"At {dims.MAX_TILT:g}°, one pin sits {2 * differential(dims.MAX_TILT):.2f} mm below the other. Repeat on the opposite side.",
            9,
        )
        line(13, 212, 197, 212)
        title("03", 221, "Compare the lobe spans")
        label(197, 221, "NOMINAL CAD   /   mm", 8, GRAY, True, "right")
        for x, head in zip(
            (13, 84, 114, 144, 174),
            ("Grip position", "Left pull", "Right pull", "Left span", "Right span"),
        ):
            label(x, 230, head, 8, GRAY, True)
        for i, (name, t, q) in enumerate(
            [
                ("Open", 0, 0),
                (
                    "Right held open",
                    differential(dims.MAX_TILT) / dims.STROKE,
                    dims.MAX_TILT,
                ),
                ("Middle, left lower", 0.5, dims.MAX_TILT),
                ("Both fully pulled", 1, 0),
            ]
        ):
            y = 238 + i * 7
            label(13, y, name, 8.5)
            for x, value in zip(
                (84, 114, 144, 174),
                [pin_travel(t, q, side) for side in (1, -1)]
                + [cam.pair_span(t, q, side) for side in (1, -1)],
            ):
                label(x, y, f"{value:.2f}", 8.5, INK, True)
        label(
            13,
            268,
            f"{dims.MAX_TILT:g}° is the checked angle. Stop at the first sign of binding. Do not force the trigger against a rail.",
            8.7,
            GRAY,
        )
        line(13, 275, 197, 275)
        label(
            13,
            282,
            "TABLETOP TOY ONLY    /    Never climb on it or use it to support weight.",
            9,
            RED,
            True,
        )
        pdf.savefig(fig)
        keeper_page(cam, fig, ax)
        pdf.savefig(fig)
