"""Binary geometry and motion buffers for the offline assembly viewers."""

import base64
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

# Use the exact mechanism at each position offered by the control, including
# nonlinear trigger travel and the changing lengths of the return elements.
STEPS = 100


def encode(values, dtype="<f4"):
    return base64.b64encode(np.asarray(values, dtype=dtype).tobytes()).decode("ascii")


def three_library():
    """Reuse the MIT-licensed offline renderer already distributed in this repository."""
    shared = (ROOT / "shared/cams/docs/assembly.html").read_text()
    start = shared.index("<!--\nThe MIT License")
    end = shared.index("</script>", start) + len("</script>")
    library = shared[start:end]
    assert "three.js authors" in library and "THREE" in library
    return library


def movement(matrices):
    assert matrices.shape == (STEPS + 1, 4, 4)
    # Store 3x4 affine transforms. Only moving components require all 101.
    compact = matrices[:, :3, :]
    if np.allclose(compact[:1], compact, rtol=0, atol=1e-8):
        compact = compact[:1]
    return encode(compact)


def routing(paths):
    """Rows of [start index, end index) into an xyz buffer for each mechanism pose."""
    supply = []
    for first, *others in zip(*paths, strict=True):
        name, color, diameter, _ = first
        points, offsets = [], [0]
        for n, c, d, path in (first, *others):
            assert (name, color, diameter) == (n, c, d)
            assert len(path) >= 2
            points.extend(path)
            offsets.append(len(points))
        if name.endswith(" cord"):
            color = "#737c85"
        supply.append(
            {
                "name": name,
                "color": color,
                "diameter": diameter,
                "offsets": offsets,
                "points": encode(points),
            }
        )
    return supply
