# Toytem and Needle

**Tabletop souvenirs only. Never climb on them, load them, clip them to a climbing rack or judge a placement with them.** Keep the TOY and DEMO marks visible. Keep small parts away from children. Wear eye protection during the first return tests.

![Toytem sizes 1, 2 and 3 at the same scale](numbered/lineup.png)

## Numbered Toytem kits

Start with the [fit check](../../../prints/cams/pocket/Fit%20check.3mf). Then try **#2 Red**. Its 18 mm stroke gives the most trigger motion. Each size keeps the same thumb press, two separate returns and 78.3 mm trigger. The head, links and travel stops change together.

| Bambu project | Front span, pulled → open | Rear span, pulled → open | Travel | PETG | Estimated time |
|---|---:|---:|---:|---:|---:|
| [#1 Blue](../../../prints/cams/pocket/numbered/1/Toytem%201.3mf) | 40.1 → 52.1 mm | 37.7 → 49.0 mm | 12 mm | 62.1 g | 3 h 12 min |
| [#2 Red](../../../prints/cams/pocket/numbered/2/Toytem%202.3mf) | 45.2 → 64.9 mm | 37.9 → 54.5 mm | 18 mm | 63.7 g | 3 h 15 min |
| [#3 Orange](../../../prints/cams/pocket/numbered/3/Toytem%203.3mf) | 64.1 → 84.5 mm | 53.8 → 70.9 mm | 16.2 mm | 68.4 g | 3 h 23 min |

[Compare the three sizes in 3D](assembly.html#toytem-2) · [Plate maps and actual-size sorting guide](numbered.pdf) · [Tabletop test sheet](bench-check.pdf)

The link and ribbon colors follow [Totem’s size order](https://www.totemmt.com/product/totem-cam/) for blue (0.65), red (1.50) and orange (1.80). Toytem uses its own dimensions and kit numbers. The toys have no strength rating. The spans measure the two pairs separately. Both pairs must reach the walls in the tabletop test. The render shows optional paint and ribbon.

### Print one size

Open **one** project in Bambu Studio. Keep the scale at 100%. Print each of its three plates once. Change the spool between plates if needed. No AMS is necessary. Use the STLs below if you prefer another slicer.

| Kit | 33 black parts | 4 lobes and 2 caps | 4 links |
|---|---|---|---|
| #1 | [Black](../../../prints/cams/pocket/numbered/1/01%20Black.stl) | [White](../../../prints/cams/pocket/numbered/1/02%20White.stl) | [Blue](../../../prints/cams/pocket/numbered/1/03%20Blue.stl) |
| #2 | [Black](../../../prints/cams/pocket/numbered/2/01%20Black.stl) | [White](../../../prints/cams/pocket/numbered/2/02%20White.stl) | [Red](../../../prints/cams/pocket/numbered/2/03%20Red.stl) |
| #3 | [Black](../../../prints/cams/pocket/numbered/3/01%20Black.stl) | [White](../../../prints/cams/pocket/numbered/3/02%20White.stl) | [Orange](../../../prints/cams/pocket/numbered/3/03%20Orange.stl) |

Keep the three plates for each size together. **Even the black plates differ.** Match the four lobes, four links and two slotted cheeks. All three sizes share 33 parts, including the two plain white axle caps. Use the link color to identify the assembled toy.

If you already printed the earlier kit, use [this pair of plain caps](../../../prints/cams/pocket/numbered/Plain%20caps.stl) for parts **4/23**. Each white plate already includes both caps.

- On [page 4 of the sorting guide](numbered.pdf#page=4), compare the parts at actual size. Check the 50 mm ruler first.
- Measure each cheek slot from end to end. Use 34 mm for #1, 40 mm for #2 and 38.2 mm for #3.
- Check the link holes from center to center. Use 73.41 mm for #1, 74.58 mm for #2 and 76.03 mm for #3.
- Use two [short rubber bands](#bands). Each bar has its own band. No printed spring or metal spring is necessary.
- Follow the [shared pivot steps](#shared-pivot-joints) and [Toytem assembly](#toytem-assembly). Match the part numbers in the viewer and the maps. Ignore the slicer's internal object numbers.

![Three sizes with both trigger halves open and squeezed](numbered/heads.png)

### Check the split trigger

Print [the tabletop test](bench-check.pdf) on A4 at 100%. Check the 50 mm line. Align two smooth blocks with the green edges for your size. Squeeze both bars, align the axle with the cross and release. Keep the toy unloaded. The four lobes should touch the walls. The two bars should stop at different heights.

| Kit | Straight gap | Front bar travel at contact | Rear bar travel at contact | Optional stepped gap, front / rear |
|---|---:|---:|---:|---:|
| #1 | 44 mm | 8.1 mm | 5.3 mm | 46 / 43 mm |
| #2 | 50 mm | 13.5 mm | 4.8 mm | 55 / 46 mm |
| #3 | 67 mm | 13.8 mm | 3.6 mm | 74 / 62 mm |

These are nominal CAD positions. Squeeze again to remove the toy. Release it away from the blocks. Both bars should return to the open stops. Use the [physical checks](#first-physical-checks) before you add ribbon.

### What the checks cover

- Each size passed 65 equal and 65 opposing trigger positions in CAD. The model includes both bands, two 20 mm finger gauges and a 30 mm thumb gauge.
- Each span decreased at 211 sampled positions. The return bands stay stretched and pull in the opening direction throughout the stroke. Actual rubber force, friction, comfort and fatigue need a physical test.
- Both lobe pairs reached both walls in the straight and stepped tests. Inspect the rear links on #1 and #2. Their smallest clearances to the contact edge are 0.62 and 0.64 mm.
- The #3 stop preserves 2.41 mm between the front lobe and the fixed band seat at full pull. A separate sensitivity check allowed 0.6 mm more effective motion. That left 0.98 mm. Keep the supplied slot length.
- Bambu Studio 2.9.2.65 sliced all nine plates with no warnings, repairs or mid-plate filament changes. Each of the 129 parts has toolpaths on the first two layers.
- Inspect the narrow rear window on #1. The thinnest #1 window web measures 2.15 mm at mid-height. Remove loose strands before assembly.


## Print plates

### Original Toytem and Needle

The original [Toytem](assembly.html#toytem) and [Needle](assembly.html#needle) each have 21 mm of travel. Toytem has a twin thumb press and two side eyes for ribbon. Needle has a closed thumb loop and a single trigger.

[Full-size hand check](grip-check.pdf) · [Original plate maps and all pin sections](parts.pdf)

![The original Toytem with three alternative trim colors](toytem-colors.png)

### Original Toytem in three colors

Open [Toytem colors.3mf](../../../prints/cams/pocket/Toytem%20colors.3mf) as a Bambu Studio project. Print each plate once. Each uses one filament, so a manual spool change between plates works. No AMS is necessary. The separate STL files below give the same layouts.

| Plate | Parts | Pieces | PETG | Time |
|---|---|---:|---:|---:|
| [01 Black](../../../prints/cams/pocket/Toytem%20colors/01%20Black.stl) | Frame, bars, pads, thumb press, eyes, pins and spacers | 33 | 44.3 g | 2 h 11 min |
| [02 White](../../../prints/cams/pocket/Toytem%20colors/02%20White.stl) | All four lobes and both axle caps | 6 | 11.5 g | 41 min |
| [03 Orange](../../../prints/cams/pocket/Toytem%20colors/03%20Orange.stl) | Four rigid links | 4 | 8.9 g | 25 min |
| **One complete Toytem** | **Three plates** | **43** | **64.8 g** | **3 h 17 min** |

White represents the metal head of the [orange Totem Cam 1.80](https://www.totemmt.com/product/totem-cam/). The black body and orange links echo its grip and cables. These colors identify the trim on this unofficial souvenir. They do not indicate a size or rating.

For the original Toytem, you can change the trim color on **03** without changing the size. Keep the black and white parts. The sling, two bands and adhesive are separate supplies. The lettering and emblem are recessed. The renders show optional white paint with a matching center dot. Turn off **Paint** and **Sling** in the viewer to see the plain parts.

### Fit check and single-color options

Print the fit check first. For a single-color kit, choose one file per row. Skip the single-color Toytem kit if you use the three color plates. These plain 3MFs contain named objects without printer settings.

| Plate | 3MF | STL | Pieces | PETG | Time |
|---|---|---|---:|---:|---:|
| Fit check | [3MF](../../../prints/cams/pocket/Fit%20check.3mf) | [STL](../../../prints/cams/pocket/Fit%20check.stl) | 6 | 5.4 g | 25 min |
| Toytem | [3MF](../../../prints/cams/pocket/Toytem.3mf) | [STL](../../../prints/cams/pocket/Toytem.stl) | 43 | 64.6 g | 3 h 03 min |
| Needle | [3MF](../../../prints/cams/pocket/Needle.3mf) | [STL](../../../prints/cams/pocket/Needle.stl) | 32 | 60.6 g | 2 h 42 min |

![Toytem with the decorative ribbon and Needle with the oval grip](lineup.png)

All times are slicer estimates with preparation. The [original maps](parts.pdf) cover the two 21 mm kits. Page 1 shows the three Toytem plates. Page 2 shows all 43 Toytem parts. Page 3 shows Needle. Page 4 shows the pin sections.

- Use millimeters at 100% scale. Keep the supplied orientations.
- The Bambu project uses a P1S, a 0.4 mm nozzle and Generic PETG. Check the bed and nozzle temperatures for your spool.
- The test used 0.20 mm layers, three walls, Arachne, 15% infill and 0.15 mm elephant-foot compensation. No supports or brim were necessary in the slice.
- If the tall axle lifts, add a small exterior brim to that part only.

## Before you glue anything

1. Print [the hand check](grip-check.pdf) on A4 paper at actual size. Measure the 50 mm reference.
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

![Short band in white for visibility on Toytem and the long band on Needle](bands.png)

The diagram shows a light band for visibility. Black bands blend into the frame. The bands are rubber loops, independent of the filament color.

The model uses 6 mm posts, 11.6 mm lips and a 1 mm rubber wall. The bands are separate supplies. The equivalent flat length is the center spacing plus about 11 mm. Both grooves sit outside the moving parts. A loop can pass over both lips with the trigger open. The estimated ratios during installation are 1.62 for Toytem and 1.34 for Needle. These are geometric estimates. Actual band tension depends on the rubber.

**With the trigger open**, put one loop over the two buttons on each face. Seat each strand behind both lips. Keep each loop untwisted. On Toytem, use the fixed button below the head and the button on the same bar. On Needle, use the axle button and the upper runner button. Do not connect the front and rear loops.

## Shared pivot joints

Open [the viewer](assembly.html) locally in a browser with WebGL. Choose the cam, select **Explode**, then select a part. Use **Front** to identify left and right. Use the same directions for both faces. Use the [numbered maps](numbered.pdf) or [original maps](parts.pdf) for your kit. The Bambu project groups objects by filament.

1. Set out the parts by number. Keep each group of lobes and links together. The two numbers in a pair identify the front and rear parts.
2. Dry-fit each joint before you bond it. The short pivot is 9.2 mm tall. The long pivot is 11.2 mm tall.
3. Put the recessed link eye against its lobe with the recess facing away from that lobe.
4. Insert the short pivot through the recess. Its 3 mm peg enters the small lobe hole. Its head sits inside the recess.
5. At the trigger, insert the long pivot through the plain link eye into the bar. See [the joint sections on page 4](parts.pdf#page=4).
6. Check that each shoulder rests on its mating part and the link swings freely.
7. To retain a pivot, put a tiny dab of adhesive inside the receiving hole. Keep the 5 mm journal and link faces dry.

The two pin types give 0.6 mm total nominal axial play at each link eye. The axle is 8 mm across. Its holes are 8.6 mm. The 6 mm guide shafts move in 6.6 mm slots.

## Toytem assembly

Keep the larger white pair **7/14** at the front and the smaller pair **26/33** at the rear. Each half has two links and a separate return. The slot ends limit travel. The bars can stop at different heights.

1. Match front pads **10/11** to bar **8** and rear pads **29/30** to bar **27**. Point the raised lips toward the head.
2. Bond the pad pegs to the inner faces of the bars. Keep the two bars separate.
3. **Before you close the frame**, insert both slider pins from the inside of each cheek. The heads face the center cavity.
4. Put the long slider **12/31** above the short slider **13/32**. Fit each bar on its two pegs.
5. Bond the pegs to the bar. Fit the hollow button **15/34** over the upper peg. The engraved button **15** faces front. Bond it to the peg only.
6. Check that each bar slides freely on its own cheek. Keep the slot and sliding surfaces dry.
7. Put core **1** between cheeks **3/22**. Face TOYTEM forward and TOY backward. Align the axle and fixed post holes.
8. Dry-fit the axle as a guide. Put the separate bridge **41** between the curved lower ends of the cheeks. Keep the high point of the arch in the middle. Bond the flat faces away from the slider cavity and axle.
9. Fit eyes **42/43** over the bridge tabs. Face the recessed pockets inward and the openings downward. Bond each tab and its flat mating face.
10. Put seat **5/24** under fixed button **6/25**. Pass the peg through the seat. Bond the peg inside the hole above the slot.
11. Attach the left links to the inner lobes **7/26**. Attach the right links to outer lobes **14/33**. Use the short pivots. In the front view, both inner lobes face left and both outer lobes face right.
12. On each side, slide the inner lobe, hub spacer **9/28** and outer lobe onto the axle. The links share the spacer layer.
13. Join the plain link ends to their own bar with long pivots. Check each half through its full travel.
14. Fit caps **4/23** to axle **2**. Bond only the pegs inside the hollow axle. Keep both lobe stacks free.
15. After the adhesive cures, fit both short bands. Pull both bar halves together with two fingers.

## Needle assembly

One broad lobe faces left. Two thin lobes face right. A single bar slides between two slotted cheeks.

1. Attach one left link to each face of broad lobe **3**. Use short pivots **18/31**. Point the recesses outward.
2. Attach a right link to each thin lobe **12/25**. Use short pivots **15/28**. Point the recesses inward.
3. Put the broad lobe between cheeks **7/20**. Put thumb spacer **1** between the lower ends. Face both DEMO marks outward.
4. Put trigger **4** between the slots with the finger lips toward the head. Insert runners **5/6** through both slots and the bar.
5. Slide axle **2** through the head. Keep the broad lobe and trigger free. Bond the cheeks only to the thumb spacer.
6. Slide the thin lobes onto the axle. Keep all links beside their respective cheek, between the thin and broad lobes.
7. Attach the four plain link eyes to the trigger with long pivots. Check the full stroke without a return.
8. Put thin seats **8/21** over the short pegs of axle buttons **9/22**. Bond the pegs inside the axle.
9. Put thick seats **10/23** over the long pegs of bar buttons **13/26**. Bond the pegs inside the upper runner.
10. Bond caps **11/24** inside the lower runner. Keep the runners, spacers and trigger free from the cheeks.
11. Let the adhesive cure. Fit one long band to each face.

## Thumb press and decorative sling

![Toytem grip and short trigger in two positions](loops.png)

Try the return with the ribbon off first. The bridge is the thumb contact. The two side eyes carry a decorative textile loop. Keep the center clear for your thumb.

1. Use a short strip of flexible decorative ribbon. The render shows an 8.8 mm wide strip.
2. Pass the ribbon through both eyes. Leave a slack curve below your thumb.
3. Fold the spare length along the side of the toy. Join the ends as a loose souvenir loop.
4. Check the ribbon with both bars open, uneven and fully pulled. If it catches a finger or a moving part, remove it.

The modeled ribbon passed within about 0.5 mm of the left fingertip gauge at full pull. Actual fabric can shift. Never use the ribbon as a load-bearing sling.

![TOY on the back of the thumb press](toytem-rear.png)

The lettering recesses are 0.60 mm deep. The emblem on the front button is 0.50 mm deep. The white details and accent dot are optional. Keep paint off all contact surfaces. Use **Inspect grip** and **Back** in the [viewer](assembly.html) to see the TOY mark.

## First physical checks

1. Inspect each moving joint for adhesive, burrs, cracks and trapped strands. Keep fingertips outside the links.
2. Place your thumb under the Toytem bridge or through the Needle loop. Put two fingers on the trigger ledges.
3. Try a quarter pull, a half pull and a full pull. After each pull, let go without assistance.
4. Repeat with the head up, down and sideways. Check that every lobe returns to its stop.
5. On Toytem, restrain one bar briefly. Check that the other bar still returns.
6. Try a smooth tabletop slot. For numbered Toytems, use the [test sheet](bench-check.pdf). For the original Toytem, try a 60 mm front gap and a 50 mm rear gap. For Needle, try 52 mm.
7. Release inside the slot. Check contact on both walls. Squeeze again to remove the toy. Apply no load.
8. Try 100 cycles. Recheck the return after a rest. Stop at cracks, white stress marks, loose pins or permanent distortion.
9. If a return stalls, remove the bands. Check for friction at the guides and pivots. Replace loose or damaged bands.

![Toytem open and fully pulled](pulled.png)

## Original Toytem and Needle checks

| Section | Fully open | Fully pulled |
|---|---:|---:|
| Toytem front | 70.4 mm | 48.6 mm |
| Toytem rear | 59.1 mm | 40.8 mm |
| Needle | 62.0 mm | 42.8 mm |

Toytem has a 78.3 mm trigger and 58 mm between fingertip centers. Needle has a 91.3 mm trigger and 61.4 mm between fingertip centers. Toytem has two 11.2 mm deep contact surfaces per finger with a 1.6 mm gap. Needle has 10.8 mm of pad depth. Check the physical fit with your own hand.

The [geometry checks](../../../designs/cams/pocket/verify.py) sample 43 trigger positions per motion case. This includes unequal strokes on the original Toytem and full-depth thumb and fingertip gauges for both 21 mm kits. The head-width check samples 211 positions. The smallest clearance from a link head to the outer contact edge is 0.35 mm on the rear pair. Inspect that area for burrs.

Bambu Studio 2.9.2.65 sliced all three color plates without warnings or mid-print color changes. All 43 named objects survived re-import without mesh repairs. The single-color plates used the same nominal process settings. Physical fit, comfort and cycle life remain untested.

The [Toytem profiles](../../../designs/cams/pocket/toytem.py) define the shorter trigger, split rails, curved bridge and transverse eyes. The [grip profiles and edge radii](../../../designs/cams/pocket/contours.py) control the outlines, raised ends and engraving. The [editable source](../../../designs/cams/pocket/model.py) uses the [Friend lobe profile](../../../designs/cams/pocket/lobe-profile.scad) from RoLeJo’s project. The new kits use different followers, pins, frames and triggers. Keep these parts separate from the basic Mildcountry cam kits.

### Regenerate

Run these commands from the repository root with Python 3.12 in a virtual environment.

```sh
python3 -m pip install -r designs/cams/pocket/requirements.txt
python3 designs/cams/pocket/export_kits.py
python3 designs/cams/pocket/verify.py
python3 designs/cams/pocket/plates.py
python3 designs/cams/pocket/numbered_sheet.py
python3 designs/cams/pocket/bench_sheet.py
python3 designs/cams/pocket/grip_sheet.py
python3 designs/cams/pocket/update_viewer.py
```

The exporter takes its three-slot profile from the Cam D project or the existing Toytem color project. Keep one of those files available. The viewer updater replaces the embedded meshes and poses. The annotated views and static renders need review after geometry changes.
