"""Verify V2.3 head changes against the original Gold and V2.2 solids.

This checks rigid geometry only. Compare sideways play on the printed toys.
"""

import numpy as np
from shapely import LineString

import gold_23_head as head  # Load the pinned CAD before the older comparison helpers.

# isort: split
import gold_2_head as previous
import gold_2_stem as previous_stem
import gold_23_stem as stem
import mechanism as a


def same_shape(first, second):
    """Allow only the numerical residue from coincident triangulated faces."""
    assert abs((first - second).volume()) < 1e-5
    assert abs((second - first).volume()) < 1e-5


def check_faces(old, new, faces):
    # Adding the original pairs back must reconstruct the entire old solid.
    # Also check the removed solids to catch a pad that was never deleted.
    restored = new
    for pivot, face, side in faces:
        restored += previous.supports(pivot, face, side)
    same_shape(restored, old)
    pads = [piece for piece in (old - new).decompose() if piece.volume() > 1e-5]
    assert len(pads) == 2 * len(faces)
    for pad in pads:
        low, high = pad.bounding_box()[2::3]
        assert np.isclose(high - low, previous.PAD_HEIGHT)
    return len(pads)


def check():
    cap_count = check_faces(previous.plate(), head.plate(), [(-1, head.PLATE, 1)])
    bridge_count = check_faces(
        previous_stem.bridge(), stem.bridge(), [(1, 0, -1), (1, 2 * a.SIDE, 1)]
    )
    assert 2 * cap_count + bridge_count == 8
    print("Removed two pads per cap and four from the bridge. Bearing seats unchanged.")

    # The complete plate below the stud includes the wire saddle, four windows,
    # tread, bore and slot. The opposite half contains the V2.2 boss and stud.
    plane = ((0, 0, 1), a.m.LAYER)
    top, plate = head.lobe().split_by_plane(*plane)
    stock = a.lobe(head.GOLD).split_by_plane(*plane)[1]
    old_top, old_plate = previous.lobe().split_by_plane(*plane)
    same_shape(plate, stock)
    same_shape(top, old_top)
    cuts = [piece for piece in (old_plate - plate).decompose() if piece.volume() > 1]
    assert len(cuts) == 3
    for cut in cuts:
        assert np.allclose(cut.bounding_box()[2::3], [0, a.m.LAYER])
    change = old_plate.volume() - plate.volume()
    print(f"Three windows restored, {change:.2f} mm³ less material per lobe.")

    for diameter in (5.4, 5.8):
        paths = [
            LineString(head.ring_path(t, diameter)) for t in np.linspace(0, 1, 225)
        ]
        assert all(path.is_ring for path in paths)
        assert np.all(np.diff([path.length for path in paths]) > 0)
    print("V2.2 boss and stud retained. Return length increases over all 225 poses.")


if __name__ == "__main__":
    check()
