# The MildCountry family

Red #1, Gold #2 and Blue #3 use [one assembly](products/mildcountry/assemblies/cam.py). Each build selects one [size specification](products/mildcountry/specs.py). The [V2.7 kit](../releases/mildcountry/v2.7/index.html) shares nine pieces across sizes. Physical fit and fatigue tests remain open.

**Use these models only as tabletop toys. Never use them for climbing or load support.**

For the other cam family, see the [Toytem build and assembly guide](products/toytem/README.md).

## Interactive preview

Download the [offline family viewer](../releases/mildcountry/v2.7/family.html) and open it in a browser. All three cams use the same scale. Compare [head travel](../releases/mildcountry/v2.7/family.html#compare/head) or [finger clearance](../releases/mildcountry/v2.7/family.html#compare/fingers) at the same percentage of trigger travel. Switch sizes to keep the camera angle, selected part and trigger position.

The viewer contains the models and code. Keep the release folder together to use its print links. A single-size build shows only the selected cam.

## Build and test

Use Python 3.12 in a virtual environment. Run these commands from the repository root.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design build mildcountry --all
python -m design test mildcountry --all
```

Open `build/mildcountry/v2.7/index.html` for the bench guide. The same folder contains `family.html` and the shared print projects. Each size folder contains A1 projects, a ZIP with 14 STLs, an assembly guide and `kit.json`. The JSON lists the printed pieces, hardware, wire marks and trigger travel.

| Task | Command |
| --- | --- |
| Build only Red | `python -m design build mildcountry --size 1` |
| Run a short motion check for Blue | `python -m design test mildcountry --size 3 --quick` |
| Retest after a change | `python -m design test mildcountry --affected` |
| Check a Bambu Studio slice of Red | `python -m design check-plate mildcountry --size 1 SLICER_OUTPUT_DIR` |

The full test checks the joints, markings, snap tips, 225 lobe positions and 1,125 assembly positions per size. The full test includes four cases with each end plate at the limit of its travel. The fast test samples three positions for each distribution of lateral play. Only a full pass updates the test cache. The affected check includes the whole family for changes to shared code. It also checks that shared meshes match and that a radius edit changes only the four lobes.

For slicing, use Bambu Studio on each 3MF separately. Keep the saved layout. The CLI options are `--orient 0 --arrange 0 --slice 0`. Each output directory must contain `result.json` and the plate G-code. For a custom build path, pass `--project PATH_TO_3MF` to `check-plate`.

## Check the viewer and render the guide

After a full build, use Playwright and Chromium to test the controls and download links. The renderer writes `bench.pdf`, `lineup.png` and `head-travel.png` beside `family.html`. If you have Chromium, set `CHROMIUM_BIN` to its executable path and skip the browser installation.

```sh
python -m pip install playwright
python -m playwright install chromium
python design/products/mildcountry/tests/viewer.py build/mildcountry/v2.7
python design/products/mildcountry/bench/render.py build/mildcountry/v2.7/family.html
```

## Where to make a change

| Change | Source | What consumes it |
| --- | --- | --- |
| Size, lobe radius, grooves, wire eye and sweep | [Size specifications](products/mildcountry/specs.py) | Lobe shape, stops, motion, markings and wire paths |
| Trigger and rail fit | [RailFit](components/joints/rail.py) | Both the rail and the opening, including the guide rib |
| Screw seat and keyed pilot | [StemJoint](components/joints/keyed.py) | Stem, bridge, fastener placement and assembly checks |
| Removable bridge cover | [Cover](products/mildcountry/parts/cover.py) | Black part 14, shared by all sizes |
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

## Choose a print project

Use the [illustrated guide](../releases/mildcountry/v2.7/bench.pdf) for the axle orientation and wire marks. Use the saved A1 projects with PETG, a 0.4 mm nozzle and textured PEI.

| Starting point | What to print | Pieces |
| --- | --- | ---: |
| Cover an existing V2.5 or V2.6 bridge | [Bridge cover only](../releases/mildcountry/v2.7/MildCountry%20V2.7%20Bridge%20cover%20A1.3mf) | 1 |
| Check the new curves and support finish | [Trigger only](../releases/mildcountry/v2.7/MildCountry%20V2.7%20Trigger%20A1.3mf) | 1 |
| Check the fit first | [Axle fit](../releases/mildcountry/v2.7/MildCountry%20V2.7%20Axle%20fit%20A1.3mf), then [Complete fit set](../releases/mildcountry/v2.7/MildCountry%20V2.7%20Complete%20fit%20set%20A1.3mf), then a size kit | 4 + 5 + 5 |
| Batch common hardware | Shared, then a size kit | 9 + 5 |
| Build one entire cam | A complete one-plate or by-color project | 14 |

Axle fit includes both shafts, the bridge and cover 14. Complete fit set adds the trigger, end plates and spacers. A size kit contains one marked stem and four matching lobes. The 3MF includes the axle settings and two-color trigger lettering. A single-body STL omits both.

**Split print route.** Bambu Studio applies the lower acceleration limits to every plate in a project that contains axles. Use Axle fit, Complete fit set and Sized parts to confine those limits to the four fit pieces. Use all four in the final cam. For one Red, one Gold and one Blue, prepare three shared sets and one kit per size, 42 pieces total.

| A1 estimate | One plate | Split route, six plates |
| --- | ---: | ---: |
| Red #1 | 6 h 13 min | 5 h 17 min |
| Gold #2 | 6 h 34 min | 5 h 29 min |
| Blue #3 | 6 h 59 min | 5 h 43 min |

The split estimates add the six plate times. Allow extra time between plates for removal and setup.

Use four 180 mm lengths of 0.61 mm wire and eight new #2 crimp tubes. Use the wire marks for your size on page 4 of the guide. Center each upper tube between the lobe faces. Each cam also needs one #6-32 × 2 in round-head screw, a matching nut and four rings. Each ring has an 11 mm inside diameter and a 1 mm cross section.

## Trigger and end plates

The [trigger](products/mildcountry/bench/trigger.svg) spans 68.4 mm. Each wing measures 15.97 mm from the outer wire flare to the tip.

Both trigger faces turn inward by 4.8 mm over the outer 11.6 mm of each wing. The tip is 7.6 mm thick. The windows sit halfway between the two faces, 25.4 mm from the stem axis.

Print the lettering face up. The trigger uses a 25° support threshold and a 6 mm brim. Let the part cool. Remove the brim and both wing supports. Check the curves for sharp ridges. If you keep this trigger for a kit, skip the separate trigger plate in the Shared or Complete fit set project.

The [finger gauges](products/mildcountry/finger_fit.py) rest on the trigger mesh at a fixed distance of 28.5 mm from the stem axis. The [3D viewer](../releases/mildcountry/v2.7/family.html#compare/fingers) shows the projected gap to the nearest wire or crimp. The 20 mm gauge clears by at least 1.82 mm across all three sizes at nominal spacing. The 22 mm gauge clears by 0.87 mm.

Finger position matters, especially for the wider gauge. With its center 1 mm closer to the stem, the 22 mm gauge overlaps the projected wire or crimp by 0.14 mm. With its center 1 mm farther out, the gap increases to 1.88 mm. The gauge still rests on the rounded wing in both positions. Gloves and crimp shape can also change the result.

Each [end plate](products/mildcountry/bench/end-plate.svg) has two 8 mm seats. A curved link joins them. Its narrowest section measures 5.8 mm wide and 3.2 mm thick. Remove the supports under the link and inside both seats. Press on both round ends together.

Both [snap axles](products/mildcountry/bench/snap-fit.svg) measure 74.90 mm. Each hook overlaps its seat by 0.33 mm and sits 0.15 mm inside the rim. Axial clearance is 0.25 mm per end. The outer grooves on axle B keep the rings on the straight sections of the studs. The smallest modeled gap to the stud bevel is 0.21 mm. The [checklist](products/mildcountry/TODO.md) covers ring contact, snap engagement and finger comfort.

## Axle print and fit

Both [shafts](products/mildcountry/bench/axle-fit.svg) print lengthwise. A 0.40 mm flat gives each shaft a continuous bed contact surface. The shaft diameter is 5.80 mm. The matching bridge has a 6.20 mm bore and a 0.25 mm entry chamfer. Nominal clearance is 0.20 mm per side. Point both flats toward the loop.

Before you add the lobes, seat both collars by hand. Compare the four projections from each flat bridge face to each tip. The nominal projection is 32.25 mm. If one end is short and the other long, check the collar seat. If both ends are short, measure the loose axle. See the [Red bench sheet](../print-log/2026-12-26-mildcountry-v2.5-red-1/bench-review.pdf#page=2).

The [axle B recovery print](../print-log/2026-12-27-toytem-v5.3-orange/README.md#print-history) supplied the settings for both V2.7 axles. The shaft geometry and wire marks remain unchanged.

| A1 setting | V2.7 axle projects |
| --- | --- |
| First layer | 0.20 mm, walls 15 mm/s, infill 20 mm/s, acceleration 350 mm/s² |
| White hardware | 0.12 mm layers, 3 mm outer brim with zero gap, 0.01 mm elephant foot compensation |
| Axles | Eight walls, solid fill, 28 mm/s outer walls and 42 mm/s inner walls |
| Tip supports | 3 mm base expansion, 0.10 mm interface spacing and 0.20 mm release gap |

Check that both shafts and the four tip supports touch the brim. On a combined white plate, the end plates and spacers also have an outer brim. Allow the plate to cool. Remove the brim and tip supports without cutting the hooks. The separate Complete fit set leaves the end plates and spacers free of brim.

The trigger uses six walls and 40% gyroid infill. Its two wire sections measure 110.21 and 85.98 mm².

The flat retains 97.0% of the original shaft area and 98.8% at the grooves. It reduces the solid section’s minimum second moment of area by approximately 10% along the barrel. Extrusion and geometry checks cannot establish printed strength or fatigue life. See [Prusa’s perimeter guidance](https://help.prusa3d.com/article/layers-and-perimeters_1748) for the effect of shell walls.

## Removable bridge cover

[Compare the open and covered bridge](../releases/mildcountry/v2.7/family.html#1/cover) or see the [section drawing](products/mildcountry/bench/bridge-cover.svg). The bridge keeps its original driver tunnel. The 9 mm black cover sits 1.2 mm above the bridge. Four split fingers enter the tunnel by 4.8 mm. The CAD allows 0.08 mm of radial compression at the contact bands. Check the printed fit before the batch.

1. Print part 14 with its face down and fingers up. Remove the brim after the plate cools.
2. Tighten the stem screw. Withdraw the driver.
3. Press the cover in by hand until the rim touches the bridge. If it binds or sits loose, leave it off.
4. Invert the cam over a tray. Check retention after partial and full pulls and again after 100 unloaded cycles.
5. For screw access, lift the beveled rim with a fingernail. Pull the cover straight out.

Keep the small cover away from children. Do not hammer or glue it in place.

## Publish a local release

Set `VERSION` in [specs.py](products/mildcountry/specs.py) to a newer number. Run `python -m design release mildcountry --version VERSION` with that number. The command runs full CAD checks and can reuse matching full-test results. It writes the projects, viewer, HTML guides, input hashes and checksums under `releases/mildcountry/`. Check the slices and physical fit separately.

After successful validation, the command installs the new release and removes earlier releases from the checkout. It only removes clean releases tracked in Git. It refuses to overwrite an existing version or discard local changes. Use `git log --all -- releases/mildcountry` to find an earlier release.

To include the PDF and README images, run these commands on the new release before committing it. Replace `VERSION` with the same number, without a leading `v`. Update the README links to the new release.

```sh
release=releases/mildcountry/vVERSION
python design/products/mildcountry/tests/viewer.py "$release"
python design/products/mildcountry/bench/render.py "$release/family.html"
(
  cd "$release" || exit 1
  sha256sum -c SHA256SUMS &&
  sha256sum bench.pdf head-travel.png lineup.png >> SHA256SUMS &&
  sha256sum -c SHA256SUMS
)
```
