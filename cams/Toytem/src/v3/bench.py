"""Four A4 bench cards for the prototype. All drawing coordinates are mm."""

from pathlib import Path

import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from design.products.toytem.parts.lines import crimp_spacing

from . import model as m
from . import spring as sp

OUT = Path(__file__).resolve().parents[2] / "docs/v3/bench.pdf"
INK, GRAY, LIGHT, RED, TEAL = "#1c292e", "#526773", "#dce4e6", "#bb2436", "#146d75"


def build(cam=None, destination=OUT):
    """Draw the selected size at 1:1, or regenerate the original Red cards."""
    label_text = (
        "RED V3.10" if cam is None else cam.title.removeprefix("Toytem ").upper()
    )
    model = m if cam is None else cam
    phase = cam.spec.clock_deg if cam is not None else 0.0
    grip = m if cam is None else cam.grip
    keyed = cam is not None and cam.trigger_screw_count == 1
    screw_label = "Trigger screw" if keyed else "Trigger screws"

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
        f"TOYTEM    /    {label_text}                                      CABLE SETUP    /    1 OF 4",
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
    if keyed:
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
        m.cable_guide().rotate((90, 0, 0)).slice((m.GUIDE + m.EXIT) / 2).to_polygons(),
        key=len,
    )
    along, across = np.asarray(outline).T
    ax.fill(68 + 2 * across, 128.5 + 2 * along, fc="#f0f4f5", ec="#9aabae", lw=0.85)
    for side, nums in [(1, ("08", "09")), (-1, ("10", "11"))]:
        for j, num in enumerate(nums):
            x = 68 - side * m.LANES[j] * 2
            label(x, 110, num, 9, INK, True, "center")
            y = 128.5 + 2 * m.PULL_X * (1 if j == 0 else -1)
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
        (47, 0, f"OPEN   /   {model.pair_span(0, 0, 1):.1f} mm"),
        (114, 1, f"PULLED   /   {model.pair_span(1, 0, 1):.1f} mm"),
    ]:
        cy = 195
        for j, (sign, c) in enumerate([(-1, TEAL), (1, RED)]):
            theta = model.angles(t, 0, 1)[j]
            p = np.array(model.lobe_profile().exterior.coords) @ m.rot(theta).T
            half = -np.min(p[:, 0])
            ax.fill(cx + sign * p[:, 0], cy - p[:, 1], c, alpha=0.075, linewidth=0)
            ax.plot(
                cx + sign * p[:, 0],
                cy - p[:, 1],
                c,
                lw=0.85,
                ls="--" if sign < 0 else "-",
            )
            xy = m.rot(theta) @ m.PULL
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

    title("04", 245, "Mark the MildCountry cable")
    label(197, 245, "CRIMP CENTERS   /   ACTUAL SIZE", 8, GRAY, True, "right")
    for j, name in enumerate(("08 + 10   INNER", "09 + 11   OUTER")):
        spacing = crimp_spacing(j)
        if cam is None:
            assert np.isclose(spacing, [65.887, 67.142][j], atol=0.005)
        y = 255 + j * 12
        line(15, y, 15 + spacing, y, INK, 1)
        for x in (15, 15 + spacing):
            ax.add_patch(Rectangle((x - 1.3, y - 1.2), 2.6, 2.4, fc=RED, ec="none"))
            line(x, y - 3, x, y + 3, RED, 0.7)
        label(92, y, f"{spacing:.1f} mm", 9, INK, True)
        label(117, y, name, 8.5, RED, True)
        label(156, y, ("Screw side 02", "Back 03")[j], 8.5, GRAY)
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
            f"TOYTEM    /    {label_text}                       SPRING ASSEMBLY     /     2 OF 4",
            8,
            RED,
            True,
        )
        label(13, 25, "Fit both ends of each spring", 20, INK, True)
        label(
            13,
            34,
            (
                f"Use the matching {cam.spring_spec.width:.2f} × {cam.spring_spec.depth:.2f} mm springs and V{cam.version} lobes. Replace any cracked lobe."
                if keyed
                else "The center turns with the outer lobe. The raised tip engages the inner lobe."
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

        for sign, xx, num, spare in ((1, 29, "06", "12"), (-1, 122, "07", "13")):
            part = (
                sp.printable(sign)
                if cam is None
                else sp.printable(sign, cam.spring_spec)
            )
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
            label(xx + 18, 70, spare + "    Spare", 9, GRAY)
            label(xx + 18, 77, "Tip tab in red", 8.7, RED)
        label(
            13,
            91,
            (
                "Fit the hub around the outer lobe key. Face the tab toward the frame. Seat the tab by hand only."
                if keyed
                else "Keep the tab toward the frame. Fit the gap in the C-shaped hub around the outer lobe key."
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
                "Look from the axle screw toward the nut. Match the key positions below. Only the lobe seats change."
                if phase
                else "Look from the axle screw toward the nut. Both pairs have the same orientation from this end."
            ),
            9,
        )
        for i, deg in enumerate([0, sp.PRELOAD]):
            xx, yy, scale = 58 + 94 * i, 153, 2.25
            spring = sp.spring(deg) if cam is None else cam.spring(deg)
            draw(xx, yy, spring.slice(1.65), scale, INK)
            draw(
                xx,
                yy,
                m.cut(sp.hub_key(), 0, 1).rotate((0, 0, phase)).slice(0.5),
                scale,
                TEAL,
            )
            draw(xx, yy, spring.slice(-1), scale, RED)
            center = np.radians(sp.TIP + 14 + phase + sp.PRELOAD - deg)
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
                "FREE   /   FIT FIRST" if not i else "OPEN   /   26° PRELOAD",
                9,
                INK,
                True,
                "center",
            )
        label(105, 148, "26°", 10, RED, True, "center")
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
            "Then turn the inner lobe clockwise 26° to the open outline on page 1. The spring now pushes back.",
            9,
        )
        line(13, 223, 197, 223)
        title("03", 231, "Check the return before you crimp")
        for row, text in enumerate(
            (
                (
                    "Use the 2 in screw. Seat 05 against 04. Check full nut engagement and a flush screw tip."
                    if keyed
                    else "Seat the axle cap against the sleeve. Check that both pairs turn without scraping."
                ),
                "Hold one lobe still. Rotate its mate a few degrees farther closed. Release it slowly.",
                "The spring must push the pair apart. If it slips or sticks, check both keys and the gaps.",
                "Repeat with the other pair. Align the lobes with page 1 before fixing the lower crimps.",
                (
                    "If a tab binds, stop. Check the pocket and tip for excess plastic. Never hammer the tab."
                    if keyed
                    else "Stop if a turn splits, rubs or stays bent. Never fit two springs in one gap."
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
            (
                "Face the center screw recess on 02. The axle screw is on your left."
                if keyed
                else "Face the two circular screw recesses. The axle screw is on your left."
            ),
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
            ("Rail 01", model.frame(), 0, TEAL),
            ("Face 02", grip.wing(True), 5, INK),
        ]:
            for loop in obj.slice(m.RADIUS).to_polygons():
                pts = np.array(loop)
                # Clip to the local detail; drawing plane is X,Y at +Z.
                from shapely import Polygon, box

                clip = Polygon(pts).intersection(
                    box(-12, m.PIVOT_Y - 5.55, 12, m.PIVOT_Y + 5.55)
                )
                for poly in getattr(clip, "geoms", [clip]):
                    if poly.is_empty or poly.geom_type != "Polygon":
                        continue
                    xx, yy = np.asarray(poly.exterior.coords).T
                    ax.fill(
                        69 + 3.7 * (xx - m.RAIL_X + x_offset),
                        82 - 3.7 * (yy - m.PIVOT_Y),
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
            "Fit one screw as on page 4." if keyed else "Install the two short screws.",
            8.5,
        )
        label(
            13,
            110,
            "Remove loose strands from each socket. Leave the two shallow steps at its mouth intact.",
            9,
        )
        line(13, 117, 197, 117)
        title("02", 125, "Hold the right pin up and press the left wing")
        label(
            13,
            134,
            "Both pins move in straight slots. The trigger can tip either way between the stops.",
            9,
        )
        # True-scale grip silhouettes and pin locations at the two extremes.
        for xx, q in [(54, 0), (153, m.MAX_TILT)]:
            t = m.differential(q) / m.STROKE
            for side, c in ((1, RED), (-1, TEAL)):
                xp = xx - side * m.RADIUS
                ax.add_patch(
                    FancyBboxPatch(
                        (xp - m.TRACK_R, 152 - 4.60 - m.TRACK_R),
                        m.TRACK_R * 2,
                        23.30 + 2 * m.TRACK_R,
                        boxstyle="round,pad=0,rounding_size=3.5",
                        fc=LIGHT,
                        ec="none",
                    )
                )
                ax.add_patch(
                    FancyBboxPatch(
                        (xp - m.SLOT_HALF, 150.2),
                        2 * m.SLOT_HALF,
                        21.6,
                        boxstyle="round,pad=0,rounding_size=1.52",
                        fc="white",
                        ec=GRAY,
                        lw=0.55,
                    )
                )
            # Use the projected outline to include the rounded, tapered ends.
            s = m.rocker(grip.wing(True), t, q).rotate((0, -90, 0)).project()
            if keyed:
                # The full-width tips belong to the back body on this grip.
                s += m.rocker(grip.wing(False), t, q).rotate((0, -90, 0)).project()
            contour = max(s.to_polygons(), key=len)
            u, v = np.asarray(contour).T
            ax.fill(xx + u, 152 - (v - m.PIVOT_Y), fc=INK, alpha=0.74, lw=0)
            for side, c in ((1, RED), (-1, TEAL)):
                travel = m.pin_travel(t, q, side)
                px = xx - side * m.RADIUS * np.cos(np.radians(q))
                ax.add_patch(Circle((px, 152 + travel), 1.8, fc=c, ec="white", lw=0.7))
                label(px, 188, f"{travel:.2f} mm", 8, c, True, "center")
            label(
                xx,
                196,
                "LEVEL" if q == 0 else f"{m.MAX_TILT:g}° LEFT",
                9,
                INK,
                True,
                "center",
            )
        label(
            13,
            205,
            f"At {m.MAX_TILT:g}°, one pin sits {2 * m.differential(m.MAX_TILT):.2f} mm below the other. Repeat on the opposite side.",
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
                ("Right held open", m.differential(m.MAX_TILT) / m.STROKE, m.MAX_TILT),
                ("Middle, left lower", 0.5, m.MAX_TILT),
                ("Both fully pulled", 1, 0),
            ]
        ):
            y = 238 + i * 7
            label(13, y, name, 8.5)
            for x, value in zip(
                (84, 114, 144, 174),
                [m.pin_travel(t, q, side) for side in (1, -1)]
                + [model.pair_span(t, q, side) for side in (1, -1)],
            ):
                label(x, y, f"{value:.2f}", 8.5, INK, True)
        label(
            13,
            268,
            f"{m.MAX_TILT:g}° is the checked angle. Stop at the first sign of binding. Do not force the trigger against a rail.",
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
        if keyed:
            from design.products.toytem.bench import keeper_page

            keeper_page(cam, fig, ax)
            pdf.savefig(fig)
            return
        ax.clear()
        ax.set(xlim=(0, 210), ylim=(297, 0))
        ax.axis("off")
        label(
            13,
            13,
            f"TOYTEM    /    {label_text}                      TRIGGER COVERS    /    4 OF 4",
            8,
            RED,
            True,
        )
        label(13, 25, "Hide the hardware", 20, INK, True)
        label(
            13,
            34,
            "Check trigger travel and screw seating before you add the two removable covers.",
            9,
            GRAY,
        )
        line(13, 41, 197, 41)
        title("01", 49, "Match the posts to the recesses")
        label(197, 49, "PART 16 AND PART 17    /    ENLARGED", 8, GRAY, True, "right")

        def section(shape, center, scale, color):
            # Draw holes using the winding of the actual CAD cross-section.
            from matplotlib.patches import PathPatch
            from matplotlib.path import Path as Trace

            polygons = []
            for outline in shape.to_polygons():
                points = outline * scale + center
                polygons.append(Trace(np.vstack([points, points[0]]), closed=True))
            ax.add_patch(
                PathPatch(
                    Trace.make_compound_path(*polygons),
                    facecolor=color,
                    edgecolor="none",
                )
            )

        # Reflect the bed view of 16 to show the installed emblem.
        # Both post diagrams retain the print orientation.
        scale = 2.40
        center_y = 83 - 85.1 * scale
        center = (43, center_y)
        face = m.cover_print(m.cover(True), True)
        white = m.cover_print(m.logo_inlay(), True)
        section(face.slice(0.10), center, (-scale, -scale), INK)
        section(white.slice(0.10), center, (-scale, -scale), "white")
        label(43, 60, "16   /   OUTSIDE", 9, RED, True, "center")
        label(43, 107, "Print the logo face down", 8.5, GRAY, False, "center")
        for front, x in [(True, 105), (False, 167)]:
            part = m.cover_print(m.cover(front), front)
            section(part.slice(0.85), (x, center_y), (scale, -scale), INK)
            section(part.slice(1.55), (x, center_y), (scale, -scale), "#f1bd72")
            text = "16   /   ROUND POSTS" if front else "17   /   HEX POSTS"
            label(x, 60, text, 9, RED, True, "center")
            label(
                x,
                107,
                "Fits screw side 02" if front else "Fits nut side 03",
                8.5,
                GRAY,
                False,
                "center",
            )
        line(13, 117, 197, 117)
        title("02", 125, "Press evenly over the two posts")
        label(197, 125, "EXPLODED SECTION    /    ONE SCREW", 8, GRAY, True, "right")
        # Common cut along the short screw at +Z. Display the cover removal
        # direction and leave the opposite screw outside the cropped view.
        from shapely import box as clip_box

        shapes = {name: obj for name, _, obj, _ in model.rigid(0)}
        for name, offset, color in [
            ("Trigger back", 0, "#b9c4c8"),
            ("Trigger face", 0, "#d3dadd"),
            ("Front trigger screw", 0, INK),
            ("Front trigger nut", 0, INK),
            ("Trigger logo cover", 4, RED),
            ("Trigger nut cover", -4, TEAL),
        ]:
            solid = shapes[name].translate((offset, 0, 0)).rotate((90, 0, 0))
            sect = solid.slice(m.BOLT_Y)
            section(
                sect
                ^ m.md.CrossSection(
                    [np.array(clip_box(-24, -10.55, 21, -0.15).exterior.coords)[:-1]]
                ),
                (105 - 4.35 * m.RAIL_X, 159 - 4.35 * m.BOLT_Z),
                (4.35, -4.35),
                color,
            )
        for x, d in [(24, 1), (186, -1)]:
            ax.annotate(
                "",
                (x + 15 * d, 160),
                (x, 160),
                arrowprops={"arrowstyle": "->", "color": INK, "lw": 1.5},
            )
        label(46, 190, "17   /   Nut side", 9, TEAL, True, "center")
        label(164, 190, "16   /   Screw side", 9, RED, True, "center")
        label(
            105,
            198,
            "Use white PETG for the logo. Print the rest of 16 and all of 17 in black.",
            8.5,
            GRAY,
            False,
            "center",
        )
        label(
            13,
            208,
            "The small ribs hold the covers. If a cover rocks, binds or lifts, remove it. Keep the fasteners tight.",
            9,
        )
        line(13, 216, 197, 216)
        title("03", 224, "Remove a cover for inspection")
        for i, text in enumerate(
            (
                "Find the small notch at the center of the edge toward your thumb.",
                "Insert a thin plastic pick. Lift each end a little at a time. Do not pry against the cables.",
                "Check all four fastener faces. Replace loose or cracked covers. You can leave them off.",
                "The white pivot rims 04 and 05 stay on the axle. They support the lobes.",
                (
                    "From V3.9, replace only 16. Keep the trigger, nuts, screws and cable settings in place."
                    if cam is None
                    else f"Use four {cam.spec.name} {cam.spec.size} lobes. The two covers and both spring prints are common to all sizes."
                ),
            )
        ):
            label(13, 233 + 8 * i, text, 9)
        line(13, 275, 197, 275)
        label(
            13,
            282,
            "TABLETOP TOY ONLY    /    Small parts. Keep away from children. Never support weight.",
            9,
            RED,
            True,
        )
        pdf.savefig(fig)


if __name__ == "__main__":
    build()
