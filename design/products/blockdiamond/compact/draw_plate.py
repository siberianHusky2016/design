"""Build and verify the complete Blue .3 A1 print with a draw screw."""

from . import lock_plate
from .draw_jobs import DRAW

if __name__ == "__main__":
    lock_plate.main(DRAW)
