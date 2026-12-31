"""Pack the printable GRIGRI models and their sampled return path for offline use."""

import json
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh as tm
from scipy.spatial import ConvexHull, QhullError

from design.core.geometry import mesh
from design.core.viewer import encode, three_library


def geometry(part):
    raw = part["mesh"]
    # Split the rendering normals at steps and recesses. Keep the printable mesh intact.
    mesh = tm.graph.smooth_shade(raw, angle=np.deg2rad(32), facet_minarea=None)
    large = len(mesh.vertices) > 65535
    try:
        hull = raw.vertices[ConvexHull(raw.vertices).vertices]
    except QhullError:
        # A flat decal has no 3D hull. Its vertices are still valid fit points.
        hull = raw.vertices
    return {
        "name": part["name"],
        "color": part["color"],
        "group": part["group"],
        "material": part.get("material"),
        "inside": bool(part.get("inside", False)),
        "cutaway": part.get("cutaway"),
        "explode": list(map(float, part["explode"])),
        "vertices": encode(mesh.vertices),
        "normals": encode(np.rint(mesh.vertex_normals * 127), "i1"),
        "faces": encode(mesh.faces, "<u4" if large else "<u2"),
        "large": large,
        # Only the convex hull can affect the apparent size after rotation.
        "hull": encode(hull),
    }


def cutaway(record, z, side, mode):
    """Retain and cap the visible side of a planar section of the printed mesh."""
    raw = record["mesh"]
    solid = md.Manifold(md.Mesh(raw.vertices.astype("f4"), raw.faces.astype("u4")))
    section = mesh(solid.trim_by_plane((0, 0, side), z * side))
    return geometry(dict(record, mesh=section, inside=mode == "inside", cutaway=mode))


def spring_motion(part, pivot):
    """Sample the handle spring in the local axes of its moving pivot."""
    from . import spring
    from .model import SPRING_Z

    x, y, travel = pivot
    # Corresponding stations interpolate between poses. Local coordinates
    # fit a signed 16-bit micrometre grid even at the outside of the strip.
    samples = np.linspace(0, travel, int(np.ceil(travel)) + 1)
    profiles = np.stack([spring.profile(float(a)) for a in samples])
    xy = np.rint(1000 * profiles)
    if np.abs(xy).max() > 32767:
        raise ValueError("Spring exceeds the local coordinate range")

    def end(solid):
        return geometry(dict(part, mesh=mesh(solid.translate((x, y, SPRING_Z)))))

    return {
        "profiles": encode(xy, "<i2"),
        "count": len(samples),
        "width": spring.WIDTH,
        "bottom": SPRING_Z + spring.Z,
        "top": SPRING_Z + spring.Z + spring.DEPTH,
        "hub": end(spring.hub()),
        "lug": end(spring.lug(0)),
    }


def write_viewer(out_dir: Path, parts: list[dict], pivots: dict, ring_frames: list):
    """Use world-space millimetres. The positive Z axis points out of the front."""
    from .export import FINISH
    from .model import SHOULDER, SHOULDER_R, cam_limit

    if len(ring_frames) != 101:
        raise ValueError("Expected one O-ring path for each percent of cam travel")
    shapes = [geometry(part) for part in parts]
    spiral = None
    for part in parts:
        name, kind = part["name"], part["group"]
        if kind == "rotor" and name == "06 Cam":
            shapes.append(cutaway(part, 17.399, -1, "inside"))
        if kind == "handle" and name.startswith("02 "):
            pin = cutaway(part, 5, 1, "release")
            pin.update(color="#f16a29", name="02 Handle pin")
            shapes.append(pin)
        if kind == "spring":
            spiral = spring_motion(part, pivots["handle"])
    # Use the contact law from the printable geometry for both manual operation
    # and playback. Sample the end stop even if it falls between quarter degrees.
    extent = abs(pivots["handle"][2])
    angles = np.r_[np.arange(0, extent, 0.25), extent]
    limits = np.asarray([cam_limit(float(a)) for a in angles])
    payload = {
        "parts": shapes,
        "finishes": FINISH,
        "pivots": {k: list(map(float, v)) for k, v in pivots.items()},
        "paths": [encode(frame) for frame in ring_frames],
        "spring": spiral,
        "shoulder": [*map(float, SHOULDER), float(SHOULDER_R)],
        "handleAngles": angles.tolist(),
        "limits": limits.tolist(),
    }
    template = Path(__file__).with_name("viewer.html.in").read_text()
    data = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    page = template.replace("__THREE__", three_library()).replace(
        "__MODEL__", data.replace("</", r"<\/")
    )
    dest = Path(out_dir) / "grigri.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(page)
    return dest
