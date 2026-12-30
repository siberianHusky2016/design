"""Check the fused miniature and the split ring fit."""

import numpy as np

from design.core.geometry import mesh_of

from . import model as m


def miniature():
    parts = m.miniature()
    solid = m.md.Manifold.batch_boolean([p.body for p in parts], m.md.OpType.Add)
    geo = mesh_of(solid)
    np.testing.assert_allclose(geo.extents, [25.8, 44.29, 9.8], atol=0.01)
    clearance = solid.min_gap(m.split_ring(), 3.0)
    assert clearance > 1.0, clearance
    print(f"One fused keychain, {clearance:.2f} mm centered split ring clearance.")


if __name__ == "__main__":
    miniature()
