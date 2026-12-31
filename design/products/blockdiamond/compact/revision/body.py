"""One-piece stem and a glue-in loop for the B4 family of tabletop models.

Y points to the head. Stations increase from the axle line toward the thumb.
The rear (-X) face of the loop and the guide's -Z edge are the print datums.
"""

from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely import affinity
from shapely.geometry import Polygon, box

from design.core.geometry import prism, rounded_plate
from shared.cams.contours import bezier, symmetric

from ... import model as m
from ...direct.cam import stages
from ...fit import cam as stem
from .. import cam
from .specs import STROKE

# The frame and glue seat keep the original dimensions. Only the thumb piece
# changes. The extension is a free slip fit until the last 15 mm of insertion.
MOUTH = stem.STOP
DEPTH = 15.0
TIP = MOUTH + DEPTH
CONTACT = stem.BASE + STROKE
INSERTION = TIP - CONTACT
STOP_HALF = 3.50
RELIEF = 0.26
REST = 127.6
REST_WIDTH = 20.0
REST_DEPTH = 11.2
DISH = 0.65
TAPER = 1.60
FIT = 0.16
BACK = -3.40
RIM = 5.0
MARK = 116.6
FRONT = 3.40


def outline():
    # Keep the narrow stop clear of both crimp tubes. The surfaces flare
    # only after the last 2.6 mm of each tube has cleared the collar.
    edge = CONTACT + 2.6
    outer = symmetric(
        np.vstack(
            [
                [0, CONTACT - 4],
                [STOP_HALF, CONTACT - 4],
                [STOP_HALF, edge],
                bezier(
                    (STOP_HALF, edge), (STOP_HALF, edge + 4), (4.6, 96), (4.6, MOUTH)
                ),
                bezier((4.6, MOUTH), (4.6, 114.8), (13.45, 117.9), (15.9, 128.0)),
                bezier((15.9, 128.0), (17.35, 133.98), (17.8, 137.3), (19.0, 143.3)),
                bezier((19.0, 143.3), (21.5, 155.8), (21.4, 169.7), (15.08, 178.3)),
                bezier((15.08, 178.3), (11.7, 182.9), (6.3, 186.0), (0, 186.0)),
            ]
        )
    )
    # The central 20 mm supports the thumb with a shallow parabolic dish.
    # Continue its slope into the rounded shoulders at both ends.
    u = np.linspace(0, 1, 33)
    lip = (REST_WIDTH / 2, REST + DISH)
    inner = symmetric(
        np.vstack(
            [
                np.c_[u * lip[0], REST + DISH * u * u],
                bezier(
                    lip,
                    (lip[0] + 2, lip[1] + 8 * DISH / REST_WIDTH),
                    (12.55, 133.8),
                    (13.8, 143.3),
                ),
                bezier((13.8, 143.3), (15.4, 155.46), (16.12, 168.47), (11.0, 175.2)),
                bezier((11.0, 175.2), (8.22, 178.85), (4.6, 180.9), (0, 180.9)),
            ]
        )
    )
    assert outer.contains(inner)
    return affinity.scale(outer - inner, yfact=-1, origin=(0, 0))


def _nose():
    # A solid lead-in replaces the notch, wedge ramp and unsupported prongs.
    profiles = [stem.slide(d) for d in (0.0, 0.0, -0.54, -0.70)]
    return stages([TIP - TAPER - 0.5, TIP - TAPER, TIP - 0.18, TIP], profiles)


@lru_cache(None)
def rail():
    return (cam.bridge(TIP - TAPER, False, upper_pin=False) + _nose()).simplify(0.0001)


@lru_cache(None)
def frame():
    from . import protector

    # The center of this guide is solid. Never union the old slip-fit guide,
    # whose central clearance would leave an unsupported shell around the rail.
    return (rail() + protector.guide()).simplify(0.0001)


def _shoulder_bands(blank):
    """Add station lines before lifting the thumb rest.

    Split every crossed edge once. This keeps the long triangles spanning the
    flat fork face on the same height profile as the rounded edges of the rim.
    """
    mesh = blank.to_mesh64()
    points = np.array(mesh.vert_properties[:, :3])
    faces = np.array(mesh.tri_verts, dtype=int)
    for station in np.linspace(118.85, 141.05, 112):
        below = -points[faces, 1] < station
        crossed = below.any(axis=1) & ~below.all(axis=1)
        # Rotate each split triangle to put its isolated vertex first.
        pick = np.argmax(
            below[crossed] == (below[crossed].sum(axis=1) == 1)[:, None], axis=1
        )
        a, b, c = np.take_along_axis(
            faces[crossed], (pick[:, None] + [0, 1, 2]) % 3, axis=1
        ).T
        edges = np.stack([np.r_[a, a], np.r_[b, c]], axis=1)
        pairs, idx = np.unique(np.sort(edges, axis=1), axis=0, return_inverse=True)
        u, v = np.split(idx.ravel() + len(points), 2)
        start, end = points[pairs.T]
        t = (-station - start[:, 1]) / (end[:, 1] - start[:, 1])
        points = np.vstack((points, start + (end - start) * t[:, None]))
        faces = np.vstack(
            (faces[~crossed], np.c_[a, u, v], np.c_[u, b, c], np.c_[u, c, v])
        )
    return md.Manifold(md.Mesh64(points, faces.astype("u8")))


def _crimp_relief():
    # A window between the two side lands leaves each tube and its wire
    # tails clear. The sloped roots avoid a sharp internal corner.
    s = CONTACT
    return prism(
        Polygon(
            [
                (-2.08, -s + 0.25),
                (2.70, -s + 0.25),
                (0.50, -s - 1.95),
                (-1.41, -s - 1.95),
                (-1.86, -s - 1.5),
                (-1.86, -s - 0.15),
            ]
        ),
        12,
        -6,
    )


@lru_cache(None)
def loop(gap=FIT):
    def crown(p):
        # The back stays coplanar with the whole loop on the print bed.
        # Add depth only on the loaded shoulder, preserving the radii where
        # the thumb touches. The palm end returns to the slim 5 mm rim.
        def ease(t):
            q = np.clip(t, 0.0, 1.0)
            return q * q * (3 - 2 * q)

        station = -p[:, 1]
        thick = (FRONT - BACK - RIM) * (1 - ease((station - 129) / 12))
        pad = ease((station - 118.85) / 6.4) * (1 - ease((station - 129.25) / 10.6))
        height = p[:, 2]
        flat = np.clip((height - 1.88) / (RIM - 1.88 - 2.25), 0, 1)
        p[:, 2] = (
            BACK
            + height
            + thick * ((1 - pad) * height / RIM + pad * flat)
            + (REST_DEPTH - FRONT + BACK) * pad * flat
        )
        return p

    blank = rounded_plate(outline(), RIM, 2.25, 1.88)
    blank = _shoulder_bands(blank).warp_batch(crown).rotate((0, 90, 0))
    blank = blank.trim_by_plane((0, -1, 0), CONTACT)
    socket = m.rail(stem.slide(gap), MOUTH - 1, TIP)
    # A straight collar with a lead-in and a short ramp into the glue seat.
    # Separate the generous travel clearance from the tight joint below it.
    flare = stages(
        [CONTACT - 0.05, CONTACT + 0.50, MOUTH - 0.65, MOUTH + 0.05],
        [stem.slide(d) for d in (RELIEF + 0.10, RELIEF, RELIEF, gap)],
    )
    # Open relief to the mouth along one edge, so a dry test can vent and a
    # small quantity of adhesive has a return path. The flat end is the stop.
    flute = m.rail(box(-0.45, 2.62, 0.45, 3.23), MOUTH - 1, TIP)
    # The size belongs to the lobe set. Every loop carries the same split diamond.
    deboss = (
        prism(stem.badge(), 1.2, FRONT - 0.52)
        .rotate((0, 90, 0))
        .translate((0, -MARK, 0))
    )
    return (blank - socket - flare - flute - deboss - _crimp_relief()).simplify(0.0015)


def test_tip():
    # Same rail surface and lead-in, elevated to the full stem's print height.
    # The grip stands in for the guide and keeps the support interface identical.
    start = CONTACT - 10
    g = rail().trim_by_plane((0, -1, 0), start)
    return g + m.rail(m.rr(8, 14, 1.4), start, start + 4).translate((0, 0, -3.50))


def test_socket(gap=FIT):
    return loop(gap).trim_by_plane((0, 1, 0), -(TIP + 3.1))
