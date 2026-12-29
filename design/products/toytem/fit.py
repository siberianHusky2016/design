"""Two working spirals and matching inner-lobe seat samples on one A1 plate."""

import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as sh
from shapely import affinity, box

from design.components.printing import bambu
from design.core.geometry import mesh_of
from design.products.toytem import check_plate as qa
from design.products.toytem import export as a1

from .interfaces import SLEEVE_R, THICK
from .parts import spring
from .parts.geometry import cut, rot
from .printing import plate_spec

# Coordinates of each axle center. Each spring sits in front of its sample.
CENTERS = {6: (103, 106), 7: (153, 106), 8: (103, 147), 10: (153, 147)}


def _layout(cam, pair_only=False):
    prints = cam.print_parts()
    # Leave the real bore, tread and complete pocket surround. On Blue the
    # pocket is in the heel, so the second strip follows its rotated seat.
    keep = box(-6, -6, 6, 25) | affinity.rotate(
        box(-4.8, 0, 4.8, 25), cam.clock_deg, origin=(0, 0)
    )
    socket = affinity.rotate(
        spring.tip_socket(cam.spring_spec), cam.clock_deg, origin=(0, 0)
    )
    assert keep.contains(socket.buffer(1.15))
    parts = {}
    for n, center in CENTERS.items():
        if pair_only and n not in (6, 7):
            continue
        name, color, body, support = prints[n]
        assert color == "white" and not support
        if n in (8, 10):
            # Front parts print reflected across Y. Keep the pocket on the bed.
            mask = affinity.scale(keep, yfact=-1, origin=(0, 0)) if n == 8 else keep
            body = body ^ cut(mask, -1, THICK + 1)
            name += " - fit sample only"
        mesh = mesh_of(body).apply_translation((*center, 0))
        assert abs(mesh.bounds[0, 2]) < 1e-5
        part = a1.Part(f"{n:02} {name}", color, mesh, False)
        assert all(
            part.footprint.distance(other.footprint) > 5 for other in parts.values()
        )
        parts[n] = part
    return parts


def _files(cam, parts):
    # The optional solid samples add cooling time between the small tab layers.
    cfg = a1.profile(spec=plate_spec(cam, "shared"))
    cfg.update(
        print_sequence="by layer", first_layer_print_sequence=["1", "2"], brim_width="0"
    )
    jobs = [(part.label, part.body) for part in parts.values()]
    if parts.keys() == {6, 7}:
        title = cam.title
        for key in ("filament_colour", "default_filament_colour"):
            cfg[key] = [cam.spec.color, *cfg[key][1:]]
    else:
        title = f"{cam.title} - Spring fit"
    return bambu.project_files(
        [(title, cfg["filament_colour"][0], jobs)], title, profile=cfg
    )


def build(cam, path, *, pair_only=False):
    """Write a project, never machine instructions. Use PETG in slot one."""
    path = Path(path)
    bambu.archive(path, _files(cam, _layout(cam, pair_only)))
    return path


def _paths(path):
    """Positive extrusion only, grouped by Studio's sequential model IDs."""
    ids = {i: n for i, n in enumerate(CENTERS, 1)}
    rows = {n: [] for n in CENTERS}
    number = None
    x = y = z = width = 0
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
            elif line.startswith("; LINE_WIDTH:"):
                width = float(line.split(":")[1])
            elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                fields = {k: float(v) for k, v in qa.FIELDS.findall(line.split(";")[0])}
                xx, yy, z = fields.get("X", x), fields.get("Y", y), fields.get("Z", z)
                if number and fields.get("E", 0) > 0 and (xx, yy) != (x, y):
                    assert line.startswith("G1 ") and width > 0, line
                    rows[number].append((x, y, xx, yy, z, width))
                x, y = xx, yy
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == "0.4"
    assert cfg["print_sequence"] == "by layer" and cfg["layer_height"] == "0.2"
    assert cfg["use_relative_e_distances"] == "1" and cfg["brim_type"] == "no_brim"
    return {n: np.asarray(paths) for n, paths in rows.items()}


def _beads(rows):
    segments = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
    return sh.union_all(sh.buffer(segments, rows[:, 5] / 2))


def _seat(cam, paths, number):
    """Compare every tab layer against the open layers of its matching seat."""
    spec = cam.spring_spec
    socket = affinity.rotate(spring.tip_socket(spec), cam.clock_deg, origin=(0, 0))
    lobe = paths[number]
    near = sh.dwithin(sh.linestrings(lobe[:, :4].reshape(-1, 2, 2)), socket, 1.25)
    seat = lobe[near & (lobe[:, 4] <= spring.POCKET_DEPTH)]
    for z in np.arange(0.2, spring.POCKET_DEPTH, 0.2):
        layer = _beads(seat[np.isclose(seat[:, 4], z)])
        holes = (
            sh.Polygon(r) for island in sh.get_parts(layer) for r in island.interiors
        )
        assert any(
            h.contains(socket.centroid) and 0.6 < h.area / socket.area < 1.5
            for h in holes
        ), (number, z, "Broken rim or closed socket")
    tab = _tab(cam, paths, number)
    gap = tab.distance(_beads(seat))
    assert gap > 0, (number, "Tab touches seat wall")
    print(f"{number:02} · closed pocket, projected tab clearance {gap:.3f} mm.")


def _tab(cam, paths, number):
    """Also check every printed tab layer against CAD for a replacement pair."""
    spec = cam.spring_spec
    socket = affinity.rotate(spring.tip_socket(spec), cam.clock_deg, origin=(0, 0))
    n = 6 if number == 8 else 7
    tab = paths[n][paths[n][:, 4] > spring.HUB_DEPTH].copy()
    tab[:, :4] = (
        tab[:, :4].reshape(-1, 2) @ rot(cam.clock_deg - spec.preload).T
    ).reshape(-1, 4)
    assert len(tab), (n, "Missing tab")
    for z in np.unique(tab[:, 4]):
        section = _beads(tab[tab[:, 4] == z])
        assert section.geom_type == "Polygon" and socket.contains(section), (n, z)
        assert section.area > 0.5 * spring.tip_key(spec).area, (n, z, "Missing pilot")
    return _beads(tab)


def check(cam, slice_dir, project=None, *, pair_only=False):
    """Check the saved project and offline slice before the finger-fit test."""
    if not __debug__:
        raise RuntimeError("Fit checks require assertions. Run Python without -O.")
    parts = _layout(cam, pair_only)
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
    assert [obj["name"] for obj in plate["objects"]] == [
        p.label for p in parts.values()
    ]
    assert not any(
        role.startswith(("Brim", "Support")) for role in plate["feature_type_times"]
    )
    paths = _paths(folder / "plate_1.gcode")
    for n, part in parts.items():
        row = paths[n]
        lo, hi = part.body.bounds
        xy = row[:, :4].reshape(-1, 2)
        assert (xy >= lo[:2] - 0.01).all() and (xy <= hi[:2] + 0.01).all()
        assert np.array_equal(
            np.unique(row[:, 4]), np.arange(1, round(hi[2] * 5) + 1) / 5
        )
        row[:, :4] -= np.tile(CENTERS[n], 2)
        segments = sh.linestrings(row[:, :4].reshape(-1, 2, 2))
        assert (sh.distance(segments, sh.Point(0, 0)) - row[:, 5] / 2).min() > SLEEVE_R
        if part.spring:
            qa.check_spring(part, row, cam.spring_spec)
        if n in (6, 8):
            row[:, [1, 3]] *= -1
    for n in (8, 10):
        if n in parts:
            _seat(cam, paths, n)
        else:
            _tab(cam, paths, n)
