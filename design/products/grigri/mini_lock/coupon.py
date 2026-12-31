"""A1 fit coupons for the same stud, slot and spring as the 43% Mini.

Print the socket opening down in white PLA and the stud up in black PETG.
Point both rounded ends the same way. Lower the large opening onto the
stud. Push the white slider 7.8 mm along the arrow until the ends align.
"""

import numpy as np
from shapely import Polygon, box

from design.core.geometry import mesh_of

from .. import model as m
from .. import printing as common
from . import model as lock
from . import printing

OUTPUT = printing.OUTPUT / "coupons"
SOCKET = "Fit-01-White-PLA-A1"
BUTTON = "Fit-02-Black-PETG-A1"


def parts():
    """Return the pair at the locked position, with the seam at Z = 0."""
    # The matching round ends show both orientation and full engagement.
    shape = box(-6.4, -13.5, 6.4, 13.5).buffer(-1.2).buffer(1.2)
    shape -= box(-8, 8, 8, 15) - box(-6.4, -10, 6.4, 13.5).buffer(-4).buffer(4)
    roof = lock.DEPTH + 1.6
    plate = m.slab(shape, 0, roof)
    arrow = Polygon(
        [
            (-0.65, -6),
            (0.65, -6),
            (0.65, 2),
            (3.1, 2),
            (0, 6.4),
            (-3.1, 2),
            (-0.65, 2),
        ]
    )
    plate -= m.slab(arrow, roof - 0.4, roof + 0.2)
    rigid = plate - lock.track() - lock.relief()
    socket = rigid + lock.catch()
    base = m.slab(shape, -2.0, 0) + lock.stud()
    assert (socket ^ base).volume() < 1e-6
    for travel in np.linspace(0, lock.TRAVEL, 40):
        moved = base.translate((0, travel, 0))
        assert (moved ^ rigid).volume() < 1e-6
    # The free tooth must intercept the stud before it reaches the end.
    assert (base.translate((0, lock.TOOTH_Y, 0)) ^ lock.catch()).volume() > 0.01
    return socket, base


def write(directory=OUTPUT):
    directory.mkdir(parents=True, exist_ok=True)
    socket, base = parts()
    for file, body, name, color, note in [
        (BUTTON, base, "Black PETG stud", lock.BLACK, "Keep the stud up."),
        (SOCKET, socket, "White PLA slider", lock.WHITE, "Keep the arrow up."),
    ]:
        # Use the single-spool project layout, then apply the PLA profile
        # and bridge direction from the white core for the socket.
        cfg = printing.settings(False)
        cfg.update(enable_support="0", enable_prime_tower="0")
        if file == SOCKET:
            front = printing.settings(True)
            for key in (
                *printing.PLA,
                "default_filament_profile",
                "filament_colour",
                "default_filament_colour",
                "extruder_colour",
            ):
                cfg[key] = front[key][:1]
            cfg["bridge_angle"] = front["bridge_angle"]
        mesh = mesh_of(body)
        common.color_part(
            directory / (file + ".3mf"),
            mesh,
            [(name, mesh)],
            [color],
            name + " - Mini fit test",
            note + " Test only. Do not install on the keychain.",
            print_profile=cfg,
        )


if __name__ == "__main__":
    write()
