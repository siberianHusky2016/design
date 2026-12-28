"""Nominal installation from the rear flange, including the unloaded approaches."""

from itertools import combinations

import numpy as np

from design.components.hardware import screw
from design.core.geometry import post

from ..compact.check import disjoint
from ..enclosed.insertion import axial_sweep
from . import mechanism as m
from . import spiral

HOLD = 1.0
SLOT_PLAY = 2.0
FORK_PLAY = 1.0
START_LEFT = -(spiral.PRELOAD + HOLD + SLOT_PLAY + FORK_PLAY)


def winding(left):
    # The strip is free until both sets of contact faces have met.
    free = START_LEFT + SLOT_PLAY
    hub_angle = max(left, free)
    angle = max(-spiral.PRELOAD, hub_angle + HOLD)
    return m.spring_local(angle).rotate((0, 0, hub_angle))


def check():
    held = m.assembly(HOLD, HOLD)
    stack = {"Sleeve L": held["Sleeve L"]}

    def insert(name, part=None, sign=1, path=None):
        if part is None:
            part = held[name]
        if path is None:
            path = axial_sweep(part, sign)
        for other, body in stack.items():
            disjoint(path, body, ("insert", name, other))
        stack[name] = part
        return path

    insert("Outer L")
    stop = insert("Frame").min_gap(stack["Outer L"], 1)
    assert stop > 0.09
    insert("Inner L", m.moving(-1, START_LEFT)[0])
    relaxed = winding(START_LEFT)
    key_gap = insert("Spring", relaxed).min_gap(stack["Inner L"], 1)
    assert key_gap > 0.17
    fork_gap = insert("Inner R").min_gap(relaxed, 1)
    assert fork_gap > 0.17
    # With the right grip held near the open stop, rotate only the rear
    # inner lobe counterclockwise. Check all intermediate winding poses.
    for left in np.arange(START_LEFT, HOLD + 0.01, 0.25):
        stack["Inner L"] = m.moving(-1, left)[0]
        stack["Spring"] = winding(left)
        for (n, p), (k, q) in combinations(stack.items(), 2):
            if n in ("Spring", "Inner L") or k in ("Spring", "Inner L"):
                disjoint(p, q, ("wind", left, n, k))
    assert abs((stack["Spring"] - held["Spring"]).volume()) < 1e-6
    path = insert("Outer R")
    assert path.min_gap(stack["Frame"], 1) > 0.25
    assert path.min_gap(stack["Inner L"], 1) > 0.19
    insert("Sleeve R")
    insert("Nut", sign=-1)
    # Include every rotational position of the head and threaded shank.
    bolt = post(screw.THREAD + 0.025, 20 - m.TIP, m.TIP)
    bolt += post(screw.HEAD_DIAMETER + 0.04, 20 - m.HEAD, m.HEAD)
    assert abs((held["Screw"] - bolt).volume()) < 1e-6
    insert("Screw", path=bolt)
    assert stack.keys() == held.keys()
    print(f"Key entry gap {key_gap:.3f}, fork entry gap {fork_gap:.3f} mm")
    print(
        f"Fit rear inner at {START_LEFT:g}°, wind to +{HOLD:g}°, then install front post and axle"
    )


if __name__ == "__main__":
    check()
