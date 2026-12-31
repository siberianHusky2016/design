"""Create a single offline file from the V4.1 print solids and elastic paths."""

import json
from pathlib import Path

import numpy as np

from design.components.hardware import screw
from design.core.geometry import mesh
from design.core.viewer import encode, three_library

from .. import model as m
from ..viewer import geometry
from . import coupon, large_logo
from .model import CAM_BAND, HANDLE_BAND, cam_limit, hardware, kit


def _part(part):
    return geometry(
        {
            "name": part.name,
            "mesh": mesh(part.body),
            "color": part.color,
            "group": part.group,
            "explode": [0, 0, part.lift],
        }
    )


def _test_parts():
    """Use the same paddle stack and nut height as the A1 test project."""
    groups = {"A": "test", "B": "paddle", "C": "test", "D": "lid"}
    for name, body in coupon.parts().items():
        yield m.Part(name, body, "#ffffff", groups[name[0]])
    # The shorter screw enters the sleeve from below. Its underside sits at Z=0.
    head, nut = screw.fasteners(0, 0)
    head = head.solid.rotate((90, 0, 0)).trim_by_plane((0, 0, 1), -3 * screw.INCH / 8)
    yield m.Part(
        "Test screw",
        head.rotate((180, 0, 0)).translate((*m.H, 0)),
        m.STEEL,
        "lid",
    )
    yield m.Part(
        "Test nut",
        nut.solid.rotate((-90, 0, 0)).translate((*m.H, coupon.SEAT)),
        m.STEEL,
        "lid",
    )


def _lip(body, point, band):
    """Pick a vertex on the far edge of this peg's actual overhanging lip."""
    verts = body.to_mesh().vert_properties[:, :3]
    offset = verts[:, :2] - point
    radial = point - band.center
    # Both cam posts face the rear. Both handle and test posts face the front.
    side = -1 if band is CAM_BAND else 1
    height = side * (verts[:, 2] - band.z)
    tip = (height > 0) & (height < 3) & (np.linalg.norm(offset, axis=1) < 3.5)
    outward = offset[tip] @ radial / np.linalg.norm(radial)
    best = np.argmax(outward + 0.05 * height[tip])
    return verts[tip][best].tolist()


def _loop(band, fixed, moving):
    """Keep the original tube indices. Manifold can reorder adjacent frames."""
    first = band.mesh(0)
    origin = np.r_[band.center, band.z]
    travel = int(band.travel)
    samples = []
    for angle in range(0, travel + 1, 2):
        ring = band.mesh(angle)
        if not np.array_equal(ring.faces, first.faces):
            raise ValueError("Elastic tube indices changed between frames")
        samples.append(np.rint((ring.vertices - origin) * 1000))
    if np.abs(samples).max() > 32767 or len(first.vertices) > 65535:
        raise ValueError("Elastic path does not fit the viewer coordinate range")
    return {
        "origin": origin.tolist(),
        "fixed": _lip(fixed, band.fixed, band),
        "moving": _lip(moving, band.moving(0), band),
        "strain": [100 * band.section(a)[1] for a in range(travel + 1)],
        "count": len(first.vertices),
        "faces": encode(first.faces, "<u2"),
        "frames": encode(samples, "<i2"),
    }


def write(directory: Path):
    """Embed geometry, elastic motion and the renderer, including its license."""
    desk = [*kit(), large_logo.letters(), *hardware()]
    test = list(_test_parts())
    solids = {p.name.split()[0]: p.body for p in [*kit(), *test]}
    data = {
        "parts": [_part(p) for p in [*desk, *test]],
        "cam": _loop(CAM_BAND, solids["05"], solids["06"]),
        "handle": _loop(HANDLE_BAND, solids["04"], solids["02"]),
        "test": _loop(coupon.BAND, solids["C"], solids["B"]),
        "cover": m.P.tolist(),
        "limits": [cam_limit(float(a)) for a in np.linspace(0, 120, 481)],
    }
    # Identical geometry in local coordinates needs only one copy in the file.
    for field in ("frames", "faces"):
        if data["test"][field] == data["handle"][field]:
            del data["test"][field]
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    template = Path(__file__).with_name("viewer.html.in").read_text()
    page = template.replace("__THREE__", three_library())
    directory.mkdir(exist_ok=True, parents=True)
    dest = directory / "Desk.html"
    dest.write_text(page.replace("__MODEL__", text.replace("</", r"<\/")))
    return dest
