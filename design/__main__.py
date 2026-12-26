"""Build, test and snapshot parametric tabletop models from the repository root."""

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from design.products.mildcountry import build, printing
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import SIZES

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/mildcountry/v2.5"
RELEASES = ROOT / "releases/mildcountry"
BASELINE = RELEASES / "v2.3/SHA256SUMS"
ARCHIVED_GOLD = ROOT / "cams/MildcountryV2/docs/metal-study"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_gold(directory):
    """Compare complete archives, including transforms and multi-material assignments."""
    for row in BASELINE.read_text().splitlines():
        expected, name = row.split("  ", 1)
        if digest(directory / name) != expected:
            raise ValueError(f"{name} differs from the frozen V2.3 reference")
    print("Gold V2.3: all four print files match the frozen checksums.")


def test_key(spec):
    """Conservatively retest all consumers of a changed shared implementation."""
    files = [
        ROOT / "shared/artwork.scad",
        ROOT / "shared/cams/contours.py",
        ROOT / "shared/cams/requirements.txt",
    ]
    # Other product families can change during a long motion sweep. Include
    # the whole shared library, but only this family's private parts and assets.
    products = ROOT / "design/products"
    files += [
        p
        for p in (ROOT / "design").rglob("*")
        if p.suffix in {".py", ".in", ".json", ".svg", ".png"}
        and (
            products not in p.parents
            or p.parent == products
            or (products / "mildcountry") in p.parents
        )
    ]
    stamp = hashlib.sha256(repr((sys.version, spec)).encode())
    for path in sorted(files):
        stamp.update(str(path.relative_to(ROOT)).encode())
        stamp.update(path.read_bytes())
    return stamp.hexdigest()


def test_sizes(specs, *, affected=False, quick=False):
    from design.products.mildcountry.tests import family, validate

    if len(specs) > 1:
        family.check()
    for spec in specs:
        marker = BUILD / ".tested" / str(spec.size)
        key = test_key(spec)
        if affected and marker.exists() and marker.read_text() == key:
            print(f"{spec.accent}: no changed inputs since full validation.")
            continue
        validate(MildCountry(spec), quick=quick)
        if not quick and key == test_key(spec):
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(key)


def build_sizes(specs, destination):
    destination.mkdir(parents=True, exist_ok=True)
    printing.export_common(MildCountry(SIZES[2]), destination)
    for spec in specs:
        build.build(spec, destination / build.folder(spec))
    build.index(specs, destination)
    if destination == BUILD:
        (destination.parent / "index.html").write_text(
            '<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=v2.5/index.html">'
            '<title>MildCountry</title><a href="v2.5/index.html">MildCountry V2.5</a>'
        )


def release(specs, version):
    """Create a local, write-once snapshot. No uploads and no printer connection."""
    if not re.fullmatch(r"v?\d+\.\d+(?:\.\d+)?", version):
        raise ValueError("Use a numeric release version, e.g. 2.3")
    tag = "v" + version.removeprefix("v")
    target = RELEASES / tag
    if target.exists():
        raise FileExistsError(f"Release already exists: {target}")
    inputs = {s.accent: test_key(s) for s in specs}
    # Reuse only full-suite results for identical sources, assets and specs.
    test_sizes(specs, affected=True)
    RELEASES.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=RELEASES) as temp:
        staging = Path(temp) / tag
        build_sizes(specs, staging)
        if inputs != {s.accent: test_key(s) for s in specs}:
            raise RuntimeError("Inputs changed during validation. Repeat the release.")
        manifest = {
            "version": tag,
            "sizes": [asdict(s) for s in specs],
            "inputs": inputs,
            "checks": "CAD and export checks passed. Physical fit and slicing are separate.",
        }
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        hashes = [
            f"{digest(p)}  {p.relative_to(staging)}\n"
            for p in sorted(staging.rglob("*"))
            if p.is_file()
        ]
        (staging / "SHA256SUMS").write_text("".join(hashes))
        staging.rename(target)
    print(f"Saved {target}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m design", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "test", "release", "check-plate"):
        sub = commands.add_parser(name)
        sub.add_argument(
            "product",
            choices=("mildcountry", "toytem"),
            **({"nargs": "?", "default": "mildcountry"} if name == "test" else {}),
        )
        if name in ("build", "test"):
            selection = sub.add_mutually_exclusive_group()
            selection.add_argument(
                "--size", help="MildCountry number or Toytem color / catalog size"
            )
            selection.add_argument(
                "--all", action="store_true", help="All three sizes (default)"
            )
            sub.add_argument(
                "--verify-red",
                action="store_true",
                help="Compare Toytem Red to the V3.10 archive",
            )
            if name == "test":
                selection.add_argument(
                    "--affected",
                    action="store_true",
                    help="Skip sizes with unchanged validated inputs",
                )
                sub.add_argument(
                    "--quick",
                    action="store_true",
                    help="Three motion samples per stack position",
                )
            else:
                sub.add_argument("--output", type=Path)
                sub.add_argument(
                    "--verify-gold",
                    action="store_true",
                    help="Check the archived V2.3 print files against their original hashes",
                )
        elif name == "release":
            sub.add_argument("--version", required=True)
        else:
            sub.add_argument("--size", required=True)
            sub.add_argument(
                "--kind",
                choices=(
                    "kit",
                    "shared",
                    "sized",
                    "red-springs",
                    "fit",
                    "trigger",
                    "axle",
                ),
                default="kit",
                help="Toytem plate to check",
            )
            sub.add_argument("slice_dir", type=Path)
            sub.add_argument(
                "--project", type=Path, help="Override the 3MF under build/"
            )
    args = parser.parse_args(argv)
    if not __debug__:
        parser.error("CAD validation requires assertions. Run Python without -O.")
    if args.product == "toytem":
        from design.products.toytem import cli

        return cli.run(args, parser)
    if getattr(args, "verify_red", False) or getattr(args, "kind", "kit") != "kit":
        parser.error("--verify-red and --kind apply to Toytem.")
    if getattr(args, "size", None):
        if args.size not in {str(s) for s in SIZES}:
            parser.error(f"Choose a MildCountry size from {list(SIZES)}")
        args.size = int(args.size)
    specs = [SIZES[args.size]] if getattr(args, "size", None) else list(SIZES.values())
    if args.command == "build":
        build_sizes(specs, args.output or BUILD)
        if args.verify_gold:
            verify_gold(ARCHIVED_GOLD)
    elif args.command == "test":
        test_sizes(specs, affected=args.affected, quick=args.quick)
    elif args.command == "check-plate":
        from design.products.mildcountry import check_plate

        cam = MildCountry(specs[0])
        kind, _ = check_plate.read_job(args.slice_dir)
        projects = printing.common_projects(BUILD) | printing.projects(
            cam, BUILD / build.folder(cam.spec)
        )
        project = args.project or projects[kind]
        check_plate.check(cam, args.slice_dir, project)
    else:
        if (RELEASES / ("v" + args.version.removeprefix("v"))).exists():
            parser.error("A release with this version already exists.")
        release(specs, args.version)


if __name__ == "__main__":
    main()
