"""Build an isolated V4.1 folder. This never starts a printer."""

import argparse
from pathlib import Path

from design.core.viewer import ROOT

from . import check, coupon, display, printing, viewer


def build(directory: Path, media=False):
    check.check()
    directory.mkdir(parents=True, exist_ok=True)
    printing.write(directory)
    coupon.write(directory)
    display.glb(directory)
    viewer.write(directory)
    if media:
        from . import detail, guide

        detail.write(directory)
        guide.write(directory)
        display.render(directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--media",
        action="store_true",
        help="Render the PDF, pin detail and studio image",
    )
    parser.add_argument("--output", type=Path, default=ROOT / "build/grigri/v4")
    args = parser.parse_args()
    build(args.output, args.media)
