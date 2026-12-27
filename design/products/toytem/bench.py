"""Assembly drawings for the one-screw grip. Page coordinates are in millimeters."""

import numpy as np
from matplotlib.patches import Circle, PathPatch
from matplotlib.path import Path

from design.products.toytem.interfaces import (
    BOLT_Y,
    FACE_DEPTH,
    PIN_R,
    PIVOT_Y,
    RADIUS,
    RAIL_X,
)

INK, GRAY, LIGHT, RED, TEAL = "#1c292e", "#526773", "#dce4e6", "#bb2436", "#146d75"


def keeper_page(cam, fig, ax):
    """Draw a fourth A4 card from the selected grip and its hardware."""
    assert ax.figure is fig
    grip = cam.grip
    body, keeper = grip.wing(False), grip.wing(True)
    bolt, nut = grip.hardware()
    ax.clear()
    ax.set(xlim=(0, 210), ylim=(297, 0))
    ax.axis("off")
    gold = "#eda64b"

    def label(x, y, text, size=9, color=INK, bold=False, align="left"):
        ax.text(
            x,
            y,
            text,
            ha=align,
            va="center",
            fontsize=size,
            color=color,
            weight="bold" if bold else "normal",
        )

    def heading(y, number, title, note):
        ax.plot([13, 197], [y - 8] * 2, color=LIGHT, lw=0.8)
        label(13, y, number, 11, RED, True)
        label(24, y, title, 12, INK, True)
        label(197, y, note, 8, GRAY, True, "right")

    def section(shape, x, y, datum, scale, color, outline="none"):
        # Keep holes in the CAD contours open in the PDF.
        rings = []
        for loop in shape.to_polygons():
            points = (loop - [0, datum]) * [scale, -scale] + [x, y]
            rings.append(Path(np.vstack([points, points[0]]), closed=True))
        ax.add_patch(
            PathPatch(Path.make_compound_path(*rings), fc=color, ec=outline, lw=0.4)
        )

    name = cam.title.removeprefix("Toytem ").upper()
    label(13, 13, f"TOYTEM    /    {name}", 8, RED, True)
    label(197, 13, "TRIGGER ASSEMBLY    /    4 OF 4", 8, RED, True, "right")
    label(13, 25, "Close the trigger with one screw", 20, INK, True)
    label(
        13,
        34,
        "Use one #6-32 × 3/8 in round-head screw and one plain #6-32 nut. Colors identify the parts.",
        9,
        GRAY,
    )

    heading(49, "01", "Seat both pins in the rear body", "03    /    LOGO DOWN")
    # Look toward the rear from the screw side. Distinguish the solid keys
    # projecting above the seam from the pin ends and the two integral tips.
    rear = body.rotate((0, -90, 0))
    scale = 2.15
    section(rear.project(), 105, 78, BOLT_Y, scale, "#91a1a7")
    section(rear.slice(-0.20), 105, 78, BOLT_Y, scale, INK)
    for sign in (-1, 1):
        section(grip.SHOULDER.peg(sign).slice(1.0), 105, 78, BOLT_Y, scale, gold)
        pin_x = 105 + sign * RADIUS * scale
        pin_y = 78 - scale * (PIVOT_Y - BOLT_Y)
        ax.add_patch(Circle((pin_x, pin_y), scale * PIN_R, fc=RED, ec="white", lw=0.8))
        label(pin_x, pin_y, "14" if sign < 0 else "15", 7.5, "white", True, "center")
    label(105, 70, "03", 9, "white", True, "center")
    label(
        13,
        103,
        "Fit pins 14 and 15. Place one rail slot over each pin. Point the short neck of frame 01 toward 03.",
    )
    label(
        13,
        110,
        "Slide keeper 02 over both pins and the two gold keys. If the seam does not close by hand, stop.",
    )

    heading(126, "02", "Seat the nut and screw", "SECTIONS    /    REAR AT LEFT")
    label(55, 134.5, "SOLID TAPERED KEY", 8.5, GRAY, True, "center")
    label(152, 134.5, "CENTER SCREW", 8.5, GRAY, True, "center")
    for x, z, datum in ((55, grip.SHOULDER.offset, grip.SHOULDER.y), (152, 0, BOLT_Y)):
        section(body.slice(z), x, 162, datum, 2.45, INK)
        section(keeper.slice(z), x, 162, datum, 2.45, TEAL)
        if z == 0:
            section(cam.logo_inlay().slice(0), x, 162, datum, 2.45, "white", GRAY)
            section(nut.slice(0), x, 162, datum, 2.45, gold)
            section(bolt.slice(0), x, 162, datum, 2.45, RED)
        else:
            section(
                grip.SHOULDER.peg(-1).rotate((0, 90, 0)).slice(z),
                x,
                162,
                datum,
                2.45,
                gold,
            )
    for x in (55, 152):
        label(x - 27, 162, "03", 8.5, INK, True, "right")
        label(x + 27, 162, "02", 8.5, TEAL, True)
    label(55, 183, "The keys align 02 and 03.", 8.5, GRAY, False, "center")
    label(152, 183, "The screw clamps both parts.", 8.5, GRAY, False, "center")
    label(
        13,
        192,
        "Slide the nut into 03 from the thumb edge. Keep its flats parallel to the slot walls.",
    )
    label(
        13,
        199,
        "Fit the screw through 02. Pull each wing separately. If the nut turns or the seam opens, stop.",
    )

    heading(
        215, "03", "Check travel before fitting the plug", "16    /    BLACK SNAP PLUG"
    )
    # Project the full wings. A slice at the logo plane omits the tapered ends.
    scale = 0.86
    label(43, 223, "03    /    FLUSH INLAY", 8, GRAY, True, "center")
    section(body.rotate((0, 90, 0)).project(), 43, 236, BOLT_Y, scale, INK)
    field = (43, 236 - scale * (grip.LOGO_CENTER_Y - BOLT_Y))
    ax.add_patch(Circle(field, grip.LOGO_R * scale, fc=GRAY, ec=LIGHT, lw=0.5))
    ink = cam.logo_inlay().rotate((0, 90, 0)).slice(FACE_DEPTH - RAIL_X - 0.10)
    section(ink, 43, 236, BOLT_Y, scale, "white")
    label(105, 223, "CURVED WINGS", 8, GRAY, True, "center")
    label(167, 223, "02 + 16    /    SCREW SIDE", 8, GRAY, True, "center")
    # The screw plug is hidden by the keeper wall in the view from the head.
    for solid, color in ((body, INK), (keeper, TEAL)):
        edge = solid.rotate((0, -90, 0)).rotate((90, 0, 0)).project()
        section(edge, 105, 236, -RAIL_X, scale, color)
    section(rear.project(), 167, 236, BOLT_Y, scale, INK)
    section(keeper.rotate((0, -90, 0)).project(), 167, 236, BOLT_Y, scale, TEAL)
    # Show only the visible face, excluding the tabs behind the rim.
    face = grip.cover().rotate((0, -90, 0)).slice(FACE_DEPTH + RAIL_X - 0.10)
    section(face, 167, 236, BOLT_Y, scale, INK, "white")
    label(
        43,
        247,
        f"Ø{2 * grip.LOGO_R:g} × {grip.LOGO_RECESS:.2f} mm recess",
        7.5,
        GRAY,
        False,
        "center",
    )
    for i, text in enumerate(
        (
            f"Check {cam.STROKE:g} mm of travel and both tilts. Thread the cables. Check that both lobe pairs reopen.",
            "Point the two tabs of plug 16 toward the wing tips. Press evenly until the black face sits flush.",
            "Invert the toy. Leave a loose plug off. To remove it, lift at the thumb-side notch with a plastic pick.",
        )
    ):
        label(13, 254 + 7 * i, text)
    ax.plot([13, 197], [275, 275], color=LIGHT, lw=0.8)
    label(
        13,
        282,
        "TABLETOP TOY ONLY    /    Small parts. Keep away from children. Never support weight.",
        9,
        RED,
        True,
    )
