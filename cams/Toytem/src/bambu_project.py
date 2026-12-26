"""Backward-compatible imports for the original Toytem kit scripts."""

from design.components.printing import bambu

ORIGINS = bambu.ORIGINS
PITCH = bambu.PITCH
SETTINGS = bambu.SETTINGS
_metadata = bambu.metadata


def write_project(destination, plates, project_title="Toytem"):
    bambu.write_project(destination, plates, project_title)
