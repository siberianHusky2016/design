"""Higher open return for Blue, with the original V5.4 lobe seats and travel."""

from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import fit, setup
from .assemblies.cam import Toytem
from .parts import spring
from .specs import BLUE
from .tests import motion

OUTPUT = Path("build/toytem-blue-trials/Toytem Blue 44.5 degree spring trial A1.3mf")

# Distribute curvature around the strip while the tip and hub stay registered
# to the existing lobes. A plain spiral at this preload exceeds 1.2% strain.
RETURN = replace(
    spring.STRONG,
    width=0.975,
    r0=6.42,
    r1=11.50,
    turns=2.553,
    preload=44.5,
    offsets=(
        -0.145,
        0.092,
        0.343,
        0.635,
        -0.247,
        -0.441,
        -0.147,
        -0.056,
        0.54,
        -0.531,
        -0.827,
        -0.446,
    ),
)


class BlueTrial(Toytem):
    spring_spec = RETURN
    title = "Toytem Blue 1.25 · 44.5° trial"


def check(cam, quick):
    stock = Toytem(BLUE)
    assert spring.tip_key(RETURN).equals(spring.tip_key())
    for hand in (-1, 1):
        assert (cam.lobe(hand) - stock.lobe(hand)).volume() < 1e-6
        assert (stock.lobe(hand) - cam.lobe(hand)).volume() < 1e-6
    motion.keys(cam)
    pulls = np.linspace(0, cam.STROKE, 181)
    before = spring.ideal_trigger_force(stock.spring_spec, pulls)
    after = spring.ideal_trigger_force(cam.spring_spec, pulls)
    print("Pull (mm)  V5.4 (N)  Trial (N)  Increase")
    for i in (0, 20, 90, 180):
        print(
            f"{pulls[i]:9.1f}  {before[i]:8.3f}  {after[i]:9.3f}  {after[i] / before[i] - 1:8.1%}"
        )
    assert after[0] > 1.50 * before[0] and np.all(after > before)
    motion.motion(cam, quick)
    motion.solids(cam, quick)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=OUTPUT)
    parser.add_argument(
        "--check-slice", type=Path, help="Bambu Studio output directory"
    )
    parser.add_argument(
        "--quick", action="store_true", help="Sample fewer collision poses"
    )
    args = parser.parse_args()
    cam = BlueTrial(BLUE)
    if args.check_slice:
        fit.check(cam, args.check_slice, args.project, pair_only=True)
    else:
        check(cam, args.quick)
        fit.build(cam, args.project, pair_only=True)
        setup.build(cam, args.project.with_suffix(".pdf"), head_only=True)
        print(args.project)


if __name__ == "__main__":
    main()
