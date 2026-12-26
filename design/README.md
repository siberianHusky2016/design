# The MildCountry family

Red #1, Gold #2 and Blue #3 use [one assembly](products/mildcountry/assemblies/cam.py). Each build selects one [size specification](products/mildcountry/specs.py). Red and Blue are prototypes. Gold matches the V2.3 print reference.

**Use these models only as tabletop toys. Never use them for climbing or load support.**

## Build and test

Use Python 3.12 in a virtual environment. Run these commands from the repository root.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design build mildcountry --all
python -m design test mildcountry --all
```

Open `build/mildcountry/index.html`. Each size directory contains the A1 projects, 13 STLs in a ZIP, an offline assembly viewer, a bench guide and `kit.json`. The JSON lists the printed pieces, hardware, wire marks and trigger travel. Only Gold has an eight-piece V2.2 upgrade project.

| Task | Command |
| --- | --- |
| Build only Red | `python -m design build mildcountry --size 1` |
| Run a short motion check for Blue | `python -m design test mildcountry --size 3 --quick` |
| Retest after a change | `python -m design test --affected` |
| Compare the rebuilt Gold projects and ZIP with V2.3 | `python -m design build mildcountry --size 2 --verify-gold` |
| Check a Bambu Studio slice of Red | `python -m design check-plate mildcountry --size 1 SLICER_OUTPUT_DIR` |

The full test checks the joints, markings, snap tips, 225 lobe positions and 625 assembly positions per size. The fast test samples three positions for each distribution of lateral play. Only a full pass updates the test cache. The affected check includes the whole family for changes to shared code. It also checks that shared meshes match and that a radius edit changes only the four lobes.

For slicing, use Bambu Studio on each 3MF separately. Keep the saved layout. The CLI options are `--orient 0 --arrange 0 --slice 0`. Each output directory must contain `result.json` and the plate G-code. For a custom build path, pass `--project PATH_TO_3MF` to `check-plate`.

## Where to make a change

| Change | Source | What consumes it |
| --- | --- | --- |
| Size, lobe radius, grooves, wire eye, sweep, rest position | [Size specifications](products/mildcountry/specs.py) | Lobe shape, stops, motion, markings and wire paths |
| Trigger and rail fit | [RailFit](components/joints/rail.py) | Both the rail and the opening, including the guide rib |
| Screw seat and keyed pilot | [StemJoint](components/joints/keyed.py) | Stem, bridge, fastener placement and assembly checks |
| Shaft, collar and bearing geometry | [SnapAxleFit](components/joints/snap_axle.py) | Axles, caps, bearing pockets, spacers and lobes |
| Trigger lettering or thumb loop | [Trigger](products/mildcountry/parts/trigger.py) and [thumb loop](products/mildcountry/parts/thumb_loop.py) | All three active sizes |
| WC ring and both bars | [OpenSCAD artwork](../shared/artwork.scad) via [the WC reader](components/markings/wc.py) | The three stems and OpenSCAD consumers |
| Crimp and cable geometry | [Wire hardware](components/hardware/wire.py) and [routing](products/mildcountry/parts/wires.py) | Ports, crimp positions, wire gauges and clearance checks |
| Printer settings and layout | [Shared profiles](components/printing/profiles.py) and [MildCountry plates](products/mildcountry/printing.py) | A1 and P1S consumers use their respective profiles |

The [core](core/) provides solids, transforms, mesh conversion and collision checks. Components have no product imports. The [parts](products/mildcountry/parts/) and [assemblies](products/mildcountry/assemblies/) select compatible components. A design change reaches every consumer on its next build. Existing print files stay fixed.

For example, this variation gives both the stem and trigger the same fit contract.

```python
from design.components.joints.rail import RailFit
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.specs import SIZES

fit = RailFit(width=10.0)
cams = [MildCountry(spec, rail=fit) for spec in SIZES.values()]
assert all(cam.rail.opening_width == 10.5 for cam in cams)
```

## Compatibility and releases

The shared print IDs are trigger 03, spacers 05/09, caps 07/11 and axles 12/13. Keep the bridge, stem and four lobes together by size. The nominal stem tip is 5.10 mm on Red and Gold and 3.19 mm on Blue. The shorter Blue tip leaves room for the nut below the trigger stop. Check fit and return on unloaded physical prints.

The [V2.4 TODO](products/mildcountry/TODO.md) covers the interchangeable bridge and the five remaining size-specific prints.

The [V2.3 checksums](../releases/mildcountry/v2.3/SHA256SUMS) identify the four [original Gold print files](../cams/MildcountryV2/docs/metal-study/). Other historical designs retain their existing build commands. The shared writer and geometry helpers also serve the earlier kits.

For a new local snapshot, run `python -m design release mildcountry --version VERSION` with a numeric version. The command runs the full CAD tests and builds all sizes in a new directory under `releases/mildcountry/`. It records inputs, outputs and checksums. It refuses to overwrite an existing version. Slicing and physical tests remain separate.
