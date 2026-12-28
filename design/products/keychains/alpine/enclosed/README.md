# Alpine Enclosed

**Keychain prototype only. Never use it for climbing or load support.**

[Interactive model](Alpine-enclosed.html) · [Assembly guide](Alpine-enclosed-assembly.pdf) · [A1 print project](Alpine-enclosed-A1.3mf) · [11 individual STLs](Alpine-enclosed-A1.zip) · [3D model](Alpine-enclosed.glb)

Each inner lobe contains a flat PETG spiral. A solid face covers the spring beneath the outer lobe windows.
A continuous rim overlaps the center plate by 0.87 mm at the nominal position. The spring tabs sit in recesses inside the rim.
The moving seam can still admit lint.

The released body measures **38.2 × 43.5 × 26.5 mm** without the keyring.
The head adds 4.1 mm to the height of [Alpine Compact](../compact/README.md).
The ring eye stays 4.9 mm below the released grips.

## Inspect the springs

Select **Inside** for the right grip or **Rear spring** for the left grip.
Move the slider to see the spring flex. Select **Axle cut** to see both rims and the center plates.
Select **3D view** to restore the complete assembly.

## First print

Use two #6-32 × 3/8 in round-head screws and two matching plain nuts.
The model assumes nuts 7.94 mm across the flats and 2.90 mm thick.
The single-color A1 trial slice estimated 1 hour 15 minutes and 10.58 g of PETG.

1. Keep the saved orientations, 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. After the plate cools, remove the brims. The two springs print without brims. Check the gaps between the turns.
3. Follow the [assembly guide](Alpine-enclosed-assembly.pdf). Install both nuts before the center plates.
4. Seat both spring tabs in the cups. Hold the cups slightly closed while you insert the outer posts.
5. Press each grip separately. Check that each pair of lobes returns freely.
6. Before pocket use, brush a scrap of loose fabric over the seams with the grips released and pressed.
7. If the fabric catches or a spring becomes visible, stop. Inspect the rims for rough edges, cracks and gaps.

## What the checks cover

The model checks 841 grip combinations, the assembly sequence and a centered 20 mm ring with 1.1 mm wire.
The ring clears the closest grip by 0.78 mm in that position. A tilted ring can obstruct a grip.
The model predicts 0.63% peak bending strain in the spring strip. It excludes friction, fatigue, creep and print variation.
Physical fit, spring return and snag resistance remain untested.

## Rebuild

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt). Run these commands from the repository root.

```sh
python -m design.products.keychains.alpine.enclosed.spiral
python -m design.products.keychains.alpine.enclosed.check
python -m design.products.keychains.alpine.enclosed.insertion
python -m design.products.keychains.alpine.enclosed.make
python -m design.products.keychains.alpine.enclosed.viewer
python -m design.products.keychains.alpine.enclosed.guide
```
