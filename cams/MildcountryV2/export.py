"""Build the MildCountry V2 tabletop print projects and their numbered maps."""

import argparse
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from cams.MildcountryV2.src.printing import export

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check existing prints without writing")
    export(check=parser.parse_args().check)
