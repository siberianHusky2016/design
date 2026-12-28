"""Study 06 PETG ribbed extension guard. Local Z runs from the trigger to the fixed guide.

The STL represents the released pose. An eight-turn through-slot leaves seven
full turns of spring material between solid end cuffs. In the motion study
each material turn translates progressively along the helix. The bore, the
axial width of each band and the end cuffs retain their shape.
"""

from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from design.core.geometry import mesh_of

from .. import spring

FREE = INSTALLED = 33.00
OD, ID = 15.60, 12.00
BED_FLAT = 7.40
ROOF = 6.00
SECTION_COUNT = spring.SECTION_COUNT
INNER = ID / 2 / np.cos(pi / SECTION_COUNT)
BRIDGE = INNER * np.sqrt(2) - ROOF
TURNS = 8
ACTIVE = TURNS - 1
RIM = 2.00
GAP_FREE = 1.08
PITCH = (FREE - 2 * RIM - GAP_FREE) / TURNS
BAND = PITCH - GAP_FREE
MEAN_RADIUS = (OD + ID) / 4
PHASE = 2 * pi / 3 + pi / SECTION_COUNT
FLATTEN = 0.76
EDGE = 0.29


def turns(angle):
    """Leave low-pitch ribs on front and back. Advance mostly at the sides."""
    return (angle - PHASE - 0.5 * FLATTEN * (np.sin(2 * angle) - np.sin(2 * PHASE))) / (
        2 * pi
    )


def gap(length):
    """Axial opening between regular turns, excluding the two slot ends."""
    return GAP_FREE + (length - FREE) / ACTIVE


def offset_factors(points):
    """Local axial displacement per mm of pull, from 0 at the grip to 1 at the guide.

    Input points must lie on the unloaded sleeve in local coordinates.
    Use 1 - factor for the opposite (fixed head) world-space convention.
    """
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
    r = OD / 2
    radius = np.r_[ID / 2 - 1, r - EDGE + EDGE * np.sin(phi), r + 0.6]
    edge = np.r_[0.0, EDGE * (1 - np.cos(phi)), EDGE]
    rvec = np.r_[radius, radius[::-1]]
    lateral = width[:, None] + easing[:, None] * edge
    xyz = np.stack(
        (
            np.cos(angle[:, None]) * rvec,
            np.sin(angle[:, None]) * rvec,
            z[:, None] + np.c_[-lateral, lateral[:, ::-1]],
        ),
        axis=-1,
    )
    n = len(rvec)
    i = np.arange(n * (len(t) - 1)).reshape(-1, n)
    j = np.roll(i, -1, axis=1)
    left = np.arange(len(radius) - 1)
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


@lru_cache(maxsize=1)
def _rest():
    """The 45° shoulders rise from a wide bed flat and support the bore roof."""
    r = OD / 2
    limit = r * np.sqrt(2) - 0.025
    w = limit - BED_FLAT
    mask = Polygon(
        [
            (-r, r),
            (-r, r - limit),
            (-w, -BED_FLAT),
            (w, -BED_FLAT),
            (r, r - limit),
            (r, r),
        ]
    )
    shoulder = INNER / np.sqrt(2)
    roof = Polygon(
        [(-shoulder, shoulder), (-BRIDGE, ROOF), (BRIDGE, ROOF), (shoulder, shoulder)]
    )

    def disc(radius):
        return Point(0, 0).buffer(radius, quad_segs=SECTION_COUNT // 4)

    outline = orient((disc(r) & mask) - (disc(INNER) | roof))
    section = md.CrossSection(
        [np.asarray(a.coords)[:-1] for a in (outline.exterior, *outline.interiors)]
    )
    obj = section.extrude(FREE) - _slot()
    assert obj.status() == md.Error.NoError and obj.volume() > 0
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


def cable_radius():
    from design.components.hardware import wire

    from . import cam

    return np.sqrt(2) * cam.LANE + wire.WIRE / 2


def _torsion(section, travel):
    """Close-coiled beam estimate with a varying rectangular cross section.

    Sample the full circumference, including the lower printing flat and the
    bore roof. Sum the torsional compliance R^3 dθ/(G J) of the local sections.
    J and surface shear per unit twist use the rectangular Saint-Venant series.
    This omits tip notches, bonded joints, layer weakness and large rotations.
    """
    outer, inner = sorted(
        section.to_polygons(), key=lambda p: Polygon(p).area, reverse=True
    )
    ring = Polygon(outer, [inner])
    radii = []
    for t in np.linspace(0, 2 * pi, 720, endpoint=False):
        ray = LineString([(0, 0), (OD * np.cos(t), OD * np.sin(t))])
        segment = ring.intersection(ray)
        radii.append(np.linalg.norm(np.array(segment.coords), axis=1)[[0, -1]])
    lower, upper = np.array(radii).T
    radius = (lower + upper) / 2
    radial = upper - lower
    assert radial.min() > 1.25
    a = np.maximum(radial, BAND)
    b = np.minimum(radial, BAND)
    n = np.arange(1, 64, 2, dtype="float64")[:, None]
    arg = n * pi * a / (2 * b)
    j = (a * b**3 / 3) * (1 - 192 / pi**5 * (b / a) * (np.tanh(arg) / n**5).sum(axis=0))
    shear = b * (1 - 8 / pi**2 * (1 / (n**2 * np.cosh(arg))).sum(axis=0))
    elastic, nu = 1700.0, 0.39
    g = elastic / (2 * (1 + nu))
    k = g / (2 * pi * ACTIVE * np.mean(radius**3 / j))
    force = k * travel
    stress = force * radius * shear / j
    return {
        "model": "Close-coiled isotropic torsion. Use only to compare prototypes. Excludes rolled edges, notches, print defects, creep, layer anisotropy, finite pitch, adhesive and seat peeling.",
        "assumed_E_MPa": elastic,
        "assumed_poisson": nu,
        "active_turns": ACTIVE,
        "angular_samples": len(radial),
        "radial_wall_range_mm": [
            round(float(d), 4) for d in [radial.min(), radial.max()]
        ],
        "spring_rate_N_per_mm": round(float(k), 5),
        "full_extension_N": round(float(force), 4),
        "max_nominal_section_shear_MPa": round(float(stress.max()), 3),
        "max_nominal_section_shear_strain_pct": round(float(100 * stress.max() / g), 3),
        "six_and_eight_turn_force_sensitivity_N": [
            round(float(force * ACTIVE / turns), 3) for turns in (6, 8)
        ],
    }


def checks():
    """Check all 47 requested positions, including the nine solid tracks per section."""
    from . import cam

    poses = np.array([INSTALLED + cam.travel(i / 46) for i in range(47)])
    assert np.min(np.diff(poses)) > 0 and np.isclose(cam.BAR - cam.TOP, INSTALLED)
    radius = cable_radius()
    gauge = md.Manifold.cylinder(poses[-1] + 2, radius, radius, 144).translate(
        (0, 0, -1)
    )
    section = sleeve().slice(0.4)
    ring = section.to_polygons()
    assert len(ring) == 2
    wall = Polygon(ring[0]).boundary.distance(Polygon(ring[1]).boundary)
    assert wall > 1.25
    volumes = []
    for h in poses:
        obj = sleeve(h)
        assert obj.status() == md.Error.NoError and (obj ^ gauge).is_empty()
        m = mesh(h)
        assert m.body_count == 1 and m.is_volume and m.is_watertight
        assert np.allclose(m.bounds[:, 2], [0, h], atol=2e-5)
        for end in [RIM - 0.02, h - RIM + 0.02]:
            assert abs(obj.slice(end).area() - section.area()) < 1e-4
        volumes.append(m.volume)
        # Cut a section clear of both slit ends and check regular winding gaps.
        cross = obj.rotate((0, 0, 90)).rotate((90, 0, 0)).slice(0).to_polygons()
        tracks = sorted(
            [(min(-p[:, 1]), max(-p[:, 1])) for p in cross if p[:, 0].min() > 0]
        )
        assert len(tracks) == TURNS + 1
        reg = np.array(tracks[1:-1])
        assert np.allclose(reg[:, 1] - reg[:, 0], BAND, atol=0.012)
        assert np.allclose(reg[1:, 0] - reg[:-1, 1], gap(h), atol=0.012)
    dv = 100 * np.ptp(volumes) / volumes[0]
    assert dv < 0.01
    return {
        "free_mm": FREE,
        "installed_mm": INSTALLED,
        "pulled_mm": round(poses[-1], 5),
        "axial_travel_mm": round(poses[-1] - INSTALLED, 5),
        "preload_mm": 0.0,
        "od_mm": OD,
        "bore_mm": ID,
        "cable_envelope_radius_mm": round(float(radius), 5),
        "minimum_nominal_radial_gap_mm": round(float(ID / 2 - radius), 4),
        "minimum_section_wall_mm": round(wall, 4),
        "roof_span_mm": round(BRIDGE * 2, 4),
        "bond_face_area_per_end_mm2": round(section.area(), 3),
        "continuous_cuff_checked_mm": RIM - 0.02,
        "helical_slot_turns": TURNS,
        "active_turns": ACTIVE,
        "regular_band_mm": round(BAND, 5),
        "outer_edge_relief_mm": EDGE,
        "front_crown_band_mm": round(BAND - 2 * EDGE, 5),
        "front_pitch_angle_deg": round(
            float(np.degrees(np.arctan((1 - FLATTEN) * PITCH / (pi * OD)))), 3
        ),
        "side_pitch_angle_deg": round(
            float(np.degrees(np.arctan((1 + FLATTEN) * PITCH / (pi * OD)))), 3
        ),
        "ideal_regular_gap_mm": [round(gap(h), 4) for h in [poses[0], poses[-1]]],
        "poses_checked": len(poses),
        "mesh_volume_variation_pct": round(dv, 5),
        "ideal_model": _torsion(section, poses[-1] - FREE),
        "use": "Unprinted tabletop souvenir. Bond the end cuffs to the fixed guide and moving trigger. Never use for climbing or support.",
    }


if __name__ == "__main__":
    from .cover_print import main

    main()
