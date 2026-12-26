"""Toytem family entry points for the design CLI."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from design.core.release import publish
from shared.cams.paths import ROOT

from . import build, printing, tests
from .assemblies.cam import Toytem
from .specs import SIZES, VERSION


def size_key(arg):
    for spec in SIZES.values():
        if arg.casefold() in (spec.size, spec.name.casefold(), spec.size.rstrip("0")):
            return spec.size
    raise ValueError(f"Choose a Toytem size: {', '.join(SIZES)}")


def _key():
    """A full check covers all consumers of the shared solids and interfaces."""
    sources = [
        ROOT / "shared/cams" / name
        for name in ("contours.py", "paths.py", "requirements.txt")
    ]
    for directory in (
        Path(__file__).parent,
        ROOT / "design/components",
        ROOT / "design/core",
    ):
        sources.extend(
            p
            for p in directory.rglob("*")
            if p.suffix in (".py", ".js", ".in", ".json", ".LICENSE")
        )
    key = sha256(sys.version.encode())
    for p in sorted(sources):
        key.update(str(p.relative_to(ROOT)).encode())
        key.update(p.read_bytes())
    return key.hexdigest()


def validate(cams, *, quick=False, affected=False):
    """Only the full family sweep can set a reusable validation marker."""
    mark = build.OUTPUT.parent / ".tested" / "family.sha256"
    current = _key()
    if affected and mark.is_file() and mark.read_text() == current:
        print("Toytem family unchanged since the last full check.")
        return
    tests.check(cams, quick=quick)
    if not quick and len(cams) == len(SIZES) and current == _key():
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(current)


def release(cams):
    """Install a newer family release from specs.py."""
    target = ROOT / "releases" / "toytem" / f"v{VERSION}"
    if target.exists():
        raise FileExistsError(f"Release already exists: {target}")
    original = _key()
    validate(cams, affected=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / target.name
        # A validation sweep builds extra test solids. Manifold
        # can then choose different diagonals on planar faces. Use the same
        # fresh process as a normal build so exact mesh checks still apply.
        subprocess.run(
            [
                sys.executable,
                "-m",
                "design",
                "build",
                "toytem",
                "--all",
                "--output",
                str(stage),
            ],
            cwd=ROOT,
            check=True,
        )
        if _key() != original:
            raise RuntimeError(
                "Family inputs changed during release. Repeat the release."
            )
        manifest = stage / "manifest.json"
        manifest.write_text(
            json.dumps(
                {
                    "version": VERSION,
                    "inputs": original,
                    "sizes": list(SIZES),
                    "validation": "Full CAD checks. Slicing and physical fit are separate.",
                },
                indent=2,
            )
            + "\n"
        )
        with (stage / "SHA256SUMS").open("a") as sums:
            sums.write(f"{sha256(manifest.read_bytes()).hexdigest()}  manifest.json\n")
        publish(stage, target)
    print(f"Saved {target}")


def run(args, parser):
    try:
        key = size_key(args.size) if getattr(args, "size", None) is not None else None
    except ValueError as error:
        parser.error(str(error))
    cams = [Toytem(SIZES[key])] if key else [Toytem(s) for s in SIZES.values()]
    if args.command == "build":
        build.build(cams, args.output or build.OUTPUT)
    elif args.command == "test":
        validate(cams, quick=args.quick, affected=args.affected)
    elif args.command == "release":
        if args.version.removeprefix("v") != VERSION:
            parser.error(
                f"Toytem is V{VERSION}. Set VERSION in specs.py to start a new release."
            )
        release(cams)
    elif args.command == "check-plate":
        if args.kind == "axle":
            from . import axle_upgrade

            return axle_upgrade.check(cams[0], args.slice_dir, project=args.project)
        if args.kind == "fit":
            from . import fit

            return fit.check(cams[0], args.slice_dir, project=args.project)
        if args.kind == "red-springs" and not printing.is_red(cams[0]):
            parser.error("The red spring plate fits Toytem Red 1.50 only.")
        if args.project:
            from design.products.toytem import export as a1

            spec = printing.plate_spec(cams[0], args.kind)
            zones = a1.layout(cams[0].print_parts(), spec=spec)
            a1.verify_project(args.project, a1.color_zones(zones, spec=spec), spec=spec)
        printing.check_plate(cams[0], args.slice_dir, kind=args.kind)
    else:
        parser.error("Select build, test or check-plate for Toytem.")
