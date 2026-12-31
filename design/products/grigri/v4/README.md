# PRETZL GRIGRI V4.1 · Elastic stops

[Turn the model in 3D](../../../../releases/grigri/v4/Desk.html) · [Open the GLB](../../../../releases/grigri/v4/Desk.glb) · [Illustrated bench guide](../../../../releases/grigri/v4/Bench.pdf) · [Original print report](../../../../print-log/2026-12-31-grigri-pretzl/)

**Tabletop model only. Never use it for climbing, belaying, rappelling or load support.** The rope path stays blocked.

[![Closed and open views of the orange cover, grooved white PRETZL cam and black grip in V4.1 CAD](../../../../releases/grigri/v4/Desk.png)](../../../../releases/grigri/v4/Desk.html#open)

**Start with the 26-minute test.** It uses one of the existing #6-32 × ⅜ in screws. The test checks elastic fit and movement before a long print. V4.1 passed the CAD and slicing checks. Physical assembly, return force and wear remain untested.

## What changed after V4

[![Three open pivots and a side section through a post with the elastic under its rim](../../../../releases/grigri/v4/Stoppers.png)](../../../../releases/grigri/v4/Desk.html#test)

The first V4 posts had straight sides. Before the keeper went on, the loop could slide off. Each [new post](stopper.py) has a 5.6 mm head, a 4.4 mm stem and a 0.6 mm radial lip. A short ledge and a 45° slope form the underside. Each head prints in four 0.20 mm layers.

The 6.3 mm round opening admits the head. The rest of the curved slot stays 5.3 mm wide. At rest, the heads have 0.56 mm between them. The tip sits 0.4 mm below the keeper at nominal position. The extra clearance under the keeper accommodates the larger head.

**Check retention before fitting the lid.** Open the [elastic test](../../../../releases/grigri/v4/Desk.html#test). Turn on **Lid D and hardware** to see the closed stack. For the physical test, use these steps.

1. Hold the slotted paddle C at 12 o’clock. Point paddle B toward 5 o’clock.
2. Pass the moving head through the round opening. Rotate B back to 6 o’clock.
3. Slip the loop around the central hub and both short posts. Seat it under both lips.
4. Hold the stack together. Tilt it with the lid off. Check that the loop stays on the stems.
5. Fit the new lid D, hex pocket out. Check return from 40° and near 120° without forcing either stop.

If you printed V4, replace model parts **01–06 and 11** together. Parts 07, 08, 09 and 12 are unchanged from V4. Print the complete new test so the slotted plate and lid match the new posts.

## Choose the A1 project

[![Part numbers and materials on the three A1 plates](../../../../releases/grigri/v4/Plates.png)](../../../../releases/grigri/v4/Desk-A1.3mf)

Both desk projects use the [larger PRETZL inlay](../../../../print-log/2026-12-31-grigri-pretzl/Cam-logo.png). It measures 14.11 × 5.70 mm and clears the original window by 0.60 mm at rest in front view. The [artwork check](large_logo.py) tests four sight lines and the combined shape of the white and black volumes.

| Project | Contents | Slicer estimate |
|---|---|---:|
| [Elastic test](../../../../releases/grigri/v4/Elastic-test-A1.3mf) | Four small white PETG parts. Use page 1 of the guide. | 26 min · 3.24 g |
| [Reprint](../../../../releases/grigri/v4/Desk-Reprint-A1.3mf) | Nine pieces on two plates. Reuse the orange cover **08** and white upper saddle **12** from Contour Face-Up. | 5 h 18 min · 66.99 g |
| [Full kit](../../../../releases/grigri/v4/Desk-A1.3mf) | All 11 pieces on three plates. Use this project if the saddle is missing or damaged. | 6 h 54 min · 87.35 g |
| [Individual STLs](../../../../releases/grigri/v4/Desk-STL.zip) | One solid per part in print orientation. The cam has a recessed logo. The 3MF adds the black fill and support settings. | — |

If only the cover is usable, print plates 1 and 2 of the full kit. Only parts 08 and 12 match the earlier Contour files byte for byte. Replace the white cam and all black parts. Put the old spring, fitting pin, pivot insert and M3 hardware aside.

1. Use a 0.4 mm nozzle and textured PEI. Keep 0.20 mm layers and the saved orientations.
2. On plate 1, use white PETG and black PETG. Keep the two cam volumes together.
3. On plate 2, use black PETG. Keep all posts up and supports off.
4. For a new cover, use orange PLA on plate 3 of the full kit.
5. Keep the 1.25 mm support XY gap for cam 06. Cut the [supports](../../../../releases/grigri/v4/Cam.png) away in sections. Protect the long post and the round heel.
6. Check the nut pocket on housing 11 for sag across its 9.1 mm bridge. Remove loose strands before assembly.

## Hardware for one V4 model

| Quantity | Part | Canadian catalogue |
|---:|---|---|
| 3 | #6-32 × 1 in round head machine screws, square drive | [RONA Hillman 126367, 10 pack](https://www.rona.ca/en/product/hillman-6-32-zinc-plated-round-head-square-standard-sae-machine-screws-10-pack-126367-63876963) · [Home Depot Paulin 1000113633](https://www.homedepot.ca/product/paulin--6-32-x-1-inch-round-head-square-drive-machine-screws-zinc-plated-24pcs/1000113633) |
| 3 | Plain #6-32 machine screw nuts, 5/16 in across flats | [RONA Hillman 126480, 22 pack](https://www.rona.ca/en/product/hillman-6-32-zinc-plated-standard-sae-hex-nuts-22-pack-126480-63877070) · [Home Depot Paulin 1000128995](https://www.homedepot.ca/product/paulin-6-32-steel-hex-machine-screw-nut-zinc-plated/1000128995) |
| 2 | Soft elastic O-rings, 11 mm inside diameter, 1 mm round cord | One for each return. Try one on the test first. Reuse it if it stays intact. |

The [earlier Toytem notes](../../../../print-log/2026-12-23-toytem-red-imperial/README.md#what-i-said) record the M4 cutoff and the switch to imperial hardware. These listings identify the correct thread and length. Vancouver shelf stock is unconfirmed.

Measure screw length from under the head. Each joint spans 21.6 mm between the head and nut seats. The ⅜ in screw is too short for these joints. A 2 in screw extends 25.4 mm too far. Keep it for another build.

The CAD allows for a 7.0 × 2.65 mm head and a 7.94 × 2.90 mm nut. The bores measure 4.1 mm and the hex pockets measure 8.45 mm across flats. A nominal screw projects 0.90 mm past its nut. A taller head can rub the cover. Check the actual head and nut before the full print.

## Improvement plan and acceptance checks

| Original finding | Change in V4.1 | Check on the next print |
|---|---|---|
| The orange and white surfaces looked good. | The cover and cam logo face up. Both use six top layers at 25 mm/s. The grooved rim and flush black inlay remain. | Compare the top finish and six letters with [photo 2929](../../../../print-log/2026-12-31-grigri-pretzl/photos/IMG_2929.jpg). |
| Supports damaged the black parts. | The chassis, handle and housing print posts up. The handle has a flat back and a thicker base around its drive pin. | Check the first layer and inspect every post before assembly. |
| The orange tool slipped out and broke. | The new [cam return](../../../../releases/grigri/v4/Desk.html#cam) has no temporary pin. Anchor 05 and cam 06 carry permanent 4.4 mm posts. Housing 11 covers the loop. | Fit the band from the rear with both posts visible. Check that it stays flat through 40°. |
| The grip needed a separate printed spiral and a preload key. | The [handle return](../../../../releases/grigri/v4/Desk.html#handle) uses the same elastic. Carrier 04 has a curved slot. The cam heel closes the pocket. | Check both short pulls and the new 120° limit. Watch the last 2 mm of return. |
| M3 hardware was hard to find. | Three identical #6-32 screws replace the metric hardware. The rear housing now holds its own nut. | Check the nut fit on the test. Check each pivot without an elastic before the final assembly. |

**Why the stroke changed.** A band around this hub loses leverage as the two posts move apart. At about 123.3° of handle travel, the straight span reaches the hub. The handle now stops at 120° instead of 174°. The drive pin starts 54° farther around the pivot. This preserves the final contact with the chassis. The cam still turns 40° and the cover opens 135°.

**Post clearance.** Each slot provides 0.45 mm of radial clearance along the narrow track. Both pockets are 2.8 mm deep at the post tips. The 1.6 mm stem below each head takes a single 1 mm cord. Keep the two tall alignment and drive pins outside the handle loop.

## Assembly order

Use the [four-page guide](../../../../releases/grigri/v4/Bench.pdf). Open the [offline viewer](../../../../releases/grigri/v4/Desk.html) in a browser. Select **Cam elastic** or **Handle elastic**. Set the slider to the entry angle first. Then return to zero for the elastic.

1. Fit anchor 05 in the chassis. Turn cam 06 clockwise 20° from rest. Insert its head through the round opening.
2. Return the cam to rest. Fit axle 07 and the center screw from the front. Turn the stack over.
3. Put one loop around the hub and under both lips. Close the rear housing. Fit the rear nut.
4. Insert the sleeve and screw from the rear. Rotate the handle 30° counterclockwise relative to carrier 04.
5. Lower the carrier over the short post. Fold the handle. Seat the second loop under both lips.
6. Lower the chassis onto the handle. Align the tall white peg with the hole under the cam heel.
7. Seat the handle nut in the front of the cam. Tighten the screw gently from the rear.
8. Fit the upper saddle, cover and retainer. Insert the cover screw from the front.

If any part rocks, stop. Never use the screw to pull a misaligned joint together. Test the returns with the model flat. Check again after 100 cycles and an overnight rest. Stop if a post cracks or a loop rolls off, rubs or binds.

## Verification and rebuild

The [checks](check.py) exercise nine assembly paths, 38,961 drive pin positions, 101 cam and cover positions, 121 handle positions and six end stops. The [band calculation](band.py) predicts 15.6–27.0% extension at the cam and 15.6–38.0% at the handle. These values describe the loop length. They exclude friction, material stiffness, wear and print variation.

The CAD check lifts the seated loop straight toward the tips without changing its shape. At 13 positions per mechanism, both lips obstructed that path. A real elastic can stretch or roll over the lip. The physical tilt test remains open.

Bambu Studio 02.09.02.65 sliced all six plates across the three projects. Only 06 has support paths. Its moving post starts on the bed and has continuous outer walls through all 39 exposed layers. All six post heads reach 5.6 mm in the toolpaths. Estimated radial entry clearance is 0.32 mm on the cam, 0.29 mm on the handle and 0.32 mm on the test. The support paths clear the widest part of the cam post by at least 0.45 mm per side. The short test uses the same elastic geometry. It cannot predict return under the weight of the full grip.

From the repository root, use the [shared Python dependencies](../../../../shared/cams/requirements.txt). The build writes to `build/grigri/v4/`. It does not start a printer.

```sh
python -m design.products.grigri.v4.check
python -m design.products.grigri.v4.make
```

For the bench guide and studio image, install Playwright with Chromium and Mitsuba 3.9.1. Use `python -m design.products.grigri.v4.make --media`. Set `CHROMIUM_BIN` for an existing browser. After any geometry change, slice the projects again.
