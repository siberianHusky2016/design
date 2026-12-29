"""Geometric sweeps of printed B4 axles, their plates and the Blue .3 head."""

import json
from itertools import product

import numpy as np

from design.core.geometry import mesh_of, prism

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from . import cam, stack
from . import print_axle as snap


def verify_tips():
    # The shaft and the cap are both symmetric about their axial midplanes.
    # Check the positive-Z pair while the other end remains relaxed.
    shaft = snap.axle()
    cap = snap.caps()[0].translate((-stack.HALF, 0, 0))
    pressed = snap.squeezed(snap.SQUEEZE)
    extra = prism(snap.aperture() - snap.aperture(-0.06), snap.FLOOR, stack.CAP)
    tight = cap + extra
    for distance in np.linspace(4, 0, 61):
        assert (pressed ^ tight.translate((0, 0, distance))).volume() < 1e-6
    # The noses enter at rest, then flex under the ledges and release inside the wells.
    for distance in np.linspace(4, 0, 121):
        amount = np.interp(
            distance,
            [0, 0.02, 0.11, 1.75, 2.55, 4],
            [0, 0, snap.SQUEEZE, snap.SQUEEZE, 0, 0],
        )
        rod = (
            shaft
            if amount == 0
            else pressed
            if amount == snap.SQUEEZE
            else snap.squeezed(amount)
        )
        assert (rod ^ cap.translate((0, 0, distance))).volume() < 1e-6, distance
    for amount in np.linspace(0, snap.SQUEEZE, 9):
        assert (snap.squeezed(amount) ^ tight.translate((0, 0, 0.10))).volume() < 1e-6
    areas = []
    for offset, side in product((-0.15, 0, 0.15), (-1, 1)):
        # Probe just beyond the retaining ledge and measure each hook separately.
        ledge = cap.translate((offset, 0, snap.PLAY + 0.02))
        areas.append((shaft ^ ledge).trim_by_plane((side, 0, 0), 0).volume() / 0.02)
    assert min(areas) > 0.12
    nose = mesh_of(pressed).vertices
    nose = nose[nose[:, 2] >= snap.SHOULDER - 1e-4]
    gap = 2 * np.min(abs(nose[:, 0]))
    assert gap > 0.10
    return {
        "insertion_samples": 121,
        "tight_throat_samples": 61,
        "tight_throat_reduction_mm": 0.12,
        "min_catch_area_at_0_15_offset_mm2": round(min(areas), 4),
        "compressed_slot_mm": round(float(gap), 4),
        "estimated_cantilever_strain_percent": round(
            150
            * (snap.R - snap.SPLIT / 2)
            * snap.SQUEEZE
            / (snap.SHOULDER - snap.ROOT) ** 2,
            3,
        ),
    }


def main():
    snap.OUT.mkdir(parents=True, exist_ok=True)
    report = verify_tips()
    spec = cam.SIZES["blue"]
    fixed = [a.Item("24_axle", g, m.BLACK) for g in snap.pair()]
    bars = [a.Item("25_bar", g, m.BLACK) for g in snap.caps()]
    bridge = a.Item("01_bridge", cam.bridge(), m.WHITE)
    count = 0
    for t in np.linspace(0, 1, 47):
        leads = {
            (side, sign): cam.lead(spec, t, side, sign)[0]
            for side, sign in product((-1, 1), repeat=2)
        }
        wire_hits(fixed + bars, leads)
        for play in [0.0, *product((-stack.PLAY, stack.PLAY), repeat=2)]:
            original = cam.head_parts(spec, t, play)
            parts = [p for p in original if p.label[:2] not in ("11", "12", "14", "15")]
            bad = a.overlaps(parts + fixed + bars + [bridge])
            assert not bad, (t, play, bad)
            count += 1
    # Each shoulder permits 0.12 mm of plate travel with a centered shaft.
    # Test the maximal tip offset against both seated plates.
    for off in (-snap.PLAY, 0, snap.PLAY):
        for part in fixed:
            for plate in bars:
                assert (part.geom.translate((0, 0, off)) ^ plate.geom).volume() < 1e-6
    # Installed barrels pass through the original K01 and grooved K05 bushings.
    for distance in np.linspace(0, 37, 39):
        for part in fixed:
            for item in [bridge] + [
                i for i in parts if i.label[:2] in ("08", "09", "10")
            ]:
                assert (
                    part.geom.translate((0, 0, distance)) ^ item.geom
                ).volume() < 1e-6
    report.update(
        head_poses=count,
        wire_poses=47,
        barrel_insertion_positions=39,
        shaft_diameter_mm=2 * snap.R,
        nominal_assembled_width_mm=2 * (stack.CAP + snap.PLATE),
        tip_recess_mm=round(stack.CAP + snap.PLATE - snap.END, 3),
        nominal_projection_from_bridge_mm=round(snap.END - stack.BRIDGE, 3),
        max_combined_outward_play_mm=2 * snap.PLAY,
        scope="Prescribed CAD deflection and seated stack with lobe play. No snap-force, fatigue, creep, ring retention or print-error model.",
    )
    (snap.OUT / "checks").mkdir(exist_ok=True)
    (snap.OUT / "checks/motion.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
