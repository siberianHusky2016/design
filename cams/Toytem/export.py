"""Export the Toytem print files and the shared fit gauge."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from shared.cams.export_kits import export

    export("Toytem")
