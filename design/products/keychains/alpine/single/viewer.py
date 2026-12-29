"""Build the Alpine Single GLB and standalone motion viewer."""

from ..shared.viewer import build as export
from . import mechanism


def build():
    export(mechanism)


if __name__ == "__main__":
    build()
