"""Run common fit tests once and verify each selected tabletop mechanism."""

from cams.Toytem.src.v3 import check as red_check

from . import family, motion
from .family import verify_red as verify_red


def check(cams, quick=False):
    if not __debug__:
        raise RuntimeError("Geometry checks require assertions. Run Python without -O.")
    cams = tuple(cams)
    if not cams:
        raise ValueError("Choose at least one Toytem size to check.")
    family.check(cams)
    # These tests cover identical frame, grip, hardware and spring blanks.
    if not quick:
        red_check.fit()
        red_check.frame_features()
        red_check.finish()
        red_check.rocker_fit()
        red_check.spring_screen()
    for cam in cams:
        motion.keys(cam)
        motion.motion(cam, quick)
        if not quick:
            red_check.grip_clearance(cam)
        motion.solids(cam, quick)
