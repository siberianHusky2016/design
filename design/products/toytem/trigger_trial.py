"""Build the optional logo-up A1 trigger and verify its assembled hardware.

python -m design.products.toytem.trigger_trial
python -m design.products.toytem.trigger_trial --check-slice path/to/studio-output
"""

import argparse
from dataclasses import replace
from itertools import combinations
from pathlib import Path

import numpy as np

from design.components.hardware import screw

from . import check_plate, export, printing
from .assemblies.cam import Toytem
from .interfaces import BOLT_Y, FACE_DEPTH, PIVOT_Y, RADIUS, RAIL_X, SHORT_SEAT, SIDE
from .parts import keyed_trigger as stock
from .parts import logo_up, trigger
from .parts.geometry import post, yz
from .specs import BLUE
from .tests.assembly import clear
from .tests.keyed_trigger import _keys, _plain_cap

OUTPUT = Path("build/toytem-blue-trials/Toytem logo-up trigger A1.3mf")


def assembly(cam):
    keeper, body, cap = logo_up.wing(True), logo_up.wing(False), logo_up.cover()
    bolt, nut = map(logo_up.reverse, stock.hardware())
    pins = [
        yz(trigger.pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
        for side, _ in SIDE
    ]
    frame = cam.frame()
    for a, b in combinations((keeper, body, cap, frame, bolt, nut, *pins), 2):
        clear(a, b, "logo-up trigger assembly")
    gap = _keys(keeper, body)
    _plain_cap(stock.cover(), logo_up.reverse(body), stock.hardware()[0])
    driver = yz(post(3.3, SHORT_SEAT + screw.HEAD_HEIGHT, SHORT_SEAT + 32))
    driver = logo_up.reverse(driver.translate((RAIL_X, BOLT_Y, 0)))
    plug = logo_up.reverse(stock.cover(grip=False))
    for d in np.linspace(0, 14, 29):
        for obj in (keeper, body, frame):
            clear(nut.translate((0, -d, 0)), obj, ("nut access", d))
            clear(bolt.translate((-d, 0, 0)), obj, ("screw access", d))
            clear(driver.translate((-d, 0, 0)), obj, ("driver access", d))
        for obj in (body, bolt):
            clear(plug.translate((-d, 0, 0)), obj, ("plug insertion", d))
    assert (nut.translate((-0.5, 0, 0)) ^ keeper).volume() > 5
    assert (nut.translate((2, 0, 0)) ^ keeper).volume() > 5
    # Verify the entire disk of backing, including the area above the nut.
    skin = FACE_DEPTH - logo_up.LOGO_DEPTH
    disk = yz(post(logo_up.LOGO_R, skin - 1.2, skin, 0, logo_up.LOGO_CENTER_Y))
    assert (disk.translate((RAIL_X, 0, 0)) - keeper).volume() < 1e-5
    print(f"Reversed screw, nut and plug clear. Shoulder key gap {gap:.3f} mm.")


def build(project=OUTPUT, sliced=None):
    cam = Toytem(BLUE)
    assembly(cam)
    spec = replace(
        printing.plate_spec(cam, "trigger"),
        title="Toytem logo-up trigger",
        mixed_name="02 + 03 + 16 - Logo-up trial",
        description=(
            "Print this matched set with white in slot 1 and black in slot 2. "
            "The nut goes in the logo keeper. The screw enters the keyed body."
        ),
        grip=logo_up,
        logo_part=2,
    )
    parts = {
        2: ("Logo keeper", "black", logo_up.printable(True), False),
        3: ("Keyed body with screw seat", "black", logo_up.printable(False), False),
        16: ("Plain screw cover", "black", stock.cover_print(stock.cover()), False),
    }
    zones = export.layout(parts, spec=spec)
    if sliced is None:
        export.write_project(zones, project, spec=spec)
    else:
        export.verify(project, None, zones, spec=spec)
        check_plate.check(Path(sliced), parts, spec=spec)
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=OUTPUT)
    parser.add_argument(
        "--check-slice", type=Path, help="Bambu Studio output directory"
    )
    args = parser.parse_args()
    print(build(args.project, args.check_slice))
