"""Vector cut through the two screw axes, with bars installed and no perspective."""

from . import cam as c


def write():
    scale = 14.2

    def z(d):
        return 367 + scale * d

    ink = "#162f46"
    dim = "#506782"
    stroke = "#294866"
    dark = "#33445b"
    light = "#ecf3f7"
    blue = "#2869b8"
    orange = "#ee7e22"
    steel = "#a5bbcc"
    fill = {
        "01": light,
        "11": dark,
        "12": dark,
        "08": "#8dd4d4",
        "10": "#8dd4d4",
        "09": "#d7dfed",
        "06": blue,
        "07": blue,
        "19": orange,
        "14": steel,
        "15": steel,
        "16": "#768ea8",
    }
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="730" height="576" viewBox="0 -22 730 576">'
    ]

    def text(x, y, txt, color=ink, pt=14):
        svg.append(
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{pt}" font-weight="600" fill="{color}">{txt}</text>'
        )

    def line(x, y, u, v):
        svg.append(
            f'<path d="M{x:.2f} {y:.2f}L{u:.2f} {v:.2f}" stroke="{dim}" stroke-width="1"/>'
        )

    parts, _ = c.build(c.SIZES["blue"], 0.0)
    for part in parts:
        key = part.label[:2]
        if key not in fill:
            continue
        # Both rods are in the same axial plane. View down the stem.
        cs = part.geom.rotate((-90, 0, 0)).slice(0)
        data = []
        for poly in cs.to_polygons():
            data.append(
                "M"
                + "L".join(f"{z(b):.2f},{260 - scale * a:.2f}" for a, b in poly)
                + "Z"
            )
        if data:
            svg.append(
                f'<path fill="{fill[key]}" stroke="{stroke}" stroke-width=".7" fill-rule="evenodd" d="{"".join(data)}"/>'
            )
    for i, side in ((-1, "NUT SIDE"), (1, "SCREW SIDE")):
        text(z(i * 13), -3, side, dim, 13)
        for pos, num, target in [
            (18.4, 12 if i < 0 else 11, 10.9),
            (12.05, 7 if i < 0 else 6, 0),
            (6.15, 7 if i < 0 else 6, 10.1),
        ]:
            x = z(i * pos)
            if pos == 12.05:
                text(x, 70, f"{num:02d}", "white", 16)
            else:
                text(x, 51, f"{num:02d}", ink, 15)
                line(x, 58, x, 260 - scale * target)
        for pos, num, to in [
            (14.6, "10", 260 + 8.5 * scale),
            (9.10, "09", 260 + 8.5 * scale),
            (2.52, "08", 260 + 8.2 * scale),
        ]:
            x = z(i * pos)
            text(x, 461, num, ink, 15)
            line(x, 439, x, to)
    text(z(0), 51, "01", ink, 15)
    line(z(0), 58, z(0), 260 - scale * 9.4)
    for x, label, color in [
        (19, "Lobes", blue),
        (127, "Bushings", "#8dd4d4"),
        (257, "Spacers", "#d7dfed"),
        (380, "O-rings", orange),
        (499, "Screws and nuts", steel),
    ]:
        svg.append(
            f'<rect x="{x}" y="523" width="16" height="16" fill="{color}" stroke="{stroke}" stroke-width=".5" rx="3"/>'
        )
        svg.append(
            f'<text x="{x + 24}" y="536" font-size="14" fill="{ink}" font-family="Arial,sans-serif">{label}</text>'
        )
    (c.OUT / "stack.svg").write_text("".join(svg) + "</svg>")


if __name__ == "__main__":
    write()
