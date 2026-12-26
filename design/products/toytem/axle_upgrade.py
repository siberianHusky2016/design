"""Two-piece A1 axle replacement for the full family. Use white PETG in slot 1."""

import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

from design.components.printing import bambu
from design.core.geometry import mesh_of
from design.products.toytem import check_plate as qa
from design.products.toytem import export as a1

from .printing import plate_spec

CENTERS = {4: (108, 128), 5: (148, 128)}


def _layout(cam):
    # Use the installed kit's actual print poses: sleeve flange and cap
    # bearing face down. Both central axes are vertical.
    prints = cam.print_parts()
    parts = []
    for n, xy in CENTERS.items():
        name, color, body, support = prints[n - 1]
        assert color == "white" and not support
        mesh = mesh_of(body).apply_translation((*xy, 0))
        assert abs(mesh.bounds[0, 2]) < 1e-5
        assert np.allclose(mesh.bounds.mean(axis=0)[:2], xy, atol=1e-5)
        parts.append(a1.Part(f"{n:02} {name}", color, mesh, support))
    return parts


def _files(cam, parts):
    cfg = a1.profile(spec=plate_spec(cam, "shared"))
    cfg.update(print_sequence="by layer", first_layer_print_sequence=["1", "2"])
    title = f"Toytem V{cam.version} - Axle upgrade"
    jobs = [(part.label, part.body) for part in parts]
    files = bambu.project_files(
        [(title, cfg["filament_colour"][0], jobs)], title, profile=cfg
    )
    settings = ET.fromstring(files[bambu.MODEL_SETTINGS])
    sleeve, cap = settings.findall("object")
    bambu.metadata(sleeve, brim_type="auto_brim", brim_width=a1.BRIM)
    bambu.metadata(cap, brim_type="no_brim")
    files[bambu.MODEL_SETTINGS] = ET.tostring(
        settings, encoding="utf-8", xml_declaration=True
    )
    return files


def build(cam, path):
    """Write 04 and 05 once for all sizes, without any machine instructions."""
    path = Path(path)
    bambu.archive(path, _files(cam, _layout(cam)))
    return path


def _paths(path):
    """Read only deposited lines. Keep the brim separate from bearing geometry."""
    rows = {n: [] for n in CENTERS}
    ids = dict(enumerate(CENTERS, 1))
    x = y = z = width = 0
    number = None
    role = ""
    cfg = {}
    with path.open() as lines:
        for line in lines:
            if line.startswith("; MACHINE_END_GCODE_START"):
                break
            if line.startswith("; ") and " = " in line:
                key, value = line[2:].rstrip("\n").split(" = ", 1)
                cfg[key] = value
            elif line.startswith("; start printing object, unique label id:"):
                number = ids[int(line.split(":")[1])]
            elif line.startswith("; stop printing object"):
                number = None
            elif line.startswith("; FEATURE:"):
                role = line.split(":")[1].strip()
            elif line.startswith("; LINE_WIDTH:"):
                width = float(line.split(":")[1])
            elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                fields = {k: float(v) for k, v in qa.FIELDS.findall(line.split(";")[0])}
                xx, yy, z = fields.get("X", x), fields.get("Y", y), fields.get("Z", z)
                if number and fields.get("E", 0) > 0 and (xx, yy) != (x, y):
                    assert line.startswith("G1 ") and width > 0, line
                    rows[number].append((x, y, xx, yy, z, width, role == "Brim"))
                x, y = xx, yy
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == "0.4"
    assert cfg["print_sequence"] == "by layer" and cfg["layer_height"] == "0.2"
    assert cfg["use_relative_e_distances"] == "1" and cfg["enable_support"] == "0"
    assert cfg["filament_type"].split(";")[0] == "PETG"
    return {n: np.asarray(paths) for n, paths in rows.items()}


def check(cam, slice_dir, project=None):
    """Verify the upgrade project and the actual paths for each axle part."""
    if not __debug__:
        raise RuntimeError("Axle checks require assertions. Run Python without -O.")
    parts = _layout(cam)
    if project is not None:
        expected = _files(cam, parts)
        with ZipFile(project) as archive:
            assert set(archive.namelist()) == set(expected)
            for name, data in expected.items():
                assert archive.read(name) == (
                    data.encode() if isinstance(data, str) else data
                ), name
    folder = Path(slice_dir)
    result = json.loads((folder / "result.json").read_text())
    assert result["return_code"] == 0
    (plate,) = result["sliced_plates"]
    assert not plate["warning_message"] and plate["filament_change_times"] == 0
    assert [f["id"] for f in plate["filaments"]] == [1]
    assert [o["name"] for o in plate["objects"]] == [p.label for p in parts]
    assert not any(role.startswith("Support") for role in plate["feature_type_times"])
    paths = _paths(folder / "plate_1.gcode")
    readings = {}
    for part in parts:
        n = int(part.label[:2])
        rows = paths[n]
        brim = rows[rows[:, 6] == 1]
        assert bool(len(brim)) == (n == 4), (part.label, "wrong brim placement")
        if len(brim):
            assert np.allclose(brim[:, 4], 0.2)
            radii = np.linalg.norm(brim[:, :4].reshape(-1, 2) - CENTERS[n], axis=1)
            # A ring outside the small face holds the upright sleeve down.
            assert radii.max() > part.body.extents[0] / 2 + 2.5
            assert radii.min() > cam.axle_spec.head_radius
            assert (
                radii.max() + brim[:, 5].max() / 2
                < parts[1].body.bounds[0, 0] - CENTERS[4][0] - 5
            )
        body = rows[rows[:, 6] == 0]
        lo, hi = part.body.bounds
        xy = body[:, :4].reshape(-1, 2)
        assert (xy >= lo[:2] - 0.01).all() and (xy <= hi[:2] + 0.01).all()
        layers = np.unique(body[:, 4])
        assert np.array_equal(layers, np.arange(1, len(layers) + 1) / 5)
        assert abs(layers[-1] - hi[2]) <= 0.101, (
            part.label,
            "incorrect height",
            layers[-1],
            hi[2],
        )
        readings[n] = qa.check_axle(part, body, cam.axle_spec)
    qa.check_axle_stack(readings, cam.axle_spec)
    print("04 and 05 · white PETG, brim on sleeve only, no support or color changes.")
