# Alpine Single

**Experimental keychain only. Never use it for climbing or load support.**

[Interactive comparison](Alpine-single.html) · [Assembly guide](Alpine-single-assembly.pdf) · [A1 print project](Alpine-single-A1.3mf) · [Eight STLs](Alpine-single-A1.zip) · [3D model](Alpine-single.glb)

A single PETG spiral connects the two inner lobes.
Two keys on the rear inner lobe turn the spring hub. A fork on the front inner lobe turns the outer tab.
Each outer lobe has a post that connects it to the opposite inner lobe.

Either grip adds up to 28° of twist. A full squeeze on both grips adds 56° to the initial 12° of preload.
The spring pushes both pairs toward their open stops. When you press one grip, the frame holds the other pair at its stop.
Both grips share the same return torque. Pressing the second grip increases the force on the first.

The frame sits between the two rear lobes. One short screw clamps the two axle halves together.
The screw head and nut sit inside the axle, below the flanges. The lobes turn on the outside of the axle.

| With the grips released | [Alpine Open](../open/README.md) | Alpine Single |
| --- | ---: | ---: |
| Width across grips | 38.2 mm | 38.2 mm |
| Height without ring | 41.8 mm | 41.8 mm |
| Overall thickness | 25.3 mm | 13.6 mm |
| Screws and matching nuts | 2 pairs | 1 pair |
| Printed parts | 10 | 8 |
| PETG estimate for one A1 plate | 6.18 g | 4.82 g |
| Estimated print time | 57 min | 45 min |

## Inspect the design

Select **Compare** to see both versions edge-on at the same scale.
Select **Inside** to see the spring. Hold **Left** or **Right** separately, then hold **Squeeze both**.
Select **Axle cut** to see the nut, screw and two axle halves.
The comparison requires a browser with built-in stream decompression.

## First print

Use one #6-32 × 3/8 in round-head screw and one matching plain nut.
The model assumes a 7.00 mm head diameter and a 2.65 mm head height.
The nut measures 7.94 mm across the flats and 2.90 mm thick in the model.

1. Keep the saved orientation, 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. After the plate cools, remove the brims. The spring prints without a brim. Check the gaps between its turns.
3. Test the axle before assembly. Check that the halves meet and that the screw tip stays below the flange.
4. Follow the [assembly guide](Alpine-single-assembly.pdf). Keep both spring keys in their slots as you turn the rear inner lobe.
5. Press one grip at a time, then both. Keep fingers clear of the spring. Check that both pairs return freely.
6. If the spring slips, a post lifts out or the screw loosens, stop. Do not force the grips.

The exposed spring can catch loose fabric. A tilted ring can obstruct the grips.
Physical fit, return, wear and snag resistance remain untested.

## What the model checks

The motion check covers 841 independent grip combinations. The spring calculation covers 137 positions from the free shape to full squeeze.
The calculated peak bending strain is 0.93%. The calculation excludes friction, print variation, local stresses at the attachments, creep and fatigue.

The assembly check covers part insertion and spring preload. The retention check assumes parallel parts and seated flanges.
At maximum axial play, both keys and the fork retain at least 1.00 mm of engagement.
A centered 20 mm ring with 1.1 mm wire clears the grips by at least 0.77 mm in that model.

## Rebuild

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt).
The comparison uses the [Open model](../open/Alpine-open.glb). Run these commands from the repository root.

```sh
python -m design.products.keychains.alpine.single.spiral
python -m design.products.keychains.alpine.single.check
python -m design.products.keychains.alpine.single.insertion
python -m design.products.keychains.alpine.single.retention
python -m design.products.keychains.alpine.single.make
python -m design.products.keychains.alpine.single.viewer
python -m design.products.keychains.alpine.single.guide
```
