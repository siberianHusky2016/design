"""A1 fit sample and replacement parts for the Blue .3 draw screw."""

from . import cam, lock_jobs

# Match the socket layers and bridge direction of the full sequential plate.
DRAW = lock_jobs.LockVariant(
    cam.OUT.parent / "draw-lock",
    "Draw",
    "01_draw_rail",
    "02_draw_loop",
    socket_layer="0.09",
    socket_angle="180",
    wedge="26_draw_wedge",
)

if __name__ == "__main__":
    lock_jobs.main(DRAW)
