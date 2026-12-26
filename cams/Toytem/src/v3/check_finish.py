"""Register the cap grips against the actual paths around the trigger screws."""

import numpy as np
import shapely as sh

from . import model as m


def check_dip(rows):
    """Measure the center of the concave top from the seam to the outer lip."""
    cross = rows[(rows[:, 0] > 0) != (rows[:, 2] > 0)]
    z, y, zz, yy, layers, width = cross[:, :6].T
    edge = y - z * (yy - y) / (zz - z) + width / 2
    heights = np.arange(0.2, m.FACE_DEPTH + 0.01, 0.2)
    # Only the outermost pass at this section forms the lip. A narrow gap
    # fill deeper in the trigger does not support the next perimeter.
    perimeter = []
    for h in heights:
        layer = np.flatnonzero(np.isclose(layers, h))
        perimeter.append(layer[edge[layer].argmax()])
    lip = edge[perimeter]
    lip_width = width[perimeter]
    # Use layer two to exclude the deliberately inset first perimeter.
    depth = lip.max() - lip[1]
    steps = np.diff(lip)
    advance = steps.max()
    limit = np.minimum(lip_width[:-1], lip_width[1:]) / 2
    assert abs(depth - 3.35) < 0.15 and np.all(steps < limit), (depth, advance)
    print(f"Trigger dip · depth {depth:.2f} mm, largest outward step {advance:.3f} mm")


def check_pilots(rows, parts):
    """Check the two press fits in the same installed cross section.

    The covers print face down. Both socket halves print with the seam down,
    so reflect the cover and pair its layers with the socket from the top.
    The narrow friction ribs must touch, but the lead-ins must start freely.
    Centerline plus half a line width estimates polymer position, not force.
    """
    limits = {int(p.label[:2]): p.body.bounds for p in parts}
    mid = (rows[:, :2] + rows[:, 2:4]) / 2

    def local(front, cap):
        n = (16 if front else 17) if cap else (2 if front else 3)
        bounds = limits[n][:, :2]
        center = bounds.mean(0)
        select = ((mid > bounds[0]) & (mid < bounds[1])).all(axis=1)
        section = rows[select & (rows[:, 6] == 0)].copy()
        solid = m.cover(front) if cap else m.wing(front)
        offset = np.array(solid.bounding_box()).reshape(2, 3).mean(0)
        sign = (1 if front else -1) * (1 if cap else -1)
        pts = section[:, :4].reshape(-1, 2, 2) - center
        section[:, [0, 2]] = pts[:, :, 1] * sign + offset[2]
        section[:, [1, 3]] = -pts[:, :, 0] + offset[1]
        return section

    for front in (True, False):
        plugs = local(front, True)
        sockets = local(front, False)
        check_dip(sockets)
        # The posts start at the recessed seat, below the free outer edge.
        trigger_height = m.COVER_SEAT
        # Match the recessed cover skin against the stepped trigger rim.
        # Reject an intersecting bevel even if the two posts fit.
        rim = []
        for depth in np.arange(0.2, m.COVER_SKIN + 0.01, 0.2):
            skin = plugs[np.isclose(plugs[:, 4], depth)]
            body = sockets[
                np.isclose(sockets[:, 4], trigger_height + m.COVER_SKIN + 0.2 - depth)
            ]
            if not len(body):
                continue
            a = sh.linestrings(skin[:, :4].reshape(-1, 2, 2))
            b = sh.linestrings(body[:, :4].reshape(-1, 2, 2))
            i, j = sh.STRtree(b).query(a, predicate="dwithin", distance=1.5)
            if len(i):
                rim.append(
                    (sh.distance(a[i], b[j]) - (skin[i, 5] + body[j, 5]) / 2).min()
                )
        assert rim and min(rim) > 0, ("cover rim", front, rim)
        press, entry = [], []
        for side, _ in m.SIDE:
            measures = []
            for depth in np.arange(0.2, m.PILOT_DEPTH[front] + 0.01, 0.2):
                cap = plugs[
                    np.isclose(plugs[:, 4], m.COVER_SKIN + depth)
                    & (side * plugs[:, 0] > 0)
                ]
                bore = sockets[np.isclose(sockets[:, 4], trigger_height + 0.2 - depth)]
                a = sh.linestrings(cap[:, :4].reshape(-1, 2, 2))
                b = sh.linestrings(bore[:, :4].reshape(-1, 2, 2))
                i, j = sh.STRtree(b).query(a, predicate="dwithin", distance=1.1)
                assert len(i)
                separation = sh.distance(a[i], b[j]) - (cap[i, 5] + bore[j, 5]) / 2
                measures.append(separation.min())
            assert -0.15 < min(measures) < -0.01 and min(measures[-3:]) > 0, (
                front,
                side,
                measures,
            )
            press.append(-min(measures))
            entry.append(measures[-1])
        print(
            f"{'Logo' if front else 'Rear'} cover · rim clearance {min(rim):.3f} mm, maximum rib overlap {max(press):.3f} mm, tip clearance {min(entry):.3f} mm."
        )
