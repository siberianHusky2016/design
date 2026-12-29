"""Study 10 flat-sided extension spring. Dimensions in mm.

Local +Z runs from the trigger to the head. Local X matches assembly X and
local Y points toward assembly -Z. The rounded rectangular cuffs and the
working turns share a section so the end seats can follow the smaller depth.
"""

from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon

from design.core.geometry import mesh_of

from .. import model as m
from ..sculpt import cover as earlier
from ..square.cover import radii

FREE = INSTALLED = 32.2
DEPTH = 10.0
WIDTH = 14.2
LANE_X = 2.55
LANE_Z = 4.04
ID_X = 7.4
ID_Y = 11.4
CORNER = 2.6
RIM = 2.0
BED_FLAT = WIDTH / 2
ROOF = ID_Y / 2
BRIDGE = 2.2
SECTION_COUNT = earlier.SECTION_COUNT
TURNS = earlier.TURNS
ACTIVE = TURNS - 1
GAP_FREE = 1.08
PITCH = (FREE - 2 * RIM - GAP_FREE) / TURNS
BAND = PITCH - GAP_FREE
EDGE = 0.17
MEAN_RADIUS = (DEPTH + WIDTH + ID_X + ID_Y) / 8
PHASE = np.deg2rad(135.65)
FLATTEN = earlier.FLATTEN


def turns(angle):
    """Keep the visible front ribs level and put the slot ends at the back."""
    return (angle - PHASE - 0.5 * FLATTEN * (np.sin(2 * angle) - np.sin(2 * PHASE))) / (
        2 * pi
    )


@lru_cache(None)
def outline(extra=0.0):
    """Exterior or radial offset in assembly X,Z. The bed flat faces +Z."""
    a, b = DEPTH / 2, WIDTH / 2
    limit = 10.12
    clip = Polygon(
        [
            (-a, -b),
            (a, -b),
            (a, limit - a),
            (limit - b, b),
            (-(limit - b), b),
            (-a, limit - a),
        ]
    )
    outer = m.rr(DEPTH, WIDTH, CORNER) & clip
    if extra:
        return outer.buffer(extra, quad_segs=12)
    return outer


@lru_cache(None)
def aperture():
    """Free opening in local X,Y. Both upper shoulders rise at 45 degrees."""
    x, y = ID_X / 2, ID_Y / 2
    mask = Polygon(
        [
            (-x, -y),
            (x, -y),
            (x, y + BRIDGE - x),
            (BRIDGE, y),
            (-BRIDGE, y),
            (-x, y + BRIDGE - x),
        ]
    )
    return m.rr(ID_X, ID_Y, 1.8) & mask


@lru_cache(None)
def local_outline():
    return affinity.scale(outline(), yfact=-1, origin=(0, 0))


@lru_cache(None)
def body_section():
    return m.prism(Polygon(local_outline().exterior, [aperture().exterior]), 1).slice(
        0.5
    )


def gap(length):
    return GAP_FREE + (length - FREE) / ACTIVE


def offset_factors(points):
    """Fraction of longitudinal extension at a vertex of the relaxed coil."""
    x, y, z = np.asarray(points).T
    azimuth = turns(np.arctan2(y, x))
    axial = (z - RIM - GAP_FREE / 2) / PITCH
    winding = azimuth + np.floor(axial - azimuth)
    return np.clip(winding / ACTIVE, 0.0, 1.0)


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
    r = radii(local_outline(), angle)
    radius = np.c_[
        0 * r + ID_X / 2 - 0.7,
        r[:, None] - EDGE + EDGE * np.sin(phi),
        r + 0.72,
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
    obj = (body_section().extrude(FREE) - _slot()).simplify(1.0e-6)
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


def _force(travel):
    """Compare with Study 09 at the same extension, under a planar-beam model.

    The square-study evaluator uses its own axial band thickness. The
    compliance below uses the same assumptions with the current thickness.
    """
    pts = (np.arange(720) + 0.5) * 2 * pi / 720
    outer, inner = (radii(p, pts) for p in (local_outline(), aperture()))
    r = (outer + inner) / 2
    x, y = r * np.cos(pts), r * np.sin(pts)
    delta = np.roll(np.c_[x, y], -1, axis=0) - np.roll(np.c_[x, y], 1, axis=0)
    ds = np.linalg.norm(delta, axis=1) * 0.5
    tx, ty = (delta / (2 * ds[:, None])).T
    twist = np.abs(x * ty - y * tx)
    bend = x * tx + y * ty
    normal = (outer - inner) * twist / r
    a = np.maximum(normal, BAND)
    b = np.minimum(normal, BAND)
    n = np.arange(1, 64, 2)[:, None]
    J = (a * b**3 / 3) * (
        1 - 192 * b / (pi**5 * a) * np.sum(np.tanh(n * pi * a / (2 * b)) / n**5, axis=0)
    )
    I = normal * BAND**3 / 12
    E = 1700.0
    G = E / (2 * (1 + 0.39))
    compliance = ACTIVE * np.sum(ds * (twist**2 / (G * J) + bend**2 / (E * I)))
    return {
        "model": "Planar turn and rectangular local section. Assumes free warping. Excludes finite pitch, cuff stresses, slot relief, layer weakness, wear and adhesion.",
        "assumed_E_MPa": E,
        "assumed_poisson": 0.39,
        "spring_rate_N_per_mm": round(float(1 / compliance), 5),
        "full_extension_N": round(float(travel / compliance), 4),
    }


def checks():
    """Check each pose against the actual cable positions and rounded rail."""
    from design.components.hardware import wire

    from . import cam

    assert np.allclose((cam.GUARD, cam.LANE_X, cam.LANE_Z), (INSTALLED, LANE_X, LANE_Z))
    ref = body_section()
    wall = aperture().boundary.distance(local_outline().boundary)
    assert wall > 1.2
    axis = cam.slide()
    length = np.array([INSTALLED + cam.travel(i / 46) for i in range(47)])
    assert np.min(np.diff(length)) > 0
    profile = aperture()
    axis_gap = axis.boundary.distance(profile.boundary)
    assert profile.contains(axis)
    gaps = []
    gauge = m.prism(axis, length[-1] + 2, -1)
    for sx in m.SIDES:
        for sy in m.SIDES:
            center = Point(sx * LANE_X, sy * LANE_Z)
            assert profile.contains(center)
            gaps.append(profile.boundary.distance(center) - wire.WIRE / 2)
            gauge += m.post(wire.WIRE, length[-1] + 2, -1).translate(
                (center.x, center.y, 0)
            )
    assert min(gaps) > 0.47
    volumes = []
    for dimension in length:
        spring = sleeve(dimension)
        assert spring.status() == md.Error.NoError and (spring ^ gauge).is_empty()
        shape = mesh(dimension)
        assert shape.is_volume and shape.is_watertight and shape.body_count == 1
        assert np.allclose(shape.bounds[:, 2], [0, dimension], atol=2.0e-5)
        for z in [1.2, RIM - 0.02, dimension - RIM + 0.02, dimension - 1.2]:
            face = spring.slice(z)
            assert (face - ref).area() + (ref - face).area() < 1.0e-5
        volumes.append(shape.volume)
        for angle in [0, 90]:
            sections = (
                spring.rotate((0, 0, angle)).rotate((90, 0, 0)).slice(0).to_polygons()
            )
            tracks = sorted(
                (min(-r[:, 1]), max(-r[:, 1])) for r in sections if r[:, 0].min() > 0
            )
            assert len(tracks) == TURNS + 1
            active = np.array(tracks[1:-1])
            assert np.allclose(active[:, 1] - active[:, 0], BAND, atol=0.013)
            assert np.allclose(
                active[1:, 0] - active[:-1, 1], gap(dimension), atol=0.013
            )
    variation = 100 * np.ptp(volumes) / volumes[0]
    assert variation < 0.01
    return {
        "free_mm": FREE,
        "installed_mm": INSTALLED,
        "pulled_mm": round(float(length[-1]), 5),
        "axial_travel_mm": round(float(length[-1] - FREE), 5),
        "preload_mm": 0.0,
        "depth_mm": DEPTH,
        "width_mm": WIDTH,
        "corner_radius_mm": CORNER,
        "bore_depth_mm": ID_X,
        "bore_width_mm": ID_Y,
        "minimum_section_wall_mm": round(float(wall), 5),
        "wire_lane_offsets_mm": [LANE_X, LANE_Z],
        "nominal_wire_gaps_mm": np.round(gaps, 4).tolist(),
        "nominal_rail_gap_mm": round(float(axis_gap), 5),
        "roof_span_mm": BRIDGE * 2,
        "bond_face_area_per_end_mm2": round(ref.area(), 3),
        "continuous_cuff_checked_mm": RIM - 0.02,
        "helical_slot_turns": TURNS,
        "active_turns": ACTIVE,
        "regular_band_mm": round(BAND, 5),
        "outer_edge_relief_mm": EDGE,
        "ideal_regular_gap_mm": [round(float(gap(h)), 4) for h in (FREE, length[-1])],
        "poses_checked": len(length),
        "mesh_volume_variation_pct": round(float(variation), 5),
        "ideal_model": _force(length[-1] - FREE),
        "use": "Unprinted souvenir only. Fit J07 to the matching Study 10 end seats. Never use for climbing or support.",
    }


if __name__ == "__main__":
    from .cover_print import main

    main()
