"""Build the self-contained review from the V3.10 assembly and the fixed reference."""

import gzip
import json
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline

from shared.cams.comparison.build import REFS, Geometry, b64, reference
from shared.cams.paths import SHARED, TOYTEM

from . import lines
from . import model as m
from .spring import DEPTH, PRELOAD, free_outline

HERE = Path(__file__).resolve().parent
OUT = TOYTEM / "docs/v3/index.html"
STEPS = 44


def mesh(solid):
    data = solid.to_mesh()
    return trimesh.Trimesh(data.vert_properties[:, :3], data.tri_verts, process=False)


def paint_recesses(geometry, obj, name):
    """The optional paint preview applies only to the thumb lettering."""
    if name != "Frame":
        return None
    x, y, z = obj.triangles.transpose(2, 0, 1)
    region = np.all((abs(z) < 10) & (abs(x) < 1.40) & (y < -130), axis=1)
    candidates = np.flatnonzero(region & (obj.face_normals[:, 1] > 0.5))
    floor = m.thumb_y(z[candidates]) + m.LETTER_LAND
    ids = candidates[np.all(abs(y[candidates] - floor) < 0.03, axis=1)]
    assert len(ids), "Check the lettering on the inside of the thumb arch"
    return geometry.shape(obj.submesh([ids], append=True))


def spring_view(geometry, pose):
    """Expose the lobe key and the tab on the opposite face of the spring."""
    free = free_outline()
    x0, y0, z0, x1, y1, z1 = free.bounding_box()
    mid = z1 - DEPTH / 2
    solids = {name: obj for name, _, obj, _ in pose}
    # Isolate the actual projecting sections. The tip tab engages a recess
    # in the inner lobe, behind the blade when seen from the screw side.
    drivers = {}
    for name, key, start, end in (
        ("outer", "Front outer lobe", z1 - DEPTH + 0.05, z1 - 0.05),
        ("inner", "Spring · Front", z0, z1 - DEPTH - 0.7),
        ("sleeve", "Axle sleeve", z1 - DEPTH, z1),
    ):
        part = (
            solids[key].trim_by_plane((0, 0, 1), start).trim_by_plane((0, 0, -1), -end)
        )
        assert not part.is_empty(), f"Check the front {name} section"
        drivers[name] = geometry.shape(mesh(part))
    contours = [np.round(path, 3).tolist() for path in free.slice(mid).to_polygons()]
    return {
        "free": geometry.shape(mesh(free)),
        "contours": contours,
        "drivers": drivers,
        "preload": PRELOAD,
        "z": mid,
        "radius": max(abs(x0), abs(x1), abs(y0), abs(y1)),
    }


def positions():
    """Sample all allowed pull pairs, including both exact tilt limits.

    An even tilt index makes a half-stroke demo possible at the exact
    angular limit. Distribute the last two increments to reach both stops.
    """
    limit = m.RADIUS * np.sin(np.radians(m.MAX_TILT))
    steps = 2 * int(np.ceil(limit * STEPS / m.STROKE))
    before_stop = (steps - 2) * m.STROKE / (2 * STEPS)
    assert 0 < steps < STEPS and (STEPS - steps) % 2 == 0
    for left in range(STEPS + 1):
        for right in range(max(0, left - steps), min(STEPS, left + steps) + 1):
            delta = left - right
            d = abs(delta) * m.STROKE / (2 * STEPS)
            if abs(delta) > steps - 2:
                d = before_stop + (limit - before_stop) * (abs(delta) - steps + 2) / 2
            short = (m.STROKE - 2 * d) * min(left, right) / (STEPS - abs(delta))
            tilt = np.sign(delta) * np.degrees(np.arcsin(d / m.RADIUS))
            yield left, right, (short + d) / m.STROKE, tilt


def pair_data(solids):
    """Store centerlines instead of a separate tube mesh for every tilted pose."""
    states, points, labels = {}, [], []
    contours = []
    # Both lobe diagrams are sections through the actual print, on the same axes.
    for label in ("inner", "outer"):
        lobe = solids[f"Front {label} lobe"]
        mid = lobe.bounding_box()[5] - m.THICK / 2
        contours.append(
            [
                np.round(path, 3).tolist()
                for path in lobe.slice(mid).simplify(0.035).to_polygons()
            ]
        )
    for left, right, t, tilt in positions():
        inner, outer = m.angles(t, tilt, 1)
        bounds = [
            solids[f"Front {label} lobe"].rotate((0, 0, deg)).bounding_box()
            for label, deg in (("inner", -inner), ("outer", outer))
        ]
        lo = min(b[0] for b in bounds)
        hi = max(b[3] for b in bounds)
        assert abs(tilt) <= m.tilt_limit(t) + 1e-6
        assert abs(hi - lo - m.pair_span(t, tilt, 1)) < 0.002
        travel = m.pin_travel(t, tilt, 1)
        assert -1e-6 <= travel <= m.STROKE + 1e-6
        record = [m.STROKE * t, tilt, inner, outer, lo, hi, travel]
        states[f"{left}/{right}"] = [len(points), *np.round(record, 6).tolist()]
        sample, names = [], []
        for j, (_, row) in enumerate(m.ROWS):
            for key, path in lines.route(t, j, side=1, tilt=tilt).items():
                names.append(
                    [
                        f"{row} {key}",
                        len(sample),
                        len(path),
                        lines.WIRE if key == "wire" else lines.CRIMP[0],
                    ]
                )
                sample.extend(path)
        if labels:
            assert labels == names, "Wire topology changed within the tilt range"
        else:
            labels = names
        points.append(sample)
    # The two sides differ only by Z reflection and slider order.
    for left, right, t, tilt in positions():
        rear = states[f"{right}/{left}"]
        assert np.allclose(m.angles(t, tilt, -1), rear[3:5], atol=1e-5)
        assert np.isclose(m.pin_travel(t, tilt, -1), rear[7], atol=1e-5)
    packed = np.rint(np.array(points) * 100)
    assert np.all(np.isfinite(packed)) and np.abs(packed).max() < 32767
    return {
        "states": states,
        "contours": contours,
        "paths": b64(packed.astype("<i2").tobytes()),
        "stride": packed.shape[1],
        "wires": labels,
    }


def printed_colors(pose):
    """Separate filament volumes while retaining the same assembled surfaces."""
    for name, color, solid, explode in pose:
        if name == "Trigger logo cover":
            # Use the registered print solids for the face. Both materials
            # have one assembly transform and one exploded-view displacement.
            base, inlay = m.cover_base(), m.logo_inlay()
            assert abs(base.volume() + inlay.volume() - solid.volume()) < 1e-4
            assert len(inlay.decompose()) == 3
            assert abs(base.bounding_box()[3] - inlay.bounding_box()[3]) < 1e-5
            yield name, color, base, explode
            yield "Trigger logo inlay", m.WHITE, inlay, explode
            continue
        if name != "Frame":
            yield name, color, solid, explode
            continue
        trim = m.stem_trim()
        patches = [patch.bounding_box() for patch in trim.decompose()]
        faces = {(box[0] + box[3] > 2 * m.RAIL_X, box[2] > 0) for box in patches}
        assert len(faces) == 4, "Each upper rail needs two faces"
        base = solid - trim
        assert abs(base.volume() + trim.volume() - solid.volume()) < 0.01
        yield name, color, base, explode
        yield "Upper rail accents", m.RED, trim, explode


def prototype(geometry):
    """Store rigid parts once and reuse the front spring's sampled shapes."""
    pose = m.rigid(0)
    solids = {part[0]: part[2] for part in pose}
    assert len(pose) == len(solids)
    guide = m.cable_guide()
    lo, hi = np.reshape(guide.bounding_box(), (2, 3))
    parts, turns = [], []
    for name, color, solid, explode in printed_colors(pose):
        lobe = name.endswith(" lobe")
        coil = name.startswith("Spring ")
        part = {
            "name": name,
            "color": color,
            "explode": list(explode),
            "rotation": (1 if "outer" in name.lower() else -1) if lobe else 0,
            "wing": "trigger" in name.lower() or "pivot pin" in name.lower(),
            "accent": name == "Upper rail accents",
            "cover": name
            in ("Trigger logo cover", "Trigger logo inlay", "Trigger nut cover"),
            "metal": color == m.STEEL,
            "reversed": "Rear" in name,
            "shapes": [],
        }
        parts.append(part)
        if not coil:
            obj = mesh(solid)
            part["shapes"].append(geometry.shape(obj))
            part["paint"] = paint_recesses(geometry, obj, name)
    front, rear = [p for p in parts if p["name"].startswith("Spring ")]
    assert not front["reversed"] and rear["reversed"]
    for step in range(STEPS + 1):
        t = step / STEPS
        springs = [
            mesh(s) for name, _, s, _ in m.rigid(t) if name.startswith("Spring ")
        ]
        assert np.array_equal(springs[0].vertices * [1, 1, -1], springs[1].vertices)
        front["shapes"].append(geometry.shape(springs[0]))
        turns.append(np.round(m.angles(t, 0, 1), 6).tolist())
    rear["mirror"] = True
    rear["shapes"] = front["shapes"]
    return {
        "parts": parts,
        "guide": (hi - lo).tolist(),
        "guideShape": geometry.shape(mesh(guide)),
        "turns": turns,
        "stroke": m.STROKE,
        "pivot": m.PIVOT_Y,
        "inlayDepth": m.LOGO_DEPTH,
        "limit": m.MAX_TILT,
        "radius": m.RADIUS,
        "spring": spring_view(geometry, pose),
        **pair_data(solids),
    }


def ribbon():
    """Static 8 × 0.60 mm souvenir ribbon with one pass along Z through each eye.

    Keep both bends beyond the faces of the eye. Each station carries its
    local width direction so the ribbon follows the fold without a half twist.
    """
    half = np.array(
        [
            (-48, -75, 0, 0.36, 0.87, 0),
            (-47, -80, 10, 0.71, 0.72, 0),
            (-41, -94, 17, 0.85, 0.54, 0.05),
            (-31, -118, 21, 0.8, 0.5, 0.1),
            (-21, -143, 25.8, 0.78, 0.58, 0.12),
            (-15.5, -155.5, 27.6, 0.69, 0.72, 0.05),
            (-11.4, -161, 28.4, 0.48, 1, 0.02),
            (-8.2, -162.5, 28.4, 0.04, 1, 0),
            (-4.0, -162.6, 28.4, 0, 1, 0),
            (-1.0, -162.6, 28.0, 0, 1, 0),
            (0, -162.6, 26.5, 0, 1, 0),
            (0, -162.6, 24.6, 0, 1, 0),
            (0, -162.6, 22.5, 0, 1, 0),
            (0, -162.6, 20.4, 0, 1, 0),
            (0, -162.6, 18.5, 0, 1, 0),
            (-1.0, -162.6, 16.9, 0, 1, 0),
            (-4.0, -162.6, 16.5, 0, 1, 0),
            (-8.2, -162.5, 16.5, 0.04, 1, 0),
            (-11.4, -161, 16.7, 0.48, 1, -0.03),
            (-15.5, -155.5, 16.8, 0.69, 0.72, -0.1),
            (-22, -141, 16.2, 0.78, 0.58, -0.12),
            (-30, -118, 13, 0.7, 0.8, -0.1),
            (-33, -111.4, 7, 0.5, 0.9, 0),
            (-34, -109.9, 0, 0.5, 0.9, 0),
        ]
    )
    closed = np.vstack([half, half[-2::-1] * [1, 1, -1, 1, 1, -1]])
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed[:, :3], axis=0), axis=1))]
    path = CubicSpline(length, closed, bc_type="periodic")
    s = np.linspace(0, length[-1], 541)
    stations = path(s)
    tangent = lines.unit(path(s, 1)[:, :3])
    normal = lines.unit(np.cross(tangent, stations[:, 3:]))
    width = np.cross(normal, tangent)
    profile = np.array(
        [
            (-3.88, -0.30),
            (3.88, -0.30),
            (4, -0.18),
            (4, 0.18),
            (3.88, 0.30),
            (-3.88, 0.30),
            (-4, 0.18),
            (-4, -0.18),
            (-3.88, -0.30),
        ]
    )
    rings = (
        stations[:, None, :3]
        + width[:, None, :] * profile[None, :, 0:1]
        + normal[:, None, :] * profile[None, :, 1:2]
    )
    idx = np.arange(len(s) * len(profile)).reshape(len(s), -1)
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]
    triangles = np.stack([a, b, c, a, c, d], axis=-1).reshape(-1, 3)
    shape = trimesh.Trimesh(rings.reshape(-1, 3), triangles, process=False)
    uv = np.stack(
        np.meshgrid((profile[:, 0] + 4) / 8, s / length[-1]), axis=-1
    ).reshape(-1, 2)
    return shape, uv


def ribbon_asset(geometry):
    mesh, uv = ribbon()
    # Weld the UV seam only for the clearance check.
    closed = mesh.copy()
    closed.merge_vertices()
    assert closed.is_volume
    cloth = md.Manifold(
        md.Mesh(
            np.asarray(closed.vertices, dtype="f4"),
            np.asarray(closed.faces, dtype="u4"),
        )
    )
    assert cloth.status() == md.Error.NoError and not cloth.is_empty()
    assert m.frame().min_gap(cloth, 2) > 0.2, "Check the decorative ribbon in both eyes"
    # The entire swept trigger and all four wires stay forward of this envelope.
    front = m.M.cube((90, 190, 120)).translate((-15, -125, -60))
    assert front.min_gap(cloth, 2) > 0.2, "Check the ribbon beside the trigger"
    return geometry.shape(mesh, uv)


def build():
    meta = json.loads((REFS / "commercial.json").read_text())["totem"]
    scene = reference(meta["asset"], meta["sha256"])
    geo = Geometry()
    # Use the fixed reference's own woven texture, including its original UVs.
    ref = geo.scene(scene, unit=1000)
    payload = dict(
        reference=ref,
        shapes=geo.buffers,
        textures=geo.textures,
        ribbon=ribbon_asset(geo),
        **prototype(geo),
    )
    raw = json.dumps(payload, separators=(",", ":")).encode()
    runtime = (SHARED / "docs/assembly.html").read_text()
    library = runtime[
        runtime.index("<!--\nThe MIT License") : runtime.index(
            "<script>window.partsData="
        )
    ]
    return (
        (HERE / "viewer.html")
        .read_text()
        .replace("<!-- THREE -->", library)
        .replace("/* VIEWER */", (HERE / "viewer.js").read_text())
        .replace("__PHOTO__", b64((REFS / meta["photo"]).read_bytes()))
        .replace("__DATA__", b64(gzip.compress(raw, compresslevel=6, mtime=0)))
    )


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True, parents=True)
    OUT.write_text(build())
    print(f"{OUT} · {OUT.stat().st_size / 1e6:.1f} MB")
