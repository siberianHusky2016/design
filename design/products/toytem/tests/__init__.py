"""Run common fit tests once and verify each selected tabletop mechanism."""

from . import assembly, axle, family, keyed_trigger, motion
from .frame import check_frame


def check(cams, quick=False):
    if not __debug__:
        raise RuntimeError("Geometry checks require assertions. Run Python without -O.")
    cams = tuple(cams)
    if not cams:
        raise ValueError("Choose at least one Toytem size to check.")
    family.check(cams)
    # The shared joints have one definition across the family. Each lobe
    # size still needs an independent insertion and motion sweep.
    axle.check(cams[0])
    check_frame(quick)
    keyed_trigger.check(quick)
    for cam in cams:
        motion.keys(cam)
        motion.motion(cam, quick)
        if not quick:
            assembly.grip_clearance(cam)
        motion.solids(cam, quick)
