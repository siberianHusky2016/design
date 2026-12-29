"""Checks for moving parts, insertion paths and assembly dimensions."""

from itertools import pairwise

import manifold3d as md
import numpy as np


def disjoint(p, q, info):
    a, b = p.bounding_box(), q.bounding_box()
    if any(a[i + 3] <= b[i] or b[i + 3] <= a[i] for i in range(3)):
        return
    overlap = abs((p ^ q).volume())
    assert overlap < 1.0e-5, (info, overlap)


def axial_sweep(part, sign):
    """Extend each constant-section layer toward its assembly side.

    The printed components have vertical walls. Check the swept volume
    contains the whole original part before using it for collision tests.
    """
    part = part.scale((1, 1, sign))
    levels = np.unique(part.to_mesh64().vert_properties[:, 2].round(8))
    layers = []
    for lo, hi in pairwise(levels):
        section = part.slice((lo + hi) / 2)
        layers.append(section.extrude(20 - lo).translate((0, 0, lo)))
    path = md.Manifold.batch_boolean(layers, md.OpType.Add)
    assert path.status() == md.Error.NoError
    assert abs((part - path).volume()) < 1e-5
    return path.scale((1, 1, sign))


def dimensions(model, a=0):
    bounds = np.array([p.bounding_box() for p in model.assembly(a, a).values()])
    return bounds[:, 3:].max(axis=0) - bounds[:, :3].min(axis=0)
