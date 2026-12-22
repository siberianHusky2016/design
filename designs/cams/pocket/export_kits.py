"""Write support-free flat plates with named objects plus conventional STL copies."""

from math import ceil
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import rectpack
import trimesh
from model import (
    PIN,
    ROOT,
    Item,
    build,
    circle,
    keeper,
    mesh_of,
    pivot,
    pose,
    prism,
    rounded,
    slide_pin,
    slot,
    tube,
    union,
)

OUT = ROOT / "prints" / "cams" / "pocket"
SPACING = 4.0


def coupon():
    # Test several interfaces on one short strip. The second strip receives
    # the three peg sizes, all Ø3.0, with three nominal fit allowances.
    gauge = rounded(0, 0, 58, 16, 2)
    gauge -= union(
        [
            circle(8.6, 8, 8),
            circle(5.5, 21, 8),
            slot(32, 6, 10, 6.6),
            circle(6.3, 44, 8),
            circle(3.3, 53, 8),
        ]
    )
    eye = rounded(0, 0, 33, 12, 2)
    eye -= union([circle(3.2, 6, 6), circle(3.3, 16.5, 6), circle(3.4, 27, 6)])
    parts = [
        ("Motion gauge", prism(gauge, 3.6)),
        ("Peg gauge", prism(eye, 4.0)),
        ("Axle sample", tube(8, 10, 3.3)),
        ("Runner", slide_pin()),
        ("Long pivot", pivot(False)),
        ("Return button", keeper(4.2)),
    ]
    return [Item(n, s, pose(), PIN, "coupon") for n, s in parts]


def kits():
    return {
        "Toytem": build(True),
        "Needle": build(False),
        "Fit check": coupon(),
    }


def pack(parts):
    """Pack bounding boxes in tenths of a millimeter. Keep the P1S cutout free."""
    models = [mesh_of(p.solid) for p in parts]
    # Only rotations and translations can be applied to a physical print.
    # Bake any mirror into the part, especially the handed Toytem pads.
    for part, m in zip(parts, models):
        if np.linalg.det(part.matrix[:3, :3]) < 0:
            m.apply_transform(np.diag([-1.0, 1.0, 1.0, 1.0]))
    sizes = [tuple(ceil((n + SPACING) * 10) for n in m.extents[:2]) for m in models]
    for width, height in [(2100, 2260), (2260, 2400), (2320, 2400)]:
        for method in [rectpack.MaxRectsBssf, rectpack.MaxRectsBaf, rectpack.MaxRectsBlsf]:
            layout = rectpack.newPacker(pack_algo=method, sort_algo=rectpack.SORT_AREA)
            layout.add_bin(width, height)
            for i, (x, y) in enumerate(sizes):
                layout.add_rect(x, y, rid=i)
            layout.pack()
            rects = layout.rect_list()
            if len(rects) == len(parts):
                break
        if len(rects) == len(parts):
            break
    assert len(rects) == len(parts), "Layout does not fit"
    dx = max(18, 128 - max(x + w for _, x, y, w, h, i in rects) / 20)
    dy = 128 - max(y + h for _, x, y, w, h, i in rects) / 20
    for _, x, y, w, h, i in rects:
        m = models[i]
        if (w, h) != sizes[i]:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 0, 1]))
        m.apply_translation(
            [dx + (x + w / 2) / 10, dy + (y + h / 2) / 10, 0]
            - np.r_[m.bounds.mean(axis=0)[:2], m.bounds[0, 2]]
        )
        assert m.bounds[0, 0] >= 18 and m.bounds[1, 0] <= 251
        assert m.bounds[0, 1] >= 5 and m.bounds[1, 1] <= 251
    return [(p.name, m) for p, m in zip(parts, models)]


def threemf(filename, bodies):
    """Minimal 3MF Core file. No machine settings or G-code."""
    types = (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        "</Types>"
    )
    rels = (
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    )
    model = [
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        '<metadata name="Title">'
        + ("" if filename.stem == "Toytem" else "Mildcountry ")
        + filename.stem
        + " - DEMO ONLY</metadata><resources>",
    ]
    items = []
    for i, (name, m) in enumerate(bodies, 1):
        model.append(f'<object id="{i}" type="model" name={quoteattr(name)}><mesh><vertices>')
        model.extend(f'<vertex x="{x:.6f}" y="{y:.6f}" z="{z:.6f}"/>' for x, y, z in m.vertices)
        model.append("</vertices><triangles>")
        model.extend(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
        model.append("</triangles></mesh></object>")
        items.append(f'<item objectid="{i}"/>')
    model += ["</resources><build>", *items, "</build></model>"]
    with ZipFile(filename, "w") as z:
        for key, data in [
            ("[Content_Types].xml", types),
            ("_rels/.rels", rels),
            ("3D/3dmodel.model", "".join(model)),
        ]:
            z.writestr(
                ZipInfo(key),
                '<?xml version="1.0" encoding="UTF-8"?>' + data,
                compress_type=ZIP_DEFLATED,
                compresslevel=6,
            )


def export(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    for name, parts in kits().items():
        bodies = pack(parts)
        combined = trimesh.util.concatenate([m for _, m in bodies])
        stl = out / f"{name}.stl"
        combined.export(stl)
        check = trimesh.load_mesh(stl).split(only_watertight=False, repair=False)
        assert len(check) == len(parts) and all(m.is_volume for m in check), name
        threemf(out / f"{name}.3mf", bodies)
        print(name, len(parts), "components, occupied mm", combined.extents.round(2))


if __name__ == "__main__":
    export()
