"""Generate the Red Oxide identification sheet from the printable bed poses."""

from html import escape

import numpy as np

from . import OUTPUT, plates

INK, MUTED, ACCENT = "#212930", "#515f68", "#ae2231"
BED, SCALE = 448, 1.75
TOP = 208
# Y coordinates on the 256 mm bed for the identifying dots.
DOTS = ((184, 184, 34, 210, 42), (196, 60, 196, 60, 196, 60), (199,) * 4)
DETAILS = (
    (
        "Two T feet",
        "Two ribbon eyes",
        "Split tip",
        "Raised logo",
        "Plain button",
    ),
    (
        "Tall hub",
        "Flat hub",
        "Tall hub",
        "Flat hub",
        "Long tube",
        "Short cap",
    ),
    ("Inner lobe", "Outer lobe", "Inner lobe", "Outer lobe"),
)


def outline(section):
    """Return a compound path, retaining through holes and curved perimeters."""
    paths = []
    for contour in section.to_polygons():
        points = " ".join(f"{x:.2f},{y:.2f}" for x, y in contour)
        paths.append(f"M{points}Z")
    return " ".join(paths)


def projection(name, solid, mesh, plate):
    # Use the actual plate transforms for both the outer footprint and changes
    # of height. Detail layers distinguish bores, raised hubs and the emblem.
    body = plates.orient(name, solid)
    body = body.translate(mesh.bounds[0] - np.asarray(body.bounding_box()[:3]))
    face = ("#36414b", "#ffffff", "#cc2335")[plate]
    edge = ("#1e2831", "#65737d", "#921727")[plate]
    land = ("#586574", "#d3dce0", "#f0777b")[plate]
    path = outline(body.project())
    output = [
        f'<g fill-rule="evenodd" stroke-linejoin="round" stroke-width=".54" stroke="{edge}">',
        f"<title>{escape(name)}</title>",
        f'<path d="{path}" transform="translate(.65 -1.15)" fill="#1c2635" opacity=".12" stroke="none"/>',
        f'<path d="{path}" fill="{face}"/>',
    ]

    def section(height, fill, stroke=edge, width=0.45):
        d = outline(body.slice(height))
        output.append(
            f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'
        )

    if name.endswith("trigger"):
        section(12.5, land)
        section(18.9, "#222a32", "#96a2ab")
        if name.startswith("Front"):
            section(20.15, "#f9f7ef", "none")
    elif name == "One-piece stem":
        # Show the two return posts and the axle end above them.
        axle_height = -solid.bounding_box()[1]
        section(axle_height - 44, face, "#8c99a5")
        section(axle_height, land)
    elif name == "Thumb saddle":
        section(31, land)
    elif name.endswith("lobe"):
        section(5.8, land)
    elif name.endswith("sleeve"):
        section(10, land)
    elif name.endswith("cap"):
        section(2.9, "#fff")
    elif name.endswith("link"):
        section(2.4, land)
        section(4.11, face, "#9c1527", 0.33)
    return "".join(output) + "</g>"


def export():
    """Export the labeled top views of the three print beds."""
    page = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1536 1080" width="1536" height="1080" role="img" aria-labelledby="title desc">',
        '<title id="title">Toytem #2 Red Oxide part map</title>',
        '<desc id="desc">Five graphite pieces, six white pieces and four red links in their printing positions.</desc>',
        "<style>text{font-family:Arial,Helvetica,sans-serif} .tag{letter-spacing:1.7px}</style>",
        '<defs><pattern id="grid" width="56" height="56" patternUnits="userSpaceOnUse"><path d="M56 0H0V56" fill="none" stroke="#d8dedf" stroke-width="1.15"/></pattern></defs>',
        '<rect width="1536" height="1080" fill="#faf9f5"/>',
    ]
    add = page.append

    def text(x, y, label, size=20, weight=400, color=INK, align="start", tag=False):
        add(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{align}" class="{"tag" if tag else ""}">{escape(label)}</text>'
        )

    def line(x1, y1, x2, y2, color="#ccd2d4", width=1):
        add(
            f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" stroke-width="{width}"/>'
        )

    def dot(x, y, n):
        add(f'<circle cx="{x}" cy="{y}" r="13.4" fill="{INK}"/>')
        text(x, y + 5.2, str(n), 15, 700, "#fff", "middle")

    text(48, 46, "TOYTEM  /  #2 RED OXIDE", 16, 700, ACCENT, tag=True)
    text(48, 107, "Print plate map", 52, 700)
    total = sum(map(len, plates.LAYOUT))
    text(
        1488,
        54,
        f"{total} PRINTED PARTS    /    3 PLATES",
        16,
        700,
        ACCENT,
        "end",
        True,
    )
    text(
        1488,
        99,
        "Top views at the same scale. The front of each bed is at the bottom.",
        21,
        400,
        MUTED,
        "end",
    )
    line(48, 134, 1488, 134, INK, 2)
    solids = plates.printed_parts()
    n = 0
    for i, (title, group) in enumerate(plates.layout()):
        add(f'<g transform="translate({48 + 496 * i} 0)">')
        text(0, 184, title[:2], 23, 700, ACCENT)
        text(43, 184, title[3:], 29, 700)
        text(BED, 183, f"{len(group)} parts", 19, 400, MUTED, "end")
        add(
            f'<g transform="translate(0 {TOP})"><rect width="{BED}" height="{BED}" rx="13" fill="#ebeff0"/>'
            f'<rect width="{BED}" height="{BED}" rx="13" fill="url(#grid)" stroke="#c0cacf" stroke-width="1.4"/></g>'
        )
        add(f'<g transform="translate(0 {TOP + BED}) scale({SCALE} {-SCALE})">')
        for name, mesh in group.items():
            add(projection(name, solids[name], mesh, i))
        add("</g>")
        for k, ((name, mesh), y, detail) in enumerate(
            zip(group.items(), DOTS[i], DETAILS[i], strict=True)
        ):
            n += 1
            x = mesh.bounds[:, 0].mean() * SCALE
            cy = TOP + BED - y * SCALE
            above = y > mesh.bounds[1, 1]
            edge = mesh.bounds[int(above), 1] + (2.6 if above else -2.6)
            line(x, cy, x, TOP + BED - edge * SCALE, "#607079", 1.45)
            dot(x, cy, n)
            baseline = 703 + k * 43
            dot(14, baseline - 5.5, n)
            text(41, baseline + 1, name, 20, 600)
            text(BED, baseline, detail, 18, 400, MUTED, "end")
            if k + 1 < len(group):
                line(0, baseline + 16, BED, baseline + 16)
        if i == 0:
            text(
                0, 924, "Fit both triggers before clipping on the loop.", 19, 500, MUTED
            )
        elif i == 1:
            for x, legend in [(83, "FRONT"), (142, "REAR"), (187, "AXLE")]:
                text(x * SCALE, TOP + 56, legend, 13, 700, MUTED, "middle", True)
            text(
                BED / 2,
                TOP + 391,
                "One lobe size, two mirrored pairs",
                19,
                700,
                INK,
                "middle",
            )
            text(
                BED / 2,
                TOP + 419,
                "Posts up, tips left for front and right for rear.",
                17,
                400,
                MUTED,
                "middle",
            )
        elif i == 2:
            for y, label, x1, x2, anchor in [
                (165.3, "Recess", 105, 156, "end"),
                (90.7, "Plain eye", 344, 292, "start"),
            ]:
                edge = TOP + BED - y * SCALE
                line(x1, edge, x2, edge, ACCENT, 1.6)
                text(
                    x1 + (-7 if anchor == "end" else 7),
                    edge + 6,
                    label,
                    17,
                    700,
                    ACCENT,
                    anchor,
                )
            text(0, 893, "All four links are identical.", 20, 700)
            text(0, 924, "The numbers show where to fit them.", 19, 400, MUTED)
        add("</g>")
    line(48, 957, 1488, 957, INK, 2)
    text(48, 1004, "ASSEMBLY", 16, 700, ACCENT, tag=True)
    text(
        200,
        1005,
        "Fit the recessed end of each red link to a white lobe. Face the recess away from the lobe.",
        22,
        600,
    )
    text(
        200,
        1041,
        "Fit the plain end to the trigger. Left and right refer to the view from the logo side.",
        20,
        400,
        MUTED,
    )
    add("</svg>")
    path = OUTPUT / "Parts.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(page), encoding="utf-8")
    return path


if __name__ == "__main__":
    print(export())
