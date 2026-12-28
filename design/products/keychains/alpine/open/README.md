# Alpine Open

**Keychain prototype only. Never use it for climbing or load support.**

[Interactive comparison](Alpine-open.html) · [Assembly guide](Alpine-open-assembly.pdf) · [A1 print project](Alpine-open-A1.3mf) · [10 individual STLs](Alpine-open-A1.zip) · [3D model](Alpine-open.glb)

Each lobe pair has an exposed PETG spiral spring around the axle.
A short fork on the inner lobe holds the spring tab and leaves 320° of the rim open.
One flat frame carries the grip stops and the keyring eye. All four lobes have open windows.

**Loose threads can catch on the coils.** The [enclosed version](../enclosed/README.md) covers the coils for pocket carry.
Both versions use two #6-32 × 3/8 in round-head screws and two matching plain nuts.
The Open version has thinner lobes and shorter printed sleeves. Keep the two sets of printed parts separate.

| With the grips released | Enclosed | Open |
| --- | ---: | ---: |
| Width across grips | 38.2 mm | 38.2 mm |
| Height without ring | 43.5 mm | 41.8 mm |
| Thickness across screw heads | 26.5 mm | 25.3 mm |
| Printed parts | 11 | 10 |
| PETG estimate for one A1 plate | 10.58 g | 6.18 g |
| Estimated print time | 75 min | 57 min |

## Inspect the mechanism

Select **Compare** to see both versions at the same scale.
Select **Edge** to see the gap between the lobes. Hold **Left** or **Right** to move one pair.
Select **Inside** or **Rear spring** to see each spiral with the near lobes removed.

## First print

1. Keep the saved orientations, 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. After the plate cools, remove the brims. Both springs print without brims. Check that the turns are separate.
3. Check the two nuts. The model assumes 7.94 mm across the flats and 2.90 mm thickness.
4. Follow the [assembly guide](Alpine-open-assembly.pdf). Install the nuts before the frame.
5. Fit each spring tab between the two prongs of its fork. Hold the lobes slightly closed during post insertion.
6. Press the ribbed grips separately and together. Keep fingers clear of the coils.
7. If a spring slips, a grip sticks or a screw loosens, stop. Check the fit before you add a ring.

## What the checks cover

The CAD checks cover 841 grip combinations, assembly, axial play and one centered 20 mm ring with 1.1 mm wire.
The centered ring clears the nearest moving part by 0.80 mm. A tilted ring can obstruct a grip.
The model assumes flat springs and parallel lobes. It excludes friction, print variation, creep and fatigue.
Physical fit, spring return and fabric snagging still need a test.

## Rebuild

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt).
The comparison uses the [Enclosed model](../enclosed/Alpine-enclosed.glb).
Run these commands from the repository root.

```sh
python -m design.products.keychains.alpine.enclosed.spiral
python -m design.products.keychains.alpine.open.check
python -m design.products.keychains.alpine.open.insertion
python -m design.products.keychains.alpine.open.make
python -m design.products.keychains.alpine.open.viewer
python -m design.products.keychains.alpine.open.guide
```
