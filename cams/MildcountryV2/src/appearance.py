"""Paint and flexible components shared by the V2 renders and comparison viewer."""

import itertools

import numpy as np
import trimesh

from shared.cams.model import mesh_of

SILVER = "#B9BEC7"
IVORY = "#FFF9E9"
CORD = "#737C85"


def painted_part(part, pose, spec):
    mesh = mesh_of(part.solid)
    if part.group in ("outer", "inner"):
        # Use the lobe's local polar coordinates before placing it on either axle.
        x, y, _ = mesh.triangles_center.T
        radius = spec.radius * np.exp(-0.258 * np.arctan2(y, x))
        tread = (np.abs(mesh.face_normals[:, 2]) < 0.1) & (np.hypot(x, y) > radius - 1.5)
        for subset, color in ((tread, SILVER), (~tread, part.color)):
            patch = mesh.submesh([subset], append=True, repair=False)
            yield patch.apply_transform(pose), color
    elif part.name == "Stem":
        mesh.apply_transform(pose)
        # A paint line across the roots of the loop, without any change to the solid.
        cut = [0, -spec.saddle - 2, 0]
        for normal, color, ink in (
            ([0, 1, 0], part.color, IVORY),
            ([0, -1, 0], SILVER, part.color),
        ):
            section = mesh.slice_plane(cut, normal)
            # Fill the floors and side walls of the two engraving depths.
            x = section.triangles[:, :, 0]
            letters = (np.isclose(x, -4.4) | np.isclose(np.abs(x), 3.8)).any(axis=1)
            letters &= section.triangles_center[:, 1] < -spec.rest
            yield section.submesh([~letters], append=True, repair=False), color
            if np.any(letters):
                yield section.submesh([letters], append=True, repair=False), ink
    else:
        yield mesh.apply_transform(pose), part.color


def strand(diameter, points):
    """Follow the CAD path of a wire, cord or return ring."""
    cord = []
    for a, b in itertools.pairwise(points):
        if np.linalg.norm(np.subtract(a, b)) > 1e-5:
            cord.append(trimesh.creation.cylinder(radius=diameter / 2, segment=[a, b], sections=16))
    return trimesh.util.concatenate(cord)
