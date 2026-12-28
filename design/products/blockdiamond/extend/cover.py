"""Study 05 PETG extension guard. Local Z runs from the trigger to the fixed guide.

The STL represents the released pose. A seven-turn through-slot leaves six
full turns of spring material between solid end cuffs. In the motion study
each material turn translates progressively along the helix. The bore, the
axial width of each band and the end cuffs retain their shape.
"""

from functools import lru_cache
from math import pi

import manifold3d as md
import numpy as np
from shapely.geometry import LineString, Polygon

from design.core.geometry import mesh_of

from .. import spring
from ..direct import cover as prior

FREE = INSTALLED = 27.60
OD, ID = prior.OD, prior.ID
BED_FLAT, INNER, BRIDGE, ROOF = prior.BED_FLAT, prior.INNER, prior.BRIDGE, prior.ROOF
SECTION_COUNT = spring.SECTION_COUNT
TURNS = 7
ACTIVE = TURNS - 1
RIM = 2.00
GAP_FREE = 1.35
PITCH = (FREE - 2 * RIM - GAP_FREE) / TURNS
BAND = PITCH - GAP_FREE
MEAN_RADIUS = (OD + ID) / 4
PHASE = pi / SECTION_COUNT


def gap(length):
    """Axial opening between regular turns, excluding the two slot ends."""
    return GAP_FREE + (length - FREE) / ACTIVE


def offset_factors(points):
    """Local axial displacement per mm of pull, from 0 at the grip to 1 at the guide.

    Input points must lie on the unloaded sleeve in local coordinates.
    Use 1 - factor for the opposite (fixed head) world-space convention.
    """
    x, y, z = np.asarray(points).T
    azimuth = (np.arctan2(y, x) - PHASE) / (2 * pi)
    axial = (z - RIM - GAP_FREE / 2) / PITCH
    turns = azimuth + np.floor(axial - azimuth)
    return np.clip(turns / ACTIVE, 0.0, 1.0)


def _slot():
    """Rounded slit ends distribute the transition into each complete rim."""
    half = GAP_FREE / 2
    cap = np.linspace(0.0, pi / 2 - 0.002, 17)[1:]
    end = half * np.sin(cap) / MEAN_RADIUS
    n = SECTION_COUNT * TURNS + 1
    t = np.r_[-end[::-1], np.linspace(0.0, 2 * pi * TURNS, n), 2 * pi * TURNS + end]
    width = half * np.r_[np.cos(cap[::-1]), np.ones(n), np.cos(cap)]
    z = RIM + half + t * PITCH / (2 * pi)
    a = t[:, None] + PHASE
    lo, hi = ID / 2 - 1, OD / 2 + 1
    r = np.array([lo, hi, hi, lo])
    xyz = np.stack(
        (r * np.cos(a), r * np.sin(a), z[:, None] + width[:, None] * [-1, -1, 1, 1]),
        axis=-1,
    )
    i = np.arange(4 * (len(t) - 1)).reshape(-1, 4)
    j = np.roll(i, -1, axis=1)
    faces = np.vstack(
        (
            np.stack((i, i + 4, j + 4), axis=-1).reshape(-1, 3),
            np.stack((i, j + 4, j), axis=-1).reshape(-1, 3),
            [[0, 1, 2], [0, 2, 3]],
            np.array([[0, 2, 1], [0, 3, 2]]) + 4 * (len(t) - 1),
        )
    )
    tool = md.Manifold(md.Mesh64(xyz.reshape(-1, 3), faces.astype("u8")))
    assert tool.status() == md.Error.NoError and tool.volume() > 0
    return tool


@lru_cache(maxsize=1)
def _rest():
    """Same bed land and roof as D07, with a finer pitch and uninterrupted ends."""
    section = prior.sleeve().slice(0.4)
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
    assert radial.min() > 1.35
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
        "model": "Close-coiled isotropic torsion. Use only to compare prototypes. Excludes notches, print defects, creep, layer anisotropy, finite pitch, adhesive and seat peeling.",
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
        "five_and_seven_turn_force_sensitivity_N": [
            round(float(force * ACTIVE / turns), 3) for turns in (5, 7)
        ],
    }


def checks():
    """Check all 47 requested positions, including the eight solid tracks per section."""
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
    assert wall > 1.35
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
        "ideal_regular_gap_mm": [round(gap(h), 4) for h in [poses[0], poses[-1]]],
        "poses_checked": len(poses),
        "mesh_volume_variation_pct": round(dv, 5),
        "ideal_model": _torsion(section, poses[-1] - FREE),
        "use": "Unprinted tabletop souvenir. Bond the end cuffs to the fixed guide and moving trigger. Never use for climbing or support.",
    }


if __name__ == "__main__":
    from .cover_print import main

    main()
