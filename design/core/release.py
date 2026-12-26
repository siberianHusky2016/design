"""Install a validated cam release. Git holds previous releases."""

import re
import shutil
import subprocess
from pathlib import Path

VERSION = re.compile(r"v(\d+\.\d+(?:\.\d+)?)")


def _version(name):
    match = VERSION.fullmatch(name)
    if not match:
        raise ValueError(f"Expected a version directory, got {name}")
    major, minor, *patch = map(int, match[1].split("."))
    return major, minor, patch[0] if patch else 0


def _check_previous(path):
    """Retire only a complete, committed snapshot with no local changes."""
    if path.is_symlink() or not (path / "manifest.json").is_file():
        raise ValueError(f"Unrecognized release directory: {path}")
    git = ["git", "-C", str(path.parent)]
    subprocess.run(
        [*git, "ls-files", "--error-unmatch", "--", f"{path.name}/manifest.json"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    dirty = subprocess.check_output(
        [
            *git,
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--ignored",
            "--",
            path.name,
        ]
    )
    if dirty:
        raise RuntimeError(f"Save local changes to {path} before replacing it.")


def publish(stage: Path, target: Path):
    """Install a newer snapshot before retiring clean tracked predecessors."""
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"Release already exists: {target}")
    if not all((stage / f).is_file() for f in ("manifest.json", "SHA256SUMS")):
        raise ValueError(f"Incomplete release: {stage}")
    version = _version(target.name)
    old = [
        p for p in target.parent.iterdir() if p.is_dir() and VERSION.fullmatch(p.name)
    ]
    for previous in old:
        if _version(previous.name) >= version:
            raise ValueError(f"{target.name} must be newer than {previous.name}.")
        _check_previous(previous)
    stage.rename(target)
    for previous in old:
        shutil.rmtree(previous)
