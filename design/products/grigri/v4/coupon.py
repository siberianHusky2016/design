"""Support-free V4.1 handle return test for a #6-32 × 3/8 in machine screw."""

from dataclasses import replace
from pathlib import Path

import numpy as np
from shapely import LineString

from design.components.hardware import screw
from design.components.printing import bambu as bp
from design.core.geometry import circle, mesh_of
from design.products.keychains.alpine.pull.plate import _layout

from ..model import H, cylinder, slab
from .model import BORE, HANDLE_BAND, HUB, PEG, arc, nut_trap
from .printing import _settings
from .stopper import HANDLE_ENTRY, HEIGHT, pin, port

# Both pegs and the lid clearance match the handle.
# The two ends of the slot provide the 0 and 120 degree stops on this test.
DECK = 3.6
BAND = replace(HANDLE_BAND, z=DECK + 0.7)
SEAT = 6.2


def _paddle(direction):
    end = H + np.array([0, direction * 25])
    tab = LineString([H, end]).buffer(5.2, quad_segs=24)
    return (circle(27.6, *H) | tab).buffer(1.4).buffer(-1.4)


def parts():
    """Return solids in assembled coordinates, with the lid printed upside down."""
    # A short pilot locates the stationary paddle. The flange and the shoulder
    # trap the moving paddle with 0.2 mm axial and 0.3 mm radial clearance.
    sleeve = cylinder(H, 11.6, 0, 0.8) + cylinder(H, 7.5, 0.6, 2.2)
    sleeve += cylinder(H, 5.8, 2, 2.8)
    sleeve -= cylinder(H, BORE, -1, 3)
    rotor = slab(_paddle(-1), 0.8, 2.0)
    rotor -= cylinder(H, 8.1, 0, 3)
    rotor += pin(BAND.moving(0), 1.8, DECK)
    plate = slab(_paddle(1) - (arc(BAND) | port(BAND, HANDLE_ENTRY)), 2.2, DECK)
    plate += cylinder(H, 2 * HUB, 3.4, 5.4)
    plate += pin(BAND.fixed, 3.4, DECK)
    plate -= cylinder(H, 6.3, 2.0, 3.0)
    plate -= cylinder(H, BORE, 2.9, 6)
    # Keep the plain nut above the loop, even if the nut has sharp corners.
    cap = cylinder(H, 25.6, DECK + HEIGHT + 0.4, 7.8) + cylinder(H, 11.2, 5.4, 7.8)
    cap -= nut_trap(H, SEAT, 8.0)
    cap -= cylinder(H, BORE, 5.0, 6.4)
    return {
        "A - flanged sleeve": sleeve,
        "B - moving paddle": rotor,
        "C - slotted paddle": plate,
        "D - keeper and nut seat": cap,
    }


def _check(solids):
    sleeve, rotor, plate, cap = solids.values()
    assert 0.3 < 3 * screw.INCH / 8 - SEAT - screw.NUT_H < 0.5
    assert (sleeve ^ plate).volume() < 1e-6
    assert (plate ^ cap).volume() < 1e-6
    slot = arc(BAND)
    for angle in np.linspace(0, BAND.travel, 121):
        assert slot.contains(circle(PEG, *BAND.moving(angle)))
    for angle in (-1, BAND.travel + 1):
        assert not slot.contains(circle(PEG, *BAND.moving(angle)))
    for angle in (0, 40, 80, BAND.travel):
        moving = rotor.translate((*-H, 0)).rotate((0, 0, angle)).translate((*H, 0))
        loop = BAND.solid(angle)
        for fixed in (sleeve, plate, cap):
            assert (moving ^ fixed).volume() < 1e-6
            assert (loop ^ fixed).volume() < 1e-6
        assert (loop ^ moving).volume() < 1e-6


def write(directory: Path):
    solids = parts()
    _check(solids)
    bodies = [
        (name, mesh_of(body.rotate((180, 0, 0)) if name.startswith("D") else body))
        for name, body in solids.items()
    ]
    _layout([t for _, t in bodies])
    cfg = _settings(reprint=True)
    for key, value in cfg.items():
        if key in ("different_settings_to_system", "inherits_group"):
            value.pop(-2)
        elif (
            isinstance(value, list)
            and len(value) == 2
            and not (key.startswith("machine_") or key == "start_end_points")
        ):
            value.pop()
    cfg.update(enable_prime_tower="0", flush_volumes_matrix=["0"])
    files = bp.project_files(
        [("White PETG", "#FFFFFF", bodies)], "V4.1 elastic test", profile=cfg
    )
    files[bp.MODEL] = files[bp.MODEL].replace(
        "Print each plate once with its own PETG filament.",
        "Use one #6-32 x 3/8 inch machine screw, a plain nut and an 11 x 1 mm loop.",
    )
    bp.archive(directory / "Elastic-test-A1.3mf", files)
