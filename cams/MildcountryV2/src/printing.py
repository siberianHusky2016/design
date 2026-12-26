"""Export named flat meshes, single-colour plates and their matching A4 maps."""

import json
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Rectangle
from shapely import affinity
from shapely.geometry import LineString, Polygon

from cams.MildcountryV2.src import model
from cams.MildcountryV2.src.model import PALETTE
from design.components.printing.bambu import ORIGINS, SETTINGS, write_project
from shared.cams.grip_sheet import INK, RULE, SUB, line, shape, text
from shared.cams.model import Item, circle, mesh_of, pose, post, prism, rounded
from shared.cams.verify import check_handedness, check_spacing, load_plate

KIT = Path(__file__).resolve().parents[1]
PRINTS = KIT / "prints"
MAPS = KIT / "docs/plates.pdf"
ACCENT = {i: spec.accent for i, spec in model.SIZES.items()}
BRIM = {"brim_type": "outer_only", "brim_width": "3", "brim_object_gap": "0.1"}
# Part centres relative to the middle of the bed. Give the shafts room for
# their brims, pair each handed set and keep the three kit layouts identical.
LAYOUTS = {
    # One complete single-material kit. Keep the two handed stacks in
    # separate columns and allow a 3 mm brim around every footprint.
    "Complete": {
        1: (0, 83),
        2: (0, -13),
        3: (0, 41),
        4: (0, 15),
        5: (0, -74),
        6: (-24, -74),
        7: (24, -74),
        8: (-75, 29),
        9: (-78, -74),
        10: (-56, -74),
        11: (-75, -29),
        12: (-18, -40),
        13: (75, 29),
        14: (56, -74),
        15: (78, -74),
        16: (75, -29),
        17: (18, -40),
    },
    "Fit check": {1: (-46, 0), 2: (4, 20), 3: (4, -2), 4: (22, -23), 5: (-11, -23), 6: (38, -23)},
    "Prototype": {
        1: (0, 38),
        2: (-90, -53),
        3: (-69, -1),
        4: (-69, -24),
        5: (10, -54),
        18: (36, -54),
        19: (60, -54),
        13: (21, -15),
        14: (-21, -54),
        15: (-6, -54),
        16: (82, -15),
        17: (-52, -50),
    },
    "Black": {1: (0, 37), 3: (-71, -11), 4: (-71, -33), 8: (0, -24), 13: (74, -24)},
    "Silver": {
        2: (0, 16),
        5: (0, -9),
        6: (-10, -25),
        7: (10, -25),
        9: (-32, -9),
        10: (-16, -9),
        12: (-33, 16),
        14: (16, -9),
        15: (32, -9),
        17: (33, 16),
    },
    "Accent": {11: (-34, 0), 16: (34, 0)},
}


def gauge():
    """Use the trigger and pin on a short rail, and compare all three axle fits."""
    strip = rounded(0, 0, 43, 14, 2)
    for x, diameter in [(7, model.FIXED), (18, 6.1), (29, model.BORE), (38, 1.8)]:
        strip -= circle(diameter, x, 7)
    return [
        *model.gauge(),
        Item("Axle and cord gauge", prism(strip, 4), pose(), PALETTE["Black"], "gauge"),
        Item("Sample axle", post(model.AXLE, 14, hole=2.6), pose(), PALETTE["Black"], "gauge"),
    ]


def numbered(parts, reference=()):
    """Reuse kit numbers for the matching parts on the prototype plate."""
    ids = {part.name: i for i, part in enumerate(reference, 1)}
    result = []
    for part in parts:
        index = ids.setdefault(part.name, len(ids) + 1)
        result.append(replace(part, name=f"{index:02} {part.name}"))
    assert len({p.name for p in result}) == len(result)
    return result


@dataclass
class Plate:
    name: str
    shade: str
    parts: list

    def __post_init__(self):
        kind = "Accent" if self.shade in ACCENT.values() else self.shade
        grid = LAYOUTS.get(self.name, LAYOUTS[kind])
        self.bodies = []
        for part in self.parts:
            number, name = part.name.split(" ", 1)
            x, y = grid[int(number)]
            mesh = mesh_of(part.solid)
            # Apply the reflection here so the physical part can be assembled
            # using a proper rotation alone.
            if np.linalg.det(part.matrix[:3, :3]) < 0:
                mesh.apply_transform(np.diag([-1.0, 1.0, 1.0, 1.0]))
            if name == "Stem":
                mesh.apply_transform(pose(a=90))
            center = np.r_[mesh.bounds.mean(axis=0)[:2], mesh.bounds[0, 2]]
            mesh.apply_translation([128 + x, 128 + y, 0] - center)
            self.bodies.append((part.name, mesh))
        assert len(grid) == len(self.parts)
        check_spacing(self.bodies)

    @property
    def axles(self):
        return {name for name, _ in self.bodies if name.endswith(("Axle A", "Axle B"))}

    @property
    def spec(self):
        return self.name, PALETTE[self.shade], self.bodies


def kit_plates(size, parts):
    labels = numbered(parts)
    plates = []
    for i, shade in enumerate(("Black", "Silver", ACCENT[size]), 1):
        group = [p for p, src in zip(labels, parts) if model.filament(src) == shade]
        plates.append(Plate(f"{i:02} {shade}", shade, group))
    assert sum(len(p.parts) for p in plates) == len(parts)
    return plates


def metadata(node):
    return {v.get("key"): v.get("value") for v in node.findall("metadata")}


def project_file(project, plates):
    """Apply a small outer brim only to the two slender upright shafts."""
    with TemporaryDirectory() as tmp:
        base = Path(tmp) / project.name
        # The shared project template uses three PETG slots, even for a
        # one-colour test. Keep unused slots empty and omit their beds.
        slots = [p.spec for p in plates]
        if len(plates) == 1:
            slots.extend([("Silver", PALETTE["Silver"], []), ("Gold", PALETTE["Gold"], [])])
        write_project(base, slots, project.stem)
        axles = set().union(*(plate.axles for plate in plates))
        with ZipFile(base) as src, ZipFile(project, "w") as dst:
            for info in src.infolist():
                data = src.read(info)
                if info.filename == "Metadata/model_settings.config":
                    root = ET.fromstring(data)
                    for empty in root.findall("plate")[len(plates) :]:
                        assert not empty.findall("model_instance")
                        root.remove(empty)
                    for obj in root.findall("object"):
                        if metadata(obj)["name"] in axles:
                            for key, value in BRIM.items():
                                obj.insert(2, ET.Element("metadata", key=key, value=value))
                    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                dst.writestr(info, data)


def verify(project, plates):
    """Check both formats against CAD, including the handedness of every part."""
    with ZipFile(project) as archive:
        root = ET.fromstring(archive.read("3D/3dmodel.model"))
        profile = json.loads(archive.read(SETTINGS))
        assert profile["printer_model"] == "Bambu Lab P1S"
        assert profile["nozzle_diameter"] == ["0.4"]
        assert profile["filament_type"] == ["PETG"] * 3
        assert profile["filament_colour"][: len(plates)] == [p.spec[1] for p in plates]
        settings = ET.fromstring(archive.read("Metadata/model_settings.config"))
        objects = {o.get("id"): metadata(o) for o in settings.findall("object")}
        assert len(settings.findall("plate")) == len(plates)
        assert {o["name"] for o in objects.values() if BRIM.items() <= o.items()} == set().union(
            *(plate.axles for plate in plates)
        )

    shapes = {o.get("id"): o for o in root.findall(".//{*}object")}
    items = {o.get("objectid"): o for o in root.findall(".//{*}item")}
    assert len(items) == sum(len(p.parts) for p in plates)
    for slot, plate in enumerate(plates):
        stl = load_plate(project.parent / (plate.name + ".stl"), len(plate.parts))
        triangles = np.concatenate([m.triangles for _, m in plate.bodies])
        assert np.allclose(stl.triangles, triangles, atol=3e-5, rtol=0), plate.name
        sheet = settings.findall("plate")[slot]
        assert metadata(sheet)["plater_name"] == plate.name
        ids = [metadata(i)["object_id"] for i in sheet.findall("model_instance")]
        for oid, part, (name, mesh) in zip(ids, plate.parts, plate.bodies, strict=True):
            element = shapes[oid]
            transform = items[oid].get("transform", "1 0 0 0 1 0 0 0 1 0 0 0")
            xf = np.fromstring(transform, sep=" ").reshape(4, 3)
            assert objects[oid]["name"] == name and int(objects[oid]["extruder"]) == slot + 1
            element = shapes[element.find(".//{*}component").get("objectid")]
            assert int(element.get("pindex")) == slot
            assert element.get("name") == name
            v = np.array([[float(t.get(k)) for k in "xyz"] for t in element.iterfind(".//{*}vertex")])
            f = np.array(
                [
                    [int(t.get(k)) for k in ("v1", "v2", "v3")]
                    for t in element.iterfind(".//{*}triangle")
                ]
            )
            vertices = v @ xf[:3] + xf[3] - [*ORIGINS[slot], 0]
            assert np.allclose(vertices, mesh.vertices, atol=2e-6, rtol=0), name
            assert np.array_equal(f, mesh.faces), name
            check_handedness(vertices, part)
    print(project.name, "verified", [len(p.parts) for p in plates], "solid parts")


def produce(project, plates, check):
    if not check:
        project.parent.mkdir(parents=True, exist_ok=True)
        for plate in plates:
            combined = trimesh.util.concatenate([m for _, m in plate.bodies])
            combined.export(project.parent / (plate.name + ".stl"))
        project_file(project, plates)
    verify(project, plates)


def complete_stls(parts, check=False):
    """One bed-flat STL per size with the same part IDs as the assembly viewer."""
    directory = PRINTS / "complete"
    if not check:
        directory.mkdir(parents=True, exist_ok=True)
    beds = []
    for size, kit in parts.items():
        plate = Plate("Complete", "Black", numbered(kit))
        beds.append(plate)
        path = directory / f"MildCountry V2 {size}.stl"
        body = trimesh.util.concatenate([mesh for _, mesh in plate.bodies])
        if not check:
            body.export(path)
        stl = load_plate(path, len(kit))
        assert len(plate.parts) == 17
        assert np.allclose(stl.triangles, body.triangles, atol=3e-5, rtol=0)
        for item, (_, mesh) in zip(plate.parts, plate.bodies, strict=True):
            check_handedness(mesh.vertices, item)
        print(path.name, "verified", len(kit), "solid parts on one plate")
    return beds


def projected(part, mesh):
    """Use the actual packing transform, even for a turned, mirrored square part."""
    xy = mesh_of(part.solid).vertices[:, :2]
    original = np.column_stack((xy, np.ones(len(xy))))
    transform = np.linalg.lstsq(original, mesh.vertices[:, :2], rcond=None)[0]
    poly = Polygon()
    for ring in part.solid.project().to_polygons():
        poly = poly.symmetric_difference(Polygon(ring))
    return affinity.affine_transform(poly, [*transform[:2].T.ravel(), *transform[2]])


def draw_sheet(ax, plate, x, width, ys):
    n = len(plate.parts)
    top, edge = 163, PALETTE[plate.shade]
    ink = {"Silver": "#455666", "Gold": "#845311", "Blue": "#006991"}.get(plate.shade, edge)
    ax.add_patch(Rectangle((x, 169), 4.5, 4.5, fc=edge, ec="none"))
    text(ax, x + 7, 171.25, plate.name, 12, INK, True)
    text(ax, x + width, 171.25, f"{n} parts", 9, SUB, False, "right")
    ax.add_patch(Rectangle((x, ys), width, top - ys, fc="#F2F5F6", ec="none"))

    bounds = np.vstack([m.bounds[:, :2] for _, m in plate.bodies])
    center = (bounds.min(axis=0) + bounds.max(axis=0)) / 2
    scale = min((width - 9) / np.ptp(bounds[:, 0]), (top - ys - 14) / np.ptp(bounds[:, 1]))
    off = np.array([x + width / 2, (top + ys) / 2 + 3]) - scale * center
    text(ax, x, ys - 5, "PART", 7.6, SUB, True)
    text(ax, x + width, ys - 5, "HEIGHT (mm)", 7.6, SUB, True, "right")
    line(ax, (x, ys - 8), (x + width, ys - 8), RULE)
    for i, (part, (name, mesh)) in enumerate(zip(plate.parts, plate.bodies, strict=True)):
        number, label = name.split(" ", 1)
        poly = affinity.scale(projected(part, mesh), scale, scale, origin=(0, 0))
        shape(ax, poly, *off, edge + "33", ink, 0.65)
        a, b = mesh.bounds.mean(axis=0)[:2] * scale + off
        if label.startswith("Trigger"):
            lane = model.lane(-1 if label.endswith("front") else 1)
            for hole in (a - lane * scale, a + lane * scale):
                u = hole - off[0]
                cut = LineString([(u, poly.bounds[1]), (u, poly.bounds[3])]) & poly
                line(
                    ax,
                    (hole, cut.bounds[1] + off[1]),
                    (hole, cut.bounds[3] + off[1]),
                    "#9D4A00",
                    1.0,
                    ls=(0, (2, 1)),
                )
            a -= 10 * scale
        if max(mesh.extents[:2]) < 10 or label == "Axle and cord gauge":
            b -= mesh.extents[1] * scale / 2
            line(ax, (a, b), (a, b - 3), ink)
            b -= 4.35
        ax.add_patch(Circle((a, b), 2.65, fc=ink, ec="white", lw=0.6))
        text(ax, a, b, number, 6.6, "white", True, "center")
        y = ys - 12 - i * 6.7
        text(ax, x, y, number, 9, ink, True)
        text(ax, x + 8, y, label, 9.5)
        text(ax, x + width, y, f"{mesh.extents[2]:.1f}", 9, SUB, False, "right")


def maps(test, kits):
    MAPS.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(MAPS, metadata={"CreationDate": None, "Title": "MildCountry V2 plate maps"}) as pdf:
        for page, plates in enumerate([test, *kits], 1):
            fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
            ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), aspect="equal")
            ax.axis("off")
            title = "Fit check and #2 prototype" if page == 1 else f"#{page - 1}   {ACCENT[page - 1]}"
            text(ax, 10, 197, "MildCountry V2    /    " + title, 17, INK, True)
            text(ax, 287, 197, f"PLATE MAPS     {page} / 4", 9, SUB, True, "right")
            sub = (
                "Print the fit check first. Each test uses one PETG colour. Prototype parts keep matching #2 numbers and short axles have a 3 mm brim."
                if page == 1
                else "Print each plate once at 100%. The part numbers match the assembly viewer. Keep parts from different kits separate."
            )
            text(ax, 10, 187, sub, 10, SUB)
            line(ax, (10, 181), (287, 181), RULE)
            width = 285 / len(plates) - 8
            for i, plate in enumerate(plates):
                draw_sheet(ax, plate, 10 + i * (width + 8), width, 104 if page == 1 else 90)
            if page == 1:
                text(ax, 10, 46, "Hold gauge 05 with the small cord hole on the right.", 9.5, INK, True)
                text(
                    ax,
                    10,
                    39,
                    "From left, try the 5.9 mm seat, 6.1 mm spacer and 6.2 mm moving bore.",
                    9,
                    SUB,
                )
                text(ax, 10, 33, "Test the braid in the 1.8 mm hole and both trigger halves.", 9, SUB)
                text(
                    ax,
                    10,
                    27,
                    "Dashed lines show the cord paths. Keep the two halves in plate order.",
                    9,
                    SUB,
                )
                text(ax, 10, 21, "Dry-fit pin 04 through the back half into the guide slot.", 9, SUB)
            else:
                text(ax, 10, 38, "Trigger halves", 9.5, INK, True)
                text(ax, 10, 31, "Dashed lines mark the cord bores.", 9, SUB)
                text(
                    ax,
                    10,
                    25,
                    f"Front 03 spacing   {model.lane(-1) * 2:.1f} mm between centres.",
                    9,
                    SUB,
                )
                text(
                    ax,
                    10,
                    19,
                    f"Back 04 spacing    {model.lane(1) * 2:.1f} mm between centres.",
                    9,
                    SUB,
                )
                text(ax, 200, 38, "Axles 06 and 07", 9.5, INK, True)
                text(ax, 200, 31, "The project adds a 3 mm outer brim to each axle.", 9, SUB)
                text(ax, 200, 25, "For STL, add the brims in your slicer.", 9, SUB)
                text(ax, 200, 19, "Trim both rims before checking the fit.", 9, SUB)
            line(ax, (10, 13), (287, 13), RULE)
            text(ax, 10, 8, "Top views with the front edge below. Maps use different scales.", 8.5, SUB)
            text(ax, 287, 8, "TABLETOP TOY ONLY    /    NEVER LOAD OR CLIMB", 8, INK, True, "right")
            pdf.savefig(fig)


def complete_maps(beds):
    """Draw the three one-colour layouts using the same meshes as the STLs."""
    path = PRINTS / "complete" / "Part map.pdf"
    with PdfPages(
        path, metadata={"CreationDate": None, "Title": "MildCountry V2 complete STL plates"}
    ) as pdf:
        for size, plate in zip(ACCENT, beds, strict=True):
            fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
            ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 297), ylim=(0, 210), aspect="equal")
            ax.axis("off")
            text(ax, 11, 196, f"MildCountry V2    /    #{size}   {ACCENT[size]}", 17, INK, True)
            text(ax, 286, 196, f"SINGLE STL     {size} / 3", 9, SUB, True, "right")
            text(
                ax,
                11,
                186,
                "Print once at 100% in millimetres. Keep the supplied orientation. Sort the two handed stacks before removing the parts.",
                10,
                SUB,
            )
            line(ax, (11, 180), (286, 180), RULE)
            ax.add_patch(Rectangle((11, 24), 174, 149, fc="#F2F5F6", ec="none"))
            text(ax, 98, 19.5, "FRONT OF BED    /    TOP VIEW", 8, SUB, True, "center")
            text(ax, 195, 169, "17 printed parts", 12.5, INK, True)
            text(ax, 286, 169, "Height (mm)", 9, SUB, False, "right")
            line(ax, (195, 163), (286, 163), RULE)
            scale = 0.755
            offset = np.array([98, 89]) - 128 * scale
            for i, (part, (name, mesh)) in enumerate(zip(plate.parts, plate.bodies, strict=True)):
                number, label = name.split(" ", 1)
                ink = (
                    "#07645F"
                    if label.startswith("Left")
                    else "#264F93"
                    if label.startswith("Right")
                    else INK
                )
                geom = affinity.scale(projected(part, mesh), scale, scale, origin=(0, 0))
                shape(ax, geom, *offset, ink + "22", ink, 0.75)
                a, b = mesh.bounds.mean(axis=0)[:2] * scale + offset
                if label.startswith("Trigger"):
                    span = model.lane(-1 if label.endswith("front") else 1)
                    for u in (a - scale * span, a + scale * span):
                        line(ax, (u, b - 4.95), (u, b - 0.25), "#AA501F", 1.3, ls=(0, (2, 1)))
                    a -= 6
                if max(mesh.extents[:2]) < 10:
                    line(ax, (a, b + 3.5), (a, b + 7), ink)
                    b += 9.5
                ax.add_patch(Circle((a, b), 3.05, fc=ink, ec="white", lw=0.6))
                text(ax, a, b, number, 7.6, "white", True, "center")
                y = 158 - i * 6.33
                text(ax, 195, y, number, 9.1, ink, True)
                text(ax, 204, y, label, 9.5, ink)
                text(ax, 286, y, f"{mesh.extents[2]:.1f}", 9, SUB, False, "right")
            line(ax, (195, 51), (286, 51), RULE)
            text(ax, 195, 45, "0.20 mm layers   /   3 mm outer brim", 10, INK, True)
            text(ax, 195, 39, "Use three walls, 15% infill and no supports.", 9, SUB)
            text(ax, 195, 33, "Dashed lines mark the cord passages.", 9, SUB)
            text(ax, 195, 27, "Add four 0.8 mm cords and four elastic rings.", 9, SUB)
            line(ax, (11, 14), (286, 14), RULE)
            text(
                ax,
                11,
                9,
                "Part numbers match the 3D assembly guide. Each STL contains one complete set of printed parts.",
                8.5,
                SUB,
            )
            text(ax, 286, 9, "TABLETOP TOY ONLY    /    NEVER LOAD OR CLIMB", 8, INK, True, "right")
            pdf.savefig(fig)


def export(check=False):
    parts = {i: model.build(i) for i in ACCENT}
    beds = complete_stls(parts, check)
    test = [
        Plate("Fit check", "Black", numbered(gauge())),
        Plate("Prototype", "Black", numbered(model.prototype(), parts[2])),
    ]
    for sheet in test:
        produce(PRINTS / (sheet.name + ".3mf"), [sheet], check)
    kits = [kit_plates(i, parts[i]) for i in ACCENT]
    for i, plates in enumerate(kits, 1):
        project = PRINTS / f"#{i} {ACCENT[i]}" / f"MildCountry V2 {i}.3mf"
        produce(project, plates, check)
    if not check:
        complete_maps(beds)
        maps(test, kits)
