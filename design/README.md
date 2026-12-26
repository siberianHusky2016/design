# The MildCountry family

Red #1, Gold #2 and Blue #3 use [one assembly](products/mildcountry/assemblies/cam.py). Each build selects one [size specification](products/mildcountry/specs.py). The [V2.5 kit](../releases/mildcountry/v2.5/index.html) shares eight pieces across sizes. Physical fit and fatigue tests remain open.

**Use these models only as tabletop toys. Never use them for climbing or load support.**

## Interactive preview

The [offline family viewer](../cams/MildcountryV2/docs/family/assembly.html) opens with all three sizes at one scale. Each column uses the CAD geometry and trigger travel for its size. The size buttons preserve the camera direction, selected part and trigger position. The comparison uses the same percentage of travel for each trigger.

A full build writes `build/mildcountry/v2.5/family.html` and an `assembly.html` in each size folder. The family file contains the models and viewer code. It works on its own. The size pages also link to the local print projects. A single-size build includes only the requested cam.

After a full build, use Playwright and Chromium to check the controls and refresh the GitHub preview. The renderer updates the [standalone HTML and both README images](../cams/MildcountryV2/docs/family/) from the same models. The versioned releases retain their original print files and viewers.

```sh
python -m pip install playwright
python -m playwright install chromium
python design/products/mildcountry/tests/viewer.py build/mildcountry/v2.5
python design/products/mildcountry/bench/render.py
```

If you already have Chromium, set `CHROMIUM_BIN` to its executable path and skip the browser installation.

## Build and test

Use Python 3.12 in a virtual environment. Run these commands from the repository root.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design build mildcountry --all
python -m design test mildcountry --all
```

Open `build/mildcountry/v2.5/index.html`. Each size directory contains the A1 projects, 13 STLs in a ZIP, an offline assembly viewer, a bench guide and `kit.json`. The JSON lists the printed pieces, hardware, wire marks and trigger travel. Print the shared set once per cam, then choose a five-piece size kit. Each size also has a complete one-plate project and a four-plate project.

| Task | Command |
| --- | --- |
| Build only Red | `python -m design build mildcountry --size 1` |
| Run a short motion check for Blue | `python -m design test mildcountry --size 3 --quick` |
| Retest after a change | `python -m design test --affected` |
| Rebuild Gold V2.5 and check the archived V2.3 files | `python -m design build mildcountry --size 2 --verify-gold` |
| Check a Bambu Studio slice of Red | `python -m design check-plate mildcountry --size 1 SLICER_OUTPUT_DIR` |

The full test checks the joints, markings, snap tips, 225 lobe positions and 1,125 assembly positions per size. The full test includes four cases with each end plate at the limit of its travel. The fast test samples three positions for each distribution of lateral play. Only a full pass updates the test cache. The affected check includes the whole family for changes to shared code. It also checks that shared meshes match and that a radius edit changes only the four lobes.

For slicing, use Bambu Studio on each 3MF separately. Keep the saved layout. The CLI options are `--orient 0 --arrange 0 --slice 0`. Each output directory must contain `result.json` and the plate G-code. For a custom build path, pass `--project PATH_TO_3MF` to `check-plate`.

## Where to make a change

| Change | Source | What consumes it |
| --- | --- | --- |
| Size, lobe radius, grooves, wire eye and sweep | [Size specifications](products/mildcountry/specs.py) | Lobe shape, stops, motion, markings and wire paths |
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

## V2.5 print routes

Use the [illustrated guide](../cams/MildcountryV2/docs/MildCountry%20V2.5%20bench%20guide.pdf) for the axle orientation and wire marks. Use the saved A1 projects with PETG, a 0.4 mm nozzle and textured PEI.

| Starting point | What to print | Pieces |
| --- | --- | ---: |
| Upgrade a V2.4 cam | [Upgrade from V2.4](../releases/mildcountry/v2.5/MildCountry%20V2.5%20Upgrade%20from%20V2.4%20A1.3mf) | 5 |
| Check the fit first | Axle fit, then Complete fit set, then a size kit | 3 + 5 + 5 |
| Batch common hardware | Shared, then a size kit | 8 + 5 |
| Build one entire cam | A complete one-plate or by-color project | 13 |

Axle fit includes both shafts and the actual bridge. Complete fit set adds only the trigger, caps and spacers. A size kit contains one marked stem and four matching lobes. The V2.5 shafts need the keyed bridge from V2.4 or V2.5. The 3MF carries the axle settings and trigger lettering. A single-body STL has neither.

The upgrade from [V2.4](../releases/mildcountry/v2.4/index.html) uses the same bridge, stem, four lobes and two spacers. Replace the trigger, both axles and both end plates. The two upgrade plates use an estimated 17.5 g of PETG and take 1 h 42 min on the A1.

Use four new 180 mm lengths of 0.61 mm wire and eight new #2 crimp tubes. Use the wire marks for the correct size on page 4 of the guide. Center each upper tube between the lobe faces. For V2.3 and earlier, print the full kit.

## Trigger and end plates

The [trigger](../releases/mildcountry/v2.5/trigger.png) spans 68.4 mm. Each wing extends 3.6 mm farther than on V2.4. Each pair of wire holes moves 1.5 mm toward the stem. The distance from the outer flare to the tip increases from 10.87 to 15.97 mm.

The [finger gauges](products/mildcountry/finger_fit.py) rest on the trigger mesh at a fixed distance of 28.5 mm from the stem axis. The [3D viewer](../cams/MildcountryV2/docs/family/assembly.html#compare/fingers) shows the projected gap to the nearest wire or crimp. The 20 mm gauge clears by at least 1.82 mm across all three sizes at nominal spacing. The 22 mm gauge clears by 0.87 mm.

Finger position matters, especially for the wider gauge. With its center 1 mm closer to the stem, the 22 mm gauge overlaps the projected wire or crimp by 0.14 mm. With its center 1 mm farther out, the gap increases to 1.88 mm. The gauge still rests on the rounded wing in both positions. Gloves and crimp shape can also change the result.

The [end plates](../releases/mildcountry/v2.5/end-plate.png) retain both 8 mm seats. The curved link narrows from 12.4 to 5.8 mm and thins from 6.8 to 3.2 mm. Remove the supports under the link and inside both seats. Press on both round ends together.

The [snap tips](../releases/mildcountry/v2.5/snap-fit.svg) extend 0.15 mm farther at each end. Both axles measure 74.90 mm. Each hook overlaps its seat by 0.33 mm, up from 0.25 mm. Axial clearance increases from 0.10 to 0.25 mm per end. Each outer groove on axle B moves 0.25 mm toward its end plate. This change keeps the ring on the straight section of the stud through the extra travel. The smallest modeled clearance to the stud bevel is 0.21 mm. The [checklist](products/mildcountry/TODO.md) covers ring contact, snap engagement and finger comfort.

## Axle print and fit

Both shafts print lengthwise. A 0.40 mm flat gives each shaft a continuous bed contact surface. The shaft diameter remains 5.80 mm. The matching bridge has a 6.20 mm bore and a 0.25 mm entry chamfer. Nominal clearance is 0.20 mm per side. Point both flats toward the loop.

The white hardware uses 0.12 mm layers above a 0.20 mm first layer. Each axle has eight walls, solid fill in the remaining space and a 35 mm/s outer wall target. Only the split tips need support. The trigger uses six walls and 40% gyroid infill. Its two wire sections measure 110.21 and 85.98 mm², compared with 97.81 and 85.92 mm² on V2.4.

The flat retains 97.0% of the original shaft area and 98.8% at the grooves. It reduces the solid section’s minimum second moment of area by approximately 10% along the barrel. Extrusion and geometry checks cannot establish printed strength or fatigue life. See [Prusa’s perimeter guidance](https://help.prusa3d.com/article/layers-and-perimeters_1748) for the effect of shell walls.

## Compatibility and releases

The [V2.3 checksums](../releases/mildcountry/v2.3/SHA256SUMS) identify the four [original Gold print files](../cams/MildcountryV2/docs/metal-study/). Historical Gold scripts use the local Git object for commit `78c32d9`. Run them in a separate Python process. The active builder is independent of Git history.

For a new local snapshot, run `python -m design release mildcountry --version VERSION` with a numeric version. The command requires full CAD checks and can reuse matching full-test results. It saves projects, the viewer, guides, inputs and checksums under `releases/mildcountry/`. It refuses to overwrite an existing version. Slicing and physical tests remain separate.
