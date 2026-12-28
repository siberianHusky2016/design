"""Rounded-square spring with the round mating ends from Study 08.

Local Z runs from trigger to fixed guide. Only the free pose is a print part.
The section loft preserves the circular seats. It does not scale the band
thickness when the spring opens.
"""

from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np
from shapely.geometry import Polygon

from design.core.geometry import mesh_of

from .. import model as m
from ..sculpt import cover as previous

FREE = INSTALLED = previous.FREE
OD = previous.OD
ID = previous.ID
ROOF = previous.ROOF
BED_FLAT = previous.BED_FLAT
BRIDGE = previous.BRIDGE
SECTION_COUNT = previous.SECTION_COUNT
TURNS = previous.TURNS
ACTIVE = previous.ACTIVE
RIM = previous.RIM
GAP_FREE = previous.GAP_FREE
PITCH = previous.PITCH
BAND = previous.BAND
MEAN_RADIUS = previous.MEAN_RADIUS
PHASE = previous.PHASE
FLATTEN = previous.FLATTEN
EDGE = 0.18
FLATS = 14.8
CORNER = 2.6
LAND = 1.65
BLEND = 4.05
turns = previous.turns
offset_factors = previous.offset_factors
gap = previous.gap
cable_radius = previous.cable_radius


@lru_cache(None)
def outlines():
    outer, inner = sorted(
        [Polygon(p).simplify(1e-6) for p in previous.sleeve().slice(0.4).to_polygons()],
        key=lambda p: p.area,
        reverse=True,
    )
    r = FLATS / 2
    # Use a short 45-degree foot at each lower corner to start the horizontal print.
    cut = r - CORNER + CORNER * (np.sqrt(2) - 1) - 0.03
    corners = m.rr(FLATS, FLATS, CORNER)
    support = Polygon([(-r, r), (-r, -cut), (-cut, -r), (cut, -r), (r, -cut), (r, r)])
    body = corners & support
    # The bore follows the outer flats but closes with the proven short bridge.
    b = ID / 2
    bmask = Polygon(
        [(-b, -b), (b, -b), (b, BRIDGE), (BRIDGE, ROOF), (-BRIDGE, ROOF), (-b, BRIDGE)]
    )
    cavity = m.rr(ID, ID, 1.65) & bmask
    return outer, inner, body, cavity


def body_section():
    body, cavity = outlines()[2:]
    return m.prism(Polygon(body.exterior, [cavity.exterior]), 1).slice(0.5)


def radii(poly, angle):
    """Exact ray intersections, even at the shallow reentrant bore roof."""
    pts = np.asarray(poly.exterior.coords)[:-1]
    edge = np.roll(pts, -1, axis=0) - pts
    # Solve s * unit(theta) = p + t * edge and retain only actual edge hits.
    dx, dy = np.cos(angle)[:, None], np.sin(angle)[:, None]
    with np.errstate(divide="ignore", invalid="ignore"):
        det = dx * edge[:, 1] - dy * edge[:, 0]
        t = (dy * pts[:, 0] - dx * pts[:, 1]) / det
        s = (pts[:, 0] * edge[:, 1] - pts[:, 1] * edge[:, 0]) / det
    hits = np.min(
        np.where((t >= -1.0e-7) & (t <= 1 + 1.0e-7) & (s > 0.0), s, np.inf), axis=1
    )
    assert np.isfinite(hits).all()
    return hits


@lru_cache(None)
def _stock():
    """Closed manifold loft. Include each corner from both profiles in the sampling."""
    outlines4 = outlines()

    def angles(p):
        xy = np.asarray(p.exterior.coords)[:-1]
        return np.arctan2(xy[:, 1], xy[:, 0]) % (2 * pi)

    theta = np.unique(
        np.round(
            np.concatenate(
                [angles(p) for p in outlines4]
                + [np.arange(SECTION_COUNT) * 2 * pi / SECTION_COUNT]
            ),
            8,
        )
    )
    theta = theta[np.diff(theta, prepend=-1.0) > 1.0e-5]
    if 2 * pi - theta[-1] + theta[0] < 1.0e-5:
        theta = theta[:-1]
    n = len(theta)
    unit = np.c_[np.cos(theta), np.sin(theta)]
    rs = [radii(p, theta) for p in outlines4]

    def course(z, mix, inner):
        r = rs[inner] * (1 - mix) + rs[2 + inner] * mix
        return np.c_[unit * r[:, None], np.full(n, z)]

    # Paired sections keep material around the complete annulus. Smooth
    # both ends of a linear run without adding an internal shoulder.
    seq = [
        (0.0, 0.0),
        (LAND, 0.0),
        (LAND + 0.4, 0.10),
        (BLEND - 0.4, 0.90),
        (BLEND, 1.0),
    ]
    seq = seq + [(FREE - z, w) for z, w in seq[::-1]]
    rows = [course(z, w, 0) for z, w in seq] + [course(z, w, 1) for z, w in seq[::-1]]
    a = np.arange(n * len(rows)).reshape(-1, n)
    b = np.roll(a, -1, axis=1)
    c = np.roll(b, -1, axis=0)
    d = np.roll(a, -1, axis=0)
    triangles = np.vstack(
        [
            np.stack((a, b, c), axis=-1).reshape(-1, 3),
            np.stack((a, c, d), axis=-1).reshape(-1, 3),
        ]
    )
    obj = md.Manifold(md.Mesh64(np.vstack(rows), triangles.astype("u8")))
    assert obj.status() == md.Error.NoError and obj.volume() > 0
    return obj.simplify(1e-6)


def _slot():
    """Rounded slit ends distribute the transition into each complete rim."""
    half = GAP_FREE / 2
    cap = np.linspace(0.0, pi / 2 - 0.002, 17)[1:]
    end = half * np.sin(cap) / MEAN_RADIUS
    n = SECTION_COUNT * TURNS + 1
    t = np.r_[-end[::-1], np.linspace(0.0, 2 * pi * TURNS, n), 2 * pi * TURNS + end]
    width = half * np.r_[np.cos(cap[::-1]), np.ones(n), np.cos(cap)]
    angle = t + PHASE
    z = RIM + half + turns(angle) * PITCH
    # The shaped cutter rounds the outer rim of each rib. Ease out well
    # before both slot ends so each cuff has a solid 2 mm bonding land.
    ease = np.clip(np.minimum(t, t[-1] - end[-1] - t) / (pi * 0.56), 0, 1)
    easing = 0.5 - 0.5 * np.cos(pi * ease)
    phi = np.array([0, pi / 4, pi / 2])
    r = radii(outlines()[2], angle)
    radius = np.c_[
        0 * r + ID / 2 - 1,
        r[:, None] - EDGE + EDGE * np.sin(phi),
        np.maximum(r, OD / 2) + 0.7,
    ]
    # Extend the final cutter facet past the outside surface to avoid
    # coincident float32 vertices in the exported STL.
    radius[:, -2] += 0.012
    edge = np.r_[0.0, EDGE * (1 - np.cos(phi)), EDGE]
    rvec = np.c_[radius, radius[:, ::-1]]
    lateral = width[:, None] + easing[:, None] * edge
    xyz = np.stack(
        (
            np.cos(angle[:, None]) * rvec,
            np.sin(angle[:, None]) * rvec,
            z[:, None] + np.c_[-lateral, lateral[:, ::-1]],
        ),
        axis=-1,
    )
    n = rvec.shape[1]
    i = np.arange(n * (len(t) - 1)).reshape(-1, n)
    j = np.roll(i, -1, axis=1)
    left = np.arange(radius.shape[1] - 1)
    cap = np.vstack(
        [
            np.c_[left, left + 1, n - 1 - left],
            np.c_[left + 1, n - 2 - left, n - 1 - left],
        ]
    )
    faces = np.vstack(
        (
            np.stack((i, i + n, j + n), axis=-1).reshape(-1, 3),
            np.stack((i, j + n, j), axis=-1).reshape(-1, 3),
            cap,
            cap[:, ::-1] + n * (len(t) - 1),
        )
    )
    tool = md.Manifold(md.Mesh64(xyz.reshape(-1, 3), faces.astype("u8")))
    assert tool.status() == md.Error.NoError and tool.volume() > 0
    return tool


@lru_cache(None)
def _rest():
    obj = (_stock() - _slot()).simplify(1.0e-6)
    assert obj.status() == md.Error.NoError and not obj.is_empty()
    return obj


@lru_cache(maxsize=64)
def sleeve(length: float = FREE) -> md.Manifold:
    """Prescribe kinematics for the assembly, with no thickness scaling."""
    if not -1e-6 <= length - FREE <= 18.0:
        raise ValueError("Outside the extension study.")
    if abs(length - FREE) < 1e-7:
        return _rest()

    def extend(v):
        v[:, 2] += offset_factors(v) * (length - FREE)
        return v

    return _rest().warp_batch(extend)


def mesh(length: float = FREE):
    return mesh_of(sleeve(length))


def bed_mesh():
    """Local −Y rests on the bed, with the bore along the printer X axis."""
    return mesh().apply_transform(
        np.array(
            [[0, 0, 1, -FREE / 2], [1, 0, 0, 0], [0, 1, 0, BED_FLAT], [0, 0, 0, 1]]
        )
    )


def _estimate(pair, travel):
    """Estimate compliance of a free, planar turn by unit axial load.

    Resolve the moment into tangential torsion and in-plane bending around
    the noncircular centerline. Use normal wall estimates and rectangular
    torsion constants. The idealization excludes the end blends and local
    notches. It cannot establish the service life of a printed spring.
    """
    phi = (np.arange(720) + 0.5) * 2 * pi / 720
    outside, inside = (radii(poly, phi) for poly in pair)
    r = 0.5 * (outside + inside)
    center = np.c_[np.cos(phi) * r, np.sin(phi) * r]
    delta = np.roll(center, -1, axis=0) - np.roll(center, 1, axis=0)
    ds = 0.5 * np.linalg.norm(delta, axis=1)
    tx, ty = (delta / (2 * ds[:, None])).T
    x, y = center.T
    torsion = np.abs(x * ty - y * tx)
    bend = x * tx + y * ty
    thickness = (outside - inside) * torsion / r
    a, b = np.maximum(thickness, BAND), np.minimum(thickness, BAND)
    n = np.arange(1, 64, 2)[:, None]
    J = (
        a
        * b**3
        / 3
        * (
            1
            - 192
            * b
            / (pi**5 * a)
            * np.sum(np.tanh(n * pi * a / (2 * b)) / n**5, axis=0)
        )
    )
    I = thickness * BAND**3 / 12
    E = 1700.0
    G = E / (2 * (1 + 0.39))
    compliance = ACTIVE * np.sum(ds * (torsion**2 / (G * J) + bend**2 / (E * I)))
    return {
        "model": "Single-turn planar beam, rectangular local section, free warping. Comparison only. Omits end blends, layer anisotropy, finite helix angle, edge relief, fatigue, creep and bonding.",
        "assumed_E_MPa": E,
        "assumed_poisson": 0.39,
        "active_turns": ACTIVE,
        "spring_rate_N_per_mm": round(float(1 / compliance), 5),
        "full_extension_N": round(float(travel / compliance), 4),
    }


def checks():
    from . import cam

    heights = [INSTALLED + cam.travel(i / 46) for i in range(47)]
    assert np.all(np.diff(heights) > 0) and abs(cam.BAR - cam.TOP - INSTALLED) < 1e-7
    # Each gripping surface includes the flat and the small roof transition
    # of the previous sleeve, well past the deeper of the two seat rims.
    ref = previous.sleeve().slice(0.40)
    outside, inside, body, cavity = outlines()
    wall = min(
        o.boundary.distance(i.boundary) for o, i in ((outside, inside), (body, cavity))
    )
    assert wall > 1.28
    radius = cable_radius()
    gauge = md.Manifold.cylinder(heights[-1] + 2, radius, radius, 144).translate(
        (0, 0, -1)
    )
    volumes = []
    for h in heights:
        obj = sleeve(h)
        assert obj.status() == md.Error.NoError and (obj ^ gauge).is_empty()
        mesh_h = mesh(h)
        assert mesh_h.is_volume and mesh_h.body_count == 1
        assert np.allclose(mesh_h.bounds[:, 2], [0, h], atol=2.0e-5)
        for z in (1.35, h - 1.35):
            face = obj.slice(z)
            assert (ref - face).area() + (face - ref).area() < 0.0001
        volumes.append(mesh_h.volume)
        # Cut through the flat face at the mid-plane of the stem.
        sections = obj.rotate((0, 0, 90)).rotate((90, 0, 0)).slice(0).to_polygons()
        tracks = sorted(
            (min(-r[:, 1]), max(-r[:, 1])) for r in sections if r[:, 0].min() > 0
        )
        assert len(tracks) == TURNS + 1, len(tracks)
        active = np.array(tracks[1:-1])
        assert np.allclose(active[:, 1] - active[:, 0], BAND, atol=0.013)
        assert np.allclose(active[1:, 0] - active[:-1, 1], gap(h), atol=0.013)
    dv = 100 * np.ptp(volumes) / volumes[0]
    assert dv < 0.012, dv
    return {
        "free_mm": FREE,
        "installed_mm": INSTALLED,
        "pulled_mm": round(heights[-1], 5),
        "axial_travel_mm": round(heights[-1] - FREE, 5),
        "preload_mm": 0.0,
        "od_mm": OD,
        "bore_mm": ID,
        "across_flats_mm": FLATS,
        "corner_radius_mm": CORNER,
        "flat_face_width_mm": round(FLATS - 2 * CORNER, 2),
        "land_mm": LAND,
        "blend_end_mm": BLEND,
        "cable_envelope_radius_mm": round(float(radius), 5),
        "minimum_nominal_radial_gap_mm": round(float(ID / 2 - radius), 4),
        "minimum_section_wall_mm": round(wall, 5),
        "roof_span_mm": round(BRIDGE * 2, 4),
        "bond_face_area_per_end_mm2": round(ref.area(), 3),
        "continuous_cuff_checked_mm": 1.35,
        "helical_slot_turns": TURNS,
        "active_turns": ACTIVE,
        "regular_band_mm": round(BAND, 5),
        "outer_edge_relief_mm": EDGE,
        "front_crown_band_mm": round(BAND - 2 * EDGE, 5),
        "ideal_regular_gap_mm": [round(gap(h), 4) for h in [FREE, heights[-1]]],
        "poses_checked": len(heights),
        "mesh_volume_variation_pct": round(dv, 5),
        "ideal_model": _estimate((body, cavity), heights[-1] - FREE),
        "reference_ideal_model": _estimate((outside, inside), heights[-1] - FREE),
        "use": "Study 09 tabletop souvenir. The rounded-square spiral bonds to the original round seats. Never use for climbing or support.",
    }


if __name__ == "__main__":
    from .cover_print import main

    main()
