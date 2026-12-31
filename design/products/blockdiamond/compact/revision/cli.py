"""BlockDiamond family integration for the repository-wide design commands."""

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from design.core.release import publish
from shared.cams.paths import ROOT

from . import family_checks as tests
from .specs import SIZES

BUILD = ROOT / "build/blockdiamond/study12-family"
VERSION = "12.0"


def select(arg):
    if arg is None or arg.casefold() == "all":
        return list(SIZES.values())
    for spec in SIZES.values():
        if arg.casefold() in (
            spec.key,
            spec.size,
            "0" + spec.size,
            spec.size.lstrip("."),
        ):
            return [spec]
    raise ValueError("Choose Red .1, Orange .2 or Blue .3.")


def fingerprint():
    """Include dependencies outside the product and the resolved size table."""
    digest = hashlib.sha256(repr((sys.version, SIZES)).encode())
    family = Path(__file__).resolve().parents[2]
    for folder in (
        ROOT / "shared/cams",
        ROOT / "design/core",
        ROOT / "design/components",
        family,
    ):
        for src in sorted(folder.rglob("*")):
            if src.suffix in {".py", ".in", ".js", ".json", ".txt", ".LICENSE"}:
                digest.update(str(src.relative_to(ROOT)).encode())
                digest.update(src.read_bytes())
    return digest.hexdigest()


def validate(specs, quick=False, affected=False):
    """Only cache a complete family CAD pass. Slicer checks are separate."""
    out = BUILD.parent / ".tested" / "study12"
    marker = out / "family.json"
    key = fingerprint()
    if (
        affected
        and marker.is_file()
        and json.loads(marker.read_text())["inputs"] == key
    ):
        print(
            "All BlockDiamond sizes passed the last full CAD check. Inputs are unchanged."
        )
        return
    folder = out / ("quick" if quick else "full")
    report = tests.contract(specs)
    tests.shared_cad(folder)
    for spec in specs:
        tests.cad(spec, folder, quick)
    if key != fingerprint():
        raise RuntimeError(
            "Family inputs changed during the CAD check. Run the check again."
        )
    if not quick and len(specs) == len(SIZES):
        tests.write(marker, {"inputs": key, "contract": report})
    return folder


def release(args, specs, parser):
    """Make a local, versioned snapshot from a fresh family build."""
    from .family import build

    if args.version.removeprefix("v") != VERSION:
        parser.error(f"The current BlockDiamond family is v{VERSION}.")
    releases = ROOT / "releases/blockdiamond"
    target = releases / f"v{VERSION}"
    if target.exists():
        parser.error(f"Release already exists at {target}.")
    key = fingerprint()
    validate(specs, affected=True)
    releases.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=releases) as tmp:
        staging = Path(tmp) / target.name
        build(staging, specs, slicer=args.slicer, spp=args.spp)
        if fingerprint() != key:
            raise RuntimeError("Family inputs changed during the release.")
        # Publish the checked portable kits without the local Studio homes,
        # generated G-code or duplicate working meshes.
        dest = Path(tmp) / "release"
        dest.mkdir()
        for name in (
            "family.html",
            "README.md",
            "lineup.png",
            "B4-Study-12-Family.zip",
            "family-checks.json",
        ):
            (staging / name).rename(dest / name)
        tests.write(
            dest / "manifest.json",
            {
                "version": VERSION,
                "inputs": key,
                "sizes": [asdict(s) for s in specs],
                "sliced": bool(args.slicer),
                "physical_fit_verified": False,
            },
        )
        hashes = [
            f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
            for p in sorted(dest.iterdir())
        ]
        (dest / "SHA256SUMS").write_text("".join(hashes))
        publish(dest, target)
    print(f"Saved {target}")


def run(args, parser):
    try:
        specs = select(getattr(args, "size", None))
    except ValueError as exc:
        parser.error(str(exc))
    if getattr(args, "spp", None) is not None and args.spp < 1:
        parser.error("--spp must be positive.")
    if getattr(args, "slicer", None) is not None:
        args.slicer = args.slicer.resolve()
        if not args.slicer.is_file():
            parser.error(f"Missing Studio wrapper at {args.slicer}.")
    if args.command == "build":
        from .family import build

        root = BUILD if len(specs) > 1 else BUILD.parent / f"study12-{specs[0].key}"
        build(args.output or root, specs, args.slicer, args.spp)
    elif args.command == "test":
        validate(specs, quick=args.quick, affected=args.affected)
    elif args.command == "check-plate":
        if args.kind != "kit" or args.project:
            parser.error(
                "For BlockDiamond pass the family build folder, with --size all or one color."
            )
        tests.check_plates(args.slice_dir, specs)
    else:
        release(args, specs, parser)
