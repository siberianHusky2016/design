"""A1 joint trial and individual solids for one experimental Gold #2.

Only the local A1 process settings are imported from the existing Toytem fit
project. Rebuilding with its own previous A1 file also works without Toytem.
"""

import json
import re
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import trimesh
from shapely.geometry import box

import mechanism as a

# isort: split
from cams.Toytem.src import bambu_project as bp
from shared.cams.model import mesh_of
from shared.cams.verify import check_handedness, check_spacing, load_plate

HERE = Path(__file__).resolve().parent
BENCH = HERE / "Cable test A1.3mf"
TEST_STL = HERE / "Cable test.stl"
SMALL = HERE / "Joint trial A1.3mf"
SNAP = HERE / "Snap test A1.3mf"
UPGRADE = HERE / "Gold 2 fastener upgrade A1.3mf"
FULL = HERE / "Gold 2 prototype A1.3mf"
SAMPLE = HERE / "Joint trial.stl"
LOOSE = HERE / "Gold 2 individual STLs.zip"
COLORS = ["#282A2E", "#B1BAC2", "#F5AC15"]
LAYOUT = [
    (
        "01 Graphite",
        {1: (128, 183), 2: (128, 111), 3: (128, 59), 4: (73, 111), 8: (183, 111)},
    ),
    ("02 Silver", {5: (108, 145), 7: (108, 112), 9: (148, 145), 11: (148, 112)}),
    ("03 Gold", {6: (95, 128), 10: (161, 128)}),
]
TEST = [("Joint trial", {1: (128, 176), 2: (128, 126), 3: (128, 76)})]


def trial_stem():
    """Retain both stop faces and the real clip, omit the grip and paint."""
    y = a.bottom(a.m.SIZES[2])
    part = a.build(2)[0]
    short = part.solid ^ a.prism(box(-12, y - 10, 12, 0), 12, -0.3)
    short += a.prism(box(-2.5, y - 10, 2.5, y - 1), 1, a.m.WIDTH - 1)
    return replace(part, solid=short, name="Short rail")


def on_bed(p, x, y, angle=0):
    """Place a single component without changing its print face or handedness."""
    mesh = mesh_of(p.solid)
    if np.linalg.det(p.matrix[:3, :3]) < 0:
        mesh.apply_transform(np.diag([-1.0, 1.0, 1.0, 1.0]))
    if angle:
        mesh.apply_transform(a.pose(a=angle))
    mesh.apply_translation(
        [x, y, 0] - np.r_[mesh.bounds.mean(axis=0)[:2], mesh.bounds[0, 2]]
    )
    check_handedness(mesh.vertices, p)
    return mesh


def bodies(sample):
    parts = a.build(2)[:11]
    if sample:
        parts[0] = trial_stem()
    plates = []
    layout = TEST if sample else LAYOUT
    for color, (title, positions) in zip(COLORS[: len(layout)], layout, strict=True):
        models = []
        for number, (x, y) in positions.items():
            p = parts[number - 1]
            mesh = on_bed(p, x, y, 90 if number == 1 else 0)
            models.append((f"{number:02} {p.name}", mesh))
        check_spacing(models)
        plates.append((title, color, models))
    return plates


def bench_parts():
    """Three inexpensive prints. The two samples preserve production bed axes."""
    gauge = a.prism(box(0, -6, a.BLANK, 6), 2.4)
    # Shallow 1 mm track. The transverse recesses expose the wire to a pen.
    gauge -= a.prism(box(-1, -0.5, a.BLANK + 1, 0.5), 1, 2.0)
    for i, x in enumerate(a.cable_marks()):
        gauge -= a.prism(box(x - 0.45, -5, x + 0.45, 5), 1.4, 1.2)
        label = "L" if i < 2 else "T"
        gauge -= a.prism(a.m.label(label, 4, 2.5, 3.3, 0.72), 0.85, 1.8).translate(
            (x - 4, 3.1, 0)
        )
    # Physical samples use the same port tools as the printed lobe and trigger.
    spec = a.m.SIZES[2]
    cut = a.prism(box(-5.4, -3.9, 5.4, 3.9), 7).transform(a.lobe_tool(spec)[:3])
    coupon = a.lobe(spec) ^ cut
    wing = a.trigger() ^ a.prism(box(a.LEVEL - 6, -9, a.LEVEL + 6, 4), 2 * a.m.TRIGGER)
    plate = []
    for name, solid, x, y in [
        ("180 mm wire marking guide", gauge, 128, 137),
        ("Lobe saddle", coupon, 110, 112),
        ("Trigger saddles", wing, 146, 112),
    ]:
        body = mesh_of(solid)
        assert body.is_volume and body.body_count == 1
        body.apply_translation(
            [x, y, 0] - np.r_[body.bounds.mean(axis=0)[:2], body.bounds[0, 2]]
        )
        plate.append((name, body))
    check_spacing(plate)
    return [("Cable test", COLORS[0], plate)]


def settings():
    previous = a.ROOT / "cams/Toytem/prints/Red-2-Oxide/Thumb-fit A1.3mf"
    with ZipFile(SMALL if SMALL.exists() else previous) as archive:
        cfg = json.loads(archive.read(bp.SETTINGS))
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == ["0.4"]
    assert cfg["filament_type"] == ["PETG"] * 3 and cfg["enable_support"] == "0"
    cfg.update(filament_colour=COLORS, extruder_colour=COLORS[:1])
    return json.dumps(cfg, sort_keys=True, ensure_ascii=False)


def project(path, plates, cfg):
    with TemporaryDirectory() as tmp:
        base = Path(tmp) / "study.3mf"
        bp.write_project(base, plates, "MildCountry V2 study - " + path.stem)
        with ZipFile(base) as src, ZipFile(path, "w", ZIP_DEFLATED) as out:
            for n in src.namelist():
                data = src.read(n)
                if n == bp.SETTINGS:
                    data = cfg
                out.writestr(ZipInfo(n), data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read("3D/3dmodel.model"))
        components = {o.get("id"): o for o in root.findall(".//{*}object")}
        rows = [
            (j, n, mesh) for j, (_, _, pairs) in enumerate(plates) for n, mesh in pairs
        ]
        for item, (j, n, mesh) in zip(root.findall(".//{*}item"), rows, strict=True):
            link = components[item.get("objectid")].find(".//{*}component")
            obj = components[link.get("objectid")]
            assert obj.get("name") == n and int(obj.get("pindex")) == j
            mat = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3)
            v = np.asarray(
                [[float(e.get(q)) for q in "xyz"] for e in obj.iterfind(".//{*}vertex")]
            )
            f = [
                [int(e.get(q)) for q in ("v1", "v2", "v3")]
                for e in obj.iterfind(".//{*}triangle")
            ]
            placed = v @ mat[:3] + mat[3] - [*bp.ORIGINS[j], 0]
            assert np.allclose(
                placed, mesh.vertices, atol=2e-6, rtol=0
            ) and np.array_equal(f, mesh.faces)
        print(path.name, len(rows), "placed solids verified")


def snap_sample():
    """The full seating faces, arms and socket in their actual print orientations."""
    parts = a.build(2)
    y = a.top(a.m.SIZES[2])
    # Retain 12 mm of rail as a grip and 5 mm beyond the window on the bridge.
    cut = a.prism(box(-20, y - 12, 20, y + 37), 12, -0.5)
    bodies = []
    for i, (x, y_pos, angle) in enumerate(((128, 145, -90), (128, 114, 0))):
        mesh = mesh_of(parts[i].solid ^ cut)
        if angle:
            mesh.apply_transform(a.pose(a=angle))
        mesh.apply_translation(
            [x, y_pos, 0] - np.r_[mesh.bounds.mean(axis=0)[:2], mesh.bounds[0, 2]]
        )
        assert mesh.is_volume and mesh.body_count == 1
        bodies.append((parts[i].name + " sample", mesh))
    check_spacing(bodies)
    return [("Clip fit", COLORS[0], bodies)]


def export():
    cfg = settings()
    project(SNAP, snap_sample(), cfg)
    bench = bench_parts()
    project(BENCH, bench, cfg)
    test = trimesh.util.concatenate([p for _, p in bench[0][2]])
    test.export(TEST_STL)
    assert np.allclose(
        load_plate(TEST_STL, 3).triangles, test.triangles, atol=3e-5, rtol=0
    )
    trial = bodies(True)
    project(SMALL, trial, cfg)
    sample = trimesh.util.concatenate([p for _, p in trial[0][2]])
    sample.export(SAMPLE)
    assert np.allclose(
        load_plate(SAMPLE, 3).triangles, sample.triangles, atol=3e-5, rtol=0
    )
    complete = bodies(False)
    project(FULL, complete, cfg)
    # The four parts for a conversion fit on one bed with the same orientation.
    positions = {"01": (128, 159), "02": (128, 92), "07": (83, 92), "11": (173, 92)}
    upgrade = []
    for _, _, models in complete[:2]:
        for name, mesh in models:
            if name[:2] in positions:
                x, y = positions[name[:2]] - mesh.bounds.mean(axis=0)[:2]
                upgrade.append((name, mesh.copy().apply_translation((x, y, 0))))
    assert len(upgrade) == 4
    check_spacing(upgrade)
    project(UPGRADE, [("Snap stem and 6-32 forks", COLORS[0], upgrade)], cfg)
    meshes = {n: mesh for _, _, pairs in complete for n, mesh in pairs}
    with ZipFile(LOOSE, "w", ZIP_DEFLATED) as z:
        for name, mesh in sorted(meshes.items()):
            body = mesh.copy()
            body.apply_translation(-np.r_[body.bounds.mean(axis=0)[:2], 0])
            z.writestr(
                ZipInfo(name + ".stl"),
                body.export(file_type="stl"),
                compress_type=ZIP_DEFLATED,
            )
        if (HERE / "README.md").exists():
            notes = (HERE / "README.md").read_text()
            notes = re.sub(r"!\[[^\]]+\]\([^)]+\)", "", notes)
            notes = re.sub(r"\[([^\]]+)\]\((?!https?://)[^)]+\)", r"\1", notes)
            intro = "This archive contains eleven individual Gold #2 STLs, the wire diagram, clip and cable test projects and shopping list. The full package also includes the viewer, assembly renders, joint trial and three-plate project.\n\n"
            z.writestr(
                ZipInfo("Study notes.md"), intro + notes, compress_type=ZIP_DEFLATED
            )
        for document in (
            "SHOPPING.md",
            "Wire guide.png",
            "Cable test A1.3mf",
            SNAP.name,
        ):
            if (HERE / document).exists():
                data = (HERE / document).read_bytes()
                if document.endswith(".md"):
                    data = data.replace(b"(README.md)", b"(Study%20notes.md)")
                z.writestr(ZipInfo(document), data, compress_type=ZIP_DEFLATED)
    with ZipFile(LOOSE) as z:
        assert z.testzip() is None and len(meshes) == 11
        for name, mesh in meshes.items():
            body = trimesh.load_mesh(BytesIO(z.read(name + ".stl")), file_type="stl")
            assert (
                body.is_volume
                and body.body_count == 1
                and abs(body.bounds[0, 2]) < 1e-6
            )
            assert np.allclose(
                body.triangles + np.r_[mesh.bounds.mean(axis=0)[:2], 0],
                mesh.triangles,
                atol=3e-5,
                rtol=0,
            ), name
    print("Both clip samples, both trial STLs and eleven individual pieces verified.")


def bundle():
    paths = [BENCH, TEST_STL, SMALL, SAMPLE, FULL, UPGRADE, LOOSE, SNAP] + [
        HERE / f
        for f in (
            "study.html",
            "README.md",
            "joint.png",
            "overview.png",
            "SHOPPING.md",
            "Wire guide.png",
        )
    ]
    path = HERE / "MildCountry V2 - Gold study.zip"
    with ZipFile(path, "w") as archive:
        for file in paths:
            archive.writestr(
                ZipInfo(file.name), file.read_bytes(), compress_type=ZIP_DEFLATED
            )
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        for file in paths:
            assert file.read_bytes() == archive.read(file.name)
    print(path.name, "verified", len(paths), "files")


if __name__ == "__main__":
    export()
    bundle()
