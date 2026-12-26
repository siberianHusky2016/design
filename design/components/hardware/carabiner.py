"""Standard Cam D accessory clip, in millimeters at its shared print origin."""

from pathlib import Path

import trimesh

PRINTS = Path(__file__).resolve().parents[3] / "carabiners/CamD/prints"


def frame():
    """Frame with the standard lighter reverse markings recessed into it."""
    return trimesh.load_mesh(PRINTS / "Cam D frame.stl")


def inlay():
    """Black artwork for both faces; import with frame as one multipart object."""
    return trimesh.load_mesh(PRINTS / "Cam D inlay.stl")


def gate():
    """Matching gate at the same scale as the standard frame."""
    return trimesh.load_mesh(PRINTS / "Cam D gate.stl")
