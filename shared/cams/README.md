# Toytem and Needle workshop

**Tabletop souvenirs only. Never climb on them, load them, clip them to a climbing rack or judge a placement with them.** Store them separately from climbing gear. Keep Needle's DEMO mark visible. Keep small parts away from children. Wear eye protection during the first return tests.

[Build Toytem](../../cams/Toytem/README.md) · [Build Needle](../../cams/Needle/README.md) · [Offline assembly viewer](docs/assembly.html)

The two kits share the fit gauge, pivot joints, grip template and viewer. Each kit has its own parts and assembly sequence.

## Fit gauge and print settings

Print the six-piece gauge first. Open the [P1S project with PETG settings](../../cams/Toytem/prints/Fit%20check%20P1S.3mf) or import the geometry as [3MF](prints/Fit%20check.3mf) or [STL](prints/Fit%20check.stl). The estimated print uses 5.4 g of PETG and takes about 26 minutes.

![Toytem with the decorative ribbon and Needle with the oval grip](renders/lineup.png)

All times are slicer estimates with preparation. The [original maps](docs/parts.pdf) cover the two 21 mm kits. Page 1 shows the three Toytem plates. Page 2 shows all 43 Toytem parts. Page 3 shows Needle. Page 4 shows the pin sections.

- Use millimeters at 100% scale. Keep the supplied orientations.
- The Bambu project uses a P1S, a 0.4 mm nozzle and Generic PETG. Check the bed and nozzle temperatures for your spool.
- The test used 0.20 mm layers, three walls, Arachne, 15% infill and 0.15 mm elephant-foot compensation. No supports or brim were necessary in the slice.
- If the tall axle lifts, add a small exterior brim to that part only.

## Before you glue anything

1. Print [the hand check](docs/grip-check.pdf) on A4 paper at actual size. Measure the 50 mm reference.
2. For Toytem, rest your thumb under the bridge. For Needle, use the oval. The hand check shows the original 21 mm stroke. All three numbered kits start at the same position and stop sooner.
3. Print the fit check. Remove any first-layer rim and loose strands.
4. Try the axle sample in the largest hole of the long strip. Try the long pivot in the next hole.
5. Slide the guide pin along the slot. Try its 6 mm shaft in the next round hole.
6. Try a 3 mm peg in the final hole. The short strip compares 3.2, 3.3 and 3.4 mm holes from left to right on the plate.
7. Check that the 3.3 mm socket accepts the peg without force. The final joint uses adhesive.
8. If a shaft binds, correct the print fit before you print the full plate. Do not force a pin through a link.

### Bands

Use two matched loops per toy. Lay each loop flat without tension. Measure the end-to-end length and the width of one strand. The size numbers follow the [Alliance chart](https://www.rubberband.com/rubber-band-size-calculator/). If the labels differ, use the dimensions.

| Cam | Relaxed flat length | Strand width | Post spacing, open → pulled | Groove width | Approximate stretch, open → pulled |
|---|---:|---:|---:|---:|---:|
| Toytem #1 | 25.4 mm (#9) | 1.6 mm | 20 → 32 mm | 2.8 mm | 1.22 → 1.69 times |
| Toytem #2 | 25.4 mm (#9) | 1.6 mm | 20 → 38 mm | 2.8 mm | 1.22 → 1.93 times |
| Toytem #3 | 25.4 mm (#9) | 1.6 mm | 20 → 36.2 mm | 2.8 mm | 1.22 → 1.86 times |
| Original Toytem | 25.4 mm (#9) | 1.6 mm | 20 → 41 mm | 2.8 mm | 1.22 → 2.05 times |
| Needle | 63.5 mm (#16) | 1.6 mm | 64 → 85 mm | 4.8 mm | 1.18 → 1.51 times |

![Short band in white for visibility on Toytem and the long band on Needle](renders/bands.png)

The diagram shows a light band for visibility. Black bands blend into the frame. The bands are rubber loops, independent of the filament color.

The model uses 6 mm posts, 11.6 mm lips and a 1 mm rubber wall. The bands are separate supplies. The equivalent flat length is the center spacing plus about 11 mm. Both grooves sit outside the moving parts. A loop can pass over both lips with the trigger open. The estimated ratios during installation are 1.62 for Toytem and 1.34 for Needle. These are geometric estimates. Actual band tension depends on the rubber.

**With the trigger open**, put one loop over the two buttons on each face. Seat each strand behind both lips. Keep each loop untwisted. On Toytem, use the fixed button below the head and the button on the same bar. On Needle, use the axle button and the upper runner button. Do not connect the front and rear loops.

## Shared pivot joints

Open [the viewer](docs/assembly.html) locally in a browser with WebGL. Choose the cam, select **Explode**, then select a part. Use **Front** to identify left and right. Use the same directions for both faces. Use the [numbered maps](../../cams/Toytem/docs/numbered.pdf) or [original maps](docs/parts.pdf) for your kit. The Bambu project groups objects by filament.

1. Set out the parts by number. Keep each group of lobes and links together. The two numbers in a pair identify the front and rear parts.
2. Dry-fit each joint before you bond it. The short pivot is 9.2 mm tall. The long pivot is 11.2 mm tall.
3. Put the recessed link eye against its lobe with the recess facing away from that lobe.
4. Insert the short pivot through the recess. Its 3 mm peg enters the small lobe hole. Its head sits inside the recess.
5. At the trigger, insert the long pivot through the plain link eye into the bar. See [the joint sections on page 4](docs/parts.pdf#page=4).
6. Check that each shoulder rests on its mating part and the link swings freely.
7. To retain a pivot, put a tiny dab of adhesive inside the receiving hole. Keep the 5 mm journal and link faces dry.

The two pin types give 0.6 mm total nominal axial play at each link eye. The axle is 8 mm across. Its holes are 8.6 mm. The 6 mm guide shafts move in 6.6 mm slots.

Continue with [Toytem assembly](../../cams/Toytem/README.md#toytem-assembly) or [Needle assembly](../../cams/Needle/README.md#needle-assembly).

## First physical checks

1. Inspect each moving joint for adhesive, burrs, cracks and trapped strands. Keep fingertips outside the links.
2. Place your thumb under the Toytem bridge or through the Needle loop. Put two fingers on the trigger ledges.
3. Try a quarter pull, a half pull and a full pull. After each pull, let go without assistance.
4. Repeat with the head up, down and sideways. Check that every lobe returns to its stop.
5. On Toytem, restrain one bar briefly. Check that the other bar still returns.
6. Try a smooth tabletop slot. For numbered Toytems, use the [test sheet](../../cams/Toytem/docs/bench-check.pdf). For the original Toytem, try a 60 mm front gap and a 50 mm rear gap. For Needle, try 52 mm.
7. Release inside the slot. Check contact on both walls. Squeeze again to remove the toy. Apply no load.
8. Try 100 cycles. Recheck the return after a rest. Stop at cracks, white stress marks, loose pins or permanent distortion.
9. If a return stalls, remove the bands. Check for friction at the guides and pivots. Replace loose or damaged bands.

## Original Toytem and Needle checks

| Section | Fully open | Fully pulled |
|---|---:|---:|
| Toytem front | 70.4 mm | 48.6 mm |
| Toytem rear | 59.1 mm | 40.8 mm |
| Needle | 62.0 mm | 42.8 mm |

Toytem has a 78.3 mm trigger and 58 mm between fingertip centers. Needle has a 91.3 mm trigger and 61.4 mm between fingertip centers. Toytem has two 11.2 mm deep contact surfaces per finger with a 1.6 mm gap. Needle has 10.8 mm of pad depth. Check the physical fit with your own hand.

The [geometry checks](verify.py) sample 43 trigger positions per motion case. This includes unequal strokes on the original Toytem and full-depth thumb and fingertip gauges for both 21 mm kits. The head-width check samples 211 positions. The smallest clearance from a link head to the outer contact edge is 0.35 mm on the rear pair. Inspect that area for burrs.

Bambu Studio 2.7.1.62 sliced all three Toytem color plates without warnings or mid-print color changes. All 43 named objects survived re-import without mesh repairs. The single-color plates used the same nominal process settings. Physical fit, comfort and cycle life remain untested.

The [Toytem profiles](../../cams/Toytem/src/toytem.py) define the shorter trigger, split rails, curved bridge and transverse eyes. The [grip profiles and edge radii](contours.py) control the outlines, raised ends and engraving. The [editable source](model.py) uses the [Friend lobe profile](lobe-profile.scad) from RoLeJo’s project. The new kits use different followers, pins, frames and triggers. Keep these parts separate from the [MildCountry V2](../../cams/MildcountryV2/README.md) and [MildCountry Legacy](../../cams/MildcountryLegacy/README.md) kits.

## Rebuild both kits

From the repository root, use Python 3.12 in a virtual environment. The first two modules rebuild and check the print files. The other modules update the PDFs and viewer.

```sh
python3 -m pip install -r shared/cams/requirements.txt
python3 -m shared.cams.export_kits
python3 -m shared.cams.verify
python3 -m shared.cams.plates
python3 -m shared.cams.grip_sheet
python3 -m cams.Toytem.src.numbered_sheet
python3 -m cams.Toytem.src.bench_sheet
python3 -m shared.cams.update_viewer
```

The exporter reads the three-filament profile from [Cam D](../../carabiners/CamD/prints/Cam%20D%20with%20Gate.3mf) or the [original Toytem project](../../cams/Toytem/prints/original/Toytem%20colors.3mf). Keep one of these files when you rebuild.

The viewer updater replaces the meshes and poses in the existing HTML file. Review the static renders after geometry changes.
