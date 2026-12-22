"""Build and check Toytem #2 Red Oxide. Never sends a job to a printer."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np

from .. import oxide_project as studio
from . import OUTPUT, VIEWS, access, model, part_map, plates, sample, validation, viewer

BLACK = OUTPUT / "01 Black A1.3mf"
STLS = OUTPUT / "Toytem-Red-Oxide-STLs.zip"
TRIAL = OUTPUT / "Thumb-fit A1.3mf"
BUNDLE = OUTPUT / "Toytem-Red-Oxide.zip"
REFERENCES = ("Toytem-Red.html", "full.png", "details.png", "thumb.png", "explode.png")


def verify_project(path, files, labels):
    """Check names, topology and bed positions of every 3MF part against the STL."""
    with ZipFile(path) as z:
        assert z.testzip() is None
        root = ET.fromstring(z.read("3D/3dmodel.model"))
        settings = json.loads(z.read(studio.bp.SETTINGS))
        objects = ET.fromstring(z.read(studio.OBJECTS))
    assert settings["printer_settings_id"] == studio.PRINTER
    assert settings["layer_height"] == "0.2"
    assert settings["filament_type"] == ["PETG"] * len(files)
    assert settings["filament_colour"] == list(studio.COLORS[: len(files)])
    trial = path == TRIAL
    if path == BLACK:
        assert labels == [list(plates.LAYOUT[0])]
        assert any(
            e.get("key") == "plater_name" and e.get("value") == studio.PLATES[0]
            for e in objects.find("plate").findall("metadata")
        )
    assert len(objects.findall("plate")) == len(files)
    supported = set()
    for obj in objects.findall("object"):
        meta = {v.get("key"): v.get("value") for v in obj.findall("metadata")}
        if meta["name"] in studio.UPRIGHT:
            assert meta["support_on_build_plate_only"] == "1"
            critical = trial or meta["name"] == "Thumb saddle"
            assert (meta.get("support_critical_regions_only") == "1") == critical
            assert meta["brim_type"] == "outer_only" and meta["brim_width"] == "6"
        if meta.get("enable_support") == "1":
            supported.add(meta["name"])
    assert supported == (studio.UPRIGHT if trial else plates.SUPPORTED)
    assert root.get("unit") == "millimeter"
    objects = {o.get("id"): o for o in root.findall("{*}resources/{*}object")}
    items = root.findall("{*}build/{*}item")
    assert len(items) == sum(map(len, labels))
    i = 0
    for plate, (stl, names) in enumerate(zip(files, labels, strict=True)):
        origin = (*studio.bp.ORIGINS[plate], 0)
        for label, mesh in studio._bodies(stl, stl.stem, names):
            item = items[i]
            i += 1
            obj = objects[item.get("objectid")]
            part = objects[obj.find("{*}components/{*}component").get("objectid")]
            assert part.get("name") == label and int(part.get("pindex")) == plate
            matrix = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3)
            body = part.find("{*}mesh")
            vertices = np.array(
                [[float(v.get(c)) for c in "xyz"] for v in body.find("{*}vertices")]
            )
            faces = np.array(
                [
                    [int(f.get(c)) for c in ("v1", "v2", "v3")]
                    for f in body.find("{*}triangles")
                ]
            )
            assert np.array_equal(mesh.faces, faces), label
            world = vertices @ matrix[:3] + matrix[3] - origin
            assert np.allclose(world, mesh.vertices, atol=1e-5, rtol=0), label
    print(path.name, "matches all", i, "STL bodies and bed positions")


def bundle(outputs, rebuild):
    files = {p.name: p.read_bytes() for p in outputs}
    files["SHOPPING.md"] = (OUTPUT / "SHOPPING.md").read_bytes()
    files["Parts.svg"] = (OUTPUT / "Parts.svg").read_bytes()
    files["README.md"] = (
        (OUTPUT / "README.md")
        .read_bytes()
        .replace(b"../../docs/red-v2/visuals/", b"Views/")
    )
    for name in REFERENCES:
        files["Views/" + name] = (VIEWS / name).read_bytes()
    archive(BUNDLE, files, rebuild)


def archive(path, files, rebuild):
    if rebuild:
        with ZipFile(path, "w") as z:
            for name, payload in files.items():
                z.writestr(ZipInfo(name), payload, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        assert not z.testzip() and set(z.namelist()) == set(files)
        for name, payload in files.items():
            assert z.read(name) == payload, name
    print(path.name, len(files), "verified entries")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate the existing outputs without rewriting them.",
    )
    parser.add_argument(
        "--slice-dir",
        type=Path,
        help="Check the A1 projects locally using Bambu Studio.",
    )
    args = parser.parse_args()
    rebuild = not args.check
    files, names = plates.export(rebuild)
    coupon = sample.export(rebuild)
    spare = plates.spare_clip(rebuild)
    trial_names = [[name for name, *_ in sample.gauge()]]
    if rebuild:
        studio.write_project(plates.PROJECT, files, names, supported=plates.SUPPORTED)
        studio.write_project(BLACK, files[:1], names[:1], supported=plates.SUPPORTED)
        studio.write_project(TRIAL, [coupon], trial_names)
        viewer.save(model.meshes(), VIEWS / "Toytem-Red.html")
        part_map.export()
    verify_project(plates.PROJECT, files, names)
    verify_project(BLACK, files[:1], names[:1])
    verify_project(TRIAL, [coupon], trial_names)
    access.verify()
    validation.verify()
    if args.slice_dir:
        for project, subdir, counts in (
            (BLACK, "black", [5]),
            (plates.PROJECT, "kit", [5, 6, 4]),
            (TRIAL, "sample", [3]),
        ):
            result = studio.slice_project(project, args.slice_dir / subdir)
            sliced = result["sliced_plates"]
            assert [len(plate["objects"]) for plate in sliced] == counts
            for plate in sliced:
                for warning in plate["archive_warnings"]:
                    print(project.name, "plate", plate["id"], "Studio warning", warning)
                assert not plate["warning_message"], plate["warning_message"]
                assert bool(plate["feature_type_times"].get("Support")) == (
                    plate["id"] == 1
                )
                print(
                    subdir,
                    plate["id"],
                    round(plate["total_predication"]),
                    "s",
                    round(plate["filaments"][0]["total_used_g"], 2),
                    "g",
                )
    archive(STLS, {p.name: p.read_bytes() for p in files}, rebuild)
    bundle([plates.PROJECT, BLACK, *files, TRIAL, coupon, spare], rebuild)


if __name__ == "__main__":
    main()
