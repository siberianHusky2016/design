"""Write support-free flat plates with named objects plus conventional STL copies."""

from math import ceil
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import rectpack
import trimesh

from design.components.printing.bambu import write_project
from shared.cams.model import (
    BLACK,
    PIN,
    SIZES,
    Item,
    build,
    circle,
    filament_palette,
    keeper,
    mesh_of,
    pivot,
    pose,
    prism,
    rounded,
    slide_pin,
    slot,
    toytem_filament,
    tube,
    union,
)
from shared.cams.paths import TOYTEM, prints

OUT = TOYTEM / "prints"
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


def kits(product=None):
    if product not in (None, "Toytem", "Needle"):
        raise ValueError(f"Unknown kit {product}")
    parts = {}
    if product in (None, "Toytem"):
        parts["Toytem"] = build(True)
    if product in (None, "Needle"):
        parts["Needle"] = build(False)
    parts["Fit check"] = coupon()
    return parts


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


def toytem_plates(spec=None):
    """The three single-filament jobs cover exactly one Toytem."""
    parts = build(True, spec=spec)
    plates = []
    for i, (name, color) in enumerate(filament_palette(spec).items(), 1):
        group = [p for p in parts if toytem_filament(p.name, spec) == name]
        bodies = pack(group)
        if i == 3:
            # Center the four long links in a close row to keep travel short.
            pitch = max(min(m.extents[1], m.extents[0]) for _, m in bodies) + SPACING
            for idx, (_, mesh) in enumerate(bodies):
                if mesh.extents[0] > mesh.extents[1]:
                    mesh.apply_transform(
                        trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 0, 1])
                    )
                center = mesh.bounds.mean(axis=0)
                mesh.apply_translation(
                    [128 + (idx - (len(bodies) - 1) / 2) * pitch - center[0], 128 - center[1], 0]
                )
        plates.append((f"{i:02} {name}", color, bodies))
    return plates


def color_paths(out, spec=None):
    if spec is None:
        return out / "original/Toytem colors", out / "original/Toytem colors.3mf"
    folder = out / f"#{spec.number} {spec.accent}"
    return folder, folder / f"Toytem {spec.number}.3mf"


def export_colors(out=OUT, spec=None):
    plates = toytem_plates(spec)
    folder, project = color_paths(out, spec)
    folder.mkdir(parents=True, exist_ok=True)
    for name, _, bodies in plates:
        trimesh.util.concatenate([m for _, m in bodies]).export(folder / (name + ".stl"))
    write_project(project, plates, project_title=f"Toytem {spec.number}" if spec else "Toytem")
    print(project.name, [(label, len(bodies)) for label, _, bodies in plates])
    return plates


def export_numbered(out=OUT):
    for spec in SIZES.values():
        export_colors(out, spec)
    # One universal spare pair for kits printed with the old engraved caps.
    caps = pack([p for p in build(True) if p.name.endswith("axle cap")])
    pair = trimesh.util.concatenate([mesh for _, mesh in caps])
    pair.export(out / "Plain caps.stl")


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


def export(product=None):
    """Write the requested kit and shared fit gauge, or rebuild both products."""
    for name, parts in kits(product).items():
        out = prints(name)
        out.mkdir(parents=True, exist_ok=True)
        bodies = pack(parts)
        combined = trimesh.util.concatenate([m for _, m in bodies])
        stl = out / f"{name}.stl"
        combined.export(stl)
        check = trimesh.load_mesh(stl).split(only_watertight=False, repair=False)
        assert len(check) == len(parts) and all(m.is_volume for m in check), name
        threemf(out / f"{name}.3mf", bodies)
        if name == "Fit check" and product != "Needle":
            write_project(
                OUT / "Fit check P1S.3mf",
                [("Fit check", BLACK, bodies)],
                project_title="Toytem fit check",
            )
        print(name, len(parts), "components, occupied mm", combined.extents.round(2))
    if product in (None, "Toytem"):
        export_colors()
        export_numbered()


if __name__ == "__main__":
    export()
