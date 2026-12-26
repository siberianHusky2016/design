# MildCountry V2 · Silver trigger wires

For active work, use the [MildCountry family builder](../../../../design/README.md). See the [V2.5 fit checks](../../../../design/products/mildcountry/TODO.md) for the shared bridge. The files below document the earlier prints.

## V2.3 Gold #2

**Tabletop toy only. Never use it for climbing or load support.**

[Print and assembly guide](gold-2-v23-guide.html) · [A4 guide and wire gauges](gold-2-v23-guide.pdf) · [Interactive assembly](gold-2-v23.html) · [Exploded head](gold-2-v23.html#split) · [13 STLs](MildCountry%20V2.3%20Gold%202%20STLs.zip)

| Bambu A1 project | Contents | PETG | Time | Changes within plates |
| --- | --- | ---: | ---: | ---: |
| [V2.2 upgrade](MildCountry%20V2.3%20Gold%202%20Upgrade%20A1.3mf) | 8 parts on 3 plates | 47.97 g | 3 h 09 min | 0 |
| [Complete kit by color](MildCountry%20V2.3%20Gold%202%20By%20color%20A1.3mf) | 13 parts on 4 plates | 61.28 g | 4 h 03 min | 3 |
| [Complete kit on one plate](MildCountry%20V2.3%20Gold%202%20A1.3mf) | 13 parts in 4 sequential groups | 61.75 g | 3 h 46 min | 4 |

These estimates use Bambu Studio 2.9.2.65, an A1, a 0.4 mm nozzle, 0.20 mm layers and textured PEI. Open one 3MF as a project. Keep the groups, orientations, supports and scale. Check the plate order and spool assignments in Preview.

- **Upgrade from V2.2.** Reuse trigger 03, spacers 05 and 09, axles 12 and 13, and the #6-32 screw and nut. Check each split tip for cracks or permanent bends. Print the four gold lobes, both white caps and the black stem and bridge. Each plate uses one filament.
- **Full kit by color.** Plate 2 adds both axles and spacers. Plate 4 prints only the V2.2 trigger. If you already have the trigger, skip plate 4.
- **One plate.** Map slots 1–3 to black, white and gold PETG. Keep **By object** and automatic filament switching on. The order is gold lobes, white hardware, two-color trigger, then black stem and bridge. The groups have at least 75.76 mm of clearance with supports and brims. The profile requires 73 mm.

The [black stem](gold-2-v23.html#unpainted) has two 0.60 mm cuts below the triangular panels. Paint the [WC ring and two bars](gold-2-v23.html#logo) white on the MILDCOUNTRY side. Paint the [6 mm numeral](gold-2-v23.html#loop) white on the nut side. Hold the loop up to read the 2. Only the original trigger uses two filaments. Its STL has no color assignments. Use the 3MF for the flush lettering.

Both caps and the bridge retain their bearing seats. V2.3 removes the eight side pads and restores three larger windows per lobe. The pivot bosses, return studs, joint, trigger travel and wire paths stay the same. The 625 rigid positions cover five distributions of the 0.40 mm lateral clearance. Physical tests must establish sideways play and return behavior. Compare both revisions without a load.

### Rebuild V2.3

These historical scripts read the original CAD package from local Git commit `78c32d9`. Each script uses a temporary source directory. The active family builder uses the working tree directly.

Install the [shared dependencies](../../../../shared/cams/requirements.txt). In this directory, run the following commands.

```sh
python gold_23_export.py
python gold_23_view.py
python check_gold_23.py
```

For the guide images and PDF, run `python gold_23_view.py --shots` with Playwright and Chromium. Set `CHROMIUM_BIN` to use an existing Chromium executable.

Slice each project separately with Bambu Studio. For the CLI, use `--orient 0 --arrange 0 --slice 0`. Run `python check_gold_23_plate.py OUTPUT_DIR` for each directory with `result.json` and the plate G-code. The check reads filament changes, spacing, trigger lettering and both engraving depths from the toolpaths.

The [assembly](gold_23.py) uses the [head](gold_23_head.py), [stem and bridge](gold_23_stem.py) and [V2.2 trigger](gold_2_trigger.py). The V2.2 generators still include the pads by default.

## Gold #2 with a recessed stem screw

**V2.2 · Tabletop toy only. Never use for climbing or load support.** [A1 project](MildCountry%20V2.2%20Gold%202%20A1.3mf) · [Single-body STLs](MildCountry%20V2.2%20Gold%202%20STLs.zip) · [Build guide](next-iteration.html) · [Plate map](gold-2-review/plate-map.png) · [3D assembly](gold-2-v22.html) · [Wire marks](next-iteration.html#batch)

Open the 3MF as a project in Bambu Studio. Select the A1 with a 0.4 mm nozzle and textured PEI. Map PETG slots 1–3 to black, white and gold. Keep **By object**, 100% scale, the saved orientations and all four groups. Do not split the groups or auto-arrange them. The loose STLs omit the sequence and filament assignments.

| Order | Bed location | Parts | Filament |
| --- | --- | --- | --- |
| 1 | Front right | Four lobes | Gold |
| 2 | Back left | 02 bridge | Black |
| 3 | Back right | Two axles, two caps and two spacers | White |
| 4 | Front left | 01 stem with integral loop and 03 trigger | Black and white |

The tallest part prints last. Slice and check the order in Preview. Stop if Studio reports a collision. The saved A1 slice leaves at least 75.2 mm between groups including supports and brims. The profile requires 73 mm. The two-color grip uses 190 of the 192 filament changes. Sequential printing uses no prime tower. Bambu Studio 2.9.2.65 estimates 9 h 35 min and 136.97 g of PETG. Keep automatic filament switching enabled.

![Gold 2 plate showing the four numbered groups](gold-2-review/plate-map.png)

Use one [#6-32 × 2 in round-head screw, 846-725](https://www.homedepot.ca/product/paulin--6-32-x-2-inch-flat-round-head-square-drive-machine-screw-zinc-plated-14-pcs-/1000120211) and a [matching hex nut, 846-645](https://www.homedepot.ca/product/paulin--6-32-hex-machine-screw-nut-zinc-plated-20pcs/1000146245). The uncut screw runs through the center of the stem. Load the nut from the emblem side below the trigger. The [joint section](gold-2-review/joint.svg) shows the recessed head, nut and tip. Use a long #1 square driver with at least 55 mm of working reach. Keep it straight to protect the thin walls between the tool passage and the axles. The ⅜ in screw (846-717) is too short.

The pack listings omit the head and nut dimensions. Check your hardware against the [guide limits](next-iteration.html#joint) before printing. The [round-head reference](https://boltdepot.com/Product-Details?product=1722) and [machine nut dimensions](https://boltdepot.com/Product-Details?product=2643) give representative sizes. The square recess in the viewer is illustrative. The head model allows Ø7.0 × 2.65 mm. The nut model allows 7.94 mm across flats and 2.90 mm thickness.

Use the new bridge, stem, caps and lobes together. The trigger, spacers and snap axles are unchanged from the earlier Gold V2.2 kit. The smaller return studs have 3.8 mm shafts and 5.8 mm retaining lips. Each of the eight mirrored pads spans 44° and has a 1.8 mm wide base.

Install the [shared dependencies](../../../../shared/cams/requirements.txt). Run these commands in this directory to regenerate the V2.2 files and check the assembly.

```sh
python gold_2_export.py
python gold_2_view.py
python check_gold_2.py
```

After a Bambu Studio 2.9.2.65 CLI slice, run `python check_gold_2_plate.py SLICER_OUTPUT_DIR` on the directory with `plate_1.gcode` and `result.json`. This checks the four groups, filament order, separation, heights and tool-change lifts. It does not simulate the printer firmware.

The [assembly](gold_2.py) combines the [head](gold_2_head.py), [grip and bridge](gold_2_stem.py) and [trigger and wires](gold_2_trigger.py). The checks cover joint insertion, axle clips, pad contact areas, trigger travel and wire paths at five stack positions. They use rigid geometry and approximate elastic shapes. A print must establish springback, surface finish, comfort and durability.

## Previous versions

**For Blue #3 with printed snap axles**, start with the [stem fit check and replacement](blue-3-iteration.md#replacement-stem). Use the [V2.1 assembly guide](bench-guide.html) or [A4 PDF](bench-guide.pdf). The [3D assembly](blue-3-v21.html) shows the snap joints and wire paths. The instructions below cover the [earlier V2 screw kits](bench-guide-v2.html).

[Shopping list](SHOPPING.md) · [See the clip engage](study.html#3-joint) · [Watch a wire move](study.html#2-wire) · [Whole model](study.html#2) · [Wire diagram](Wire%20guide.png) · [Two-piece clip test](Snap%20test%20A1.3mf)

**Tabletop mechanical toy only. Never climb with it, support weight or judge a placement.** Store this prototype separately from real gear. Keep the small parts away from children. Wear eye protection when cutting wire and testing elastics.

![Assembled Gold #2 and the single-piece components that make up the prototype](overview.png)

Each lobe now pulls on **one silver 0.61 mm Beadalon 49-strand wire**. The wire loops around a rounded bridge in the lobe and another in the trigger. Two plain Beadalon #2 tubes close the loops. Each loop sits in a shallow channel. The tubes stay on the free span, so neither one has to act as a stopper. The four return rings reopen the lobes.

There are **11 single-piece prints**, two pivot screws, two nuts, four wires, eight crimp tubes and four rings. The stem has two flexible tabs that click into side windows in the head bridge. No separate clip, joint screw, glue or knots are needed. The crimps are permanent. To replace a wire, cut it and use two fresh tubes.

### Which files to print

- **New build** · Use the [complete three-plate A1 project](Gold%202%20prototype%20A1.3mf) or [individual STLs](Gold%202%20individual%20STLs.zip). The [viewer](study.html#2) shows all three sizes with the snap joint. Gold #2 has the full kit here. The Blue #3 black job is described below.
- **Earlier #6-32 silver-wire build** · The two pieces to replace are 01 stem and 02 head bridge. Use a matched pair in your size. All other parts carry over. Set aside the short joint screw and nut.
- **Earlier M3 silver-wire #2** · Print the [four-part A1 conversion plate](Gold%202%20fastener%20upgrade%20A1.3mf) once in a single colour, or select 01, 02, 07 and 11 from the individual STLs to keep the original colour scheme. Replace the stem, head bridge and both forks together. Keep the trigger, lobes and spacers. Unload the rings first. If a wire must be cut, use fresh tubes.
- **Earlier cord versions** · Use the complete build for this revision. The original 17-print kit and the earlier cord study have different connections.

The thumb loop is smooth. The stem retains the MildCountry wordmark on the front and the size number on both sides. Both axles take **#6-32 × 3 in** machine screws and ordinary #6-32 hex machine nuts. See the [shopping list](SHOPPING.md) for RONA item numbers, alternatives and fit limits.

### Blue #3 black plate

One black set is 01 stem, 02 head bridge, 03 trigger, 04 left inner lobe and 08 right inner lobe. The sixth object is a separate **Cam D gate** for the 77.5 mm frame. It is already scaled. The frame, blue outer lobes, silver forks and spacers are outside this job. The Gold wire gauge and short rail are size-specific.

The black plate uses a single Bambu PETG Basic profile on an A1 with a 0.4 mm nozzle, textured PEI, 0.20 mm layers, three walls, Arachne, 15% infill and no supports or brim. Bambu Studio estimates 41.04 g and about 1 h 54 min. The slice archive flags the bed temperature even at the stock 70 °C preset. Match the actual filament and plate before reprinting. To recreate the project locally on macOS, run `python blue_black.py /path/to/output-directory` from this folder in the repository. This creates one 3MF and never sends a print. The gate adapts Daniel Nilsson’s [original clip](https://archive.org/details/thingiverse-5334642) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Keep the clip away from climbing and load-bearing applications.

## 1 · Practice the wire connection first

Choose [Cable test A1.3mf](Cable%20test%20A1.3mf) or [Cable test.stl](Cable%20test.stl). This small plate includes a marking guide, a section of the lobe with one hole pair and a section of the trigger with two pairs. The holes and bed orientations match the full parts. Use a spare 180 mm blank, two #2 tubes and a standard Beadalon crimper. No screws or rings needed.

![Guide to the two wire loops, tube placement and marking positions](Wire%20guide.png)

1. Check that the printed guide measures 180 mm from end to end. Lay the straight wire in the groove, flush with the L end. Mark the four transverse lines with a fine pen. With a ruler, measure **25.1, 72.9, 117.9 and 154.9 mm** from that same end. The letters identify the two lobe marks (L) and the two trigger marks (T). These are initial settings for Gold #2 only.
2. Slip the first tube onto the L end and slide it toward the second L mark. Start on the lobe sample's face with **two separate holes**. Push the short end through one, wrap over the rounded bridge on the far face and return through the other. Feed it back through the same tube. Bring the two L marks together inside the tube. The passes should be parallel. If the wire frays, kinks or catches, stop and inspect the cut, tube and printed holes.
3. Form the upper tube using [Beadalon's crimping instructions](https://www.beadalon.com/content/crimping_technique.asp). Pull gently on the free span and check that neither mark moves. Do not reuse a squeezed tube.
4. At the T end, repeat with one pair on the trigger sample. Enter from the two-hole face, turn through the recessed underside and return to the second tube. Bring the two T marks together. The nominal spacing is **44.9 mm between tube centres** on a straight span. On the practice piece, crimp and check for slip. On a complete cam, adjust this end before crimping.
5. Capture the offcuts. Trim only the short tails, leaving about 1 mm beyond the tube as modelled. Check that no sharp strand is exposed or catches a finger. Verify the actual formed crimps fit inside a Ø2.4 × 2.6 mm envelope. A larger crimp needs a new clearance check.

The 180 mm cut includes handling allowance. The ideal finished path including the two short tails is about 134 mm. The printed guide sets starting marks. Crimping, bending and the actual hole surfaces can change the working length. The test pieces check threading and grip, and the complete head checks motion.

## 2 · Snap the stem into the bridge

[Two-piece snap test](Snap%20test%20A1.3mf) · [Joint trial A1.3mf](Joint%20trial%20A1.3mf) · [Joint trial.stl](Joint%20trial.stl) · [Interactive joint](study.html#2-joint)

![Teal shows the integral stem clips. The left side is locked. The right side shows the straight insertion path.](joint.png)

All three sizes share the same clip geometry. The stem is shown in teal to make the tabs visible. Print it in black. The small snap test reproduces both halves of the joint with their original bed faces. Its two pieces are disposable. The larger trial includes a short rail and the complete #2 bridge and trigger. You can reuse 02 and 03 from that trial.

1. **Check the prints.** Clear any strings from the split between the arms and the two windows. Check the roof over the 6.6 mm wide socket for sag. Both tabs should sit straight and move independently. Leave the square ledges intact.
2. **Fit the trigger first.** Skip this step for the small snap test. Hold the stem upright, lettering toward you. Slide the trigger down over the two tips. The scalloped finger surfaces and paired holes face the head. The recessed channels face the thumb loop. Slide the trigger toward the lower stop.
3. **Press straight in.** The tabs sit toward the back of the stem. Match them to the offset opening at the bottom of the bridge. Push along the rail, keeping the flat back faces aligned. The tapers squeeze the two arms inward. At the stop, each tab should spring into a side window. Do not twist or force it.
4. **Inspect both sides.** Each window should show a pad with its lower edge caught above the ledge. Tug gently on the stem. Stop if a tab is missing from its window, stays bent, whitens, cracks or slips out. Check the trigger moves freely between both stops before adding wires or rings. Nominal travel is 20.8 mm on Red, 23.6 mm on Gold and 26.4 mm on Blue.
5. **To release**, unload the rings and wires and slide the trigger down. Push the stem toward the bridge slightly to unload the ledges. Squeeze both exposed pads inward together, then withdraw the stem straight along the rail. Release once the shoulders enter the socket. Avoid prying the arms apart.

## 3 · Print Gold #2

Choose [the three-plate A1 project](Gold%202%20prototype%20A1.3mf) or [eleven individual STLs](Gold%202%20individual%20STLs.zip). Keep the supplied orientation and use millimetres at 100% scale. The left and right lobe pairs are handed. The complete set excludes the trials and the conversion plate. The renders show optional paint on the treads, lettering and loop.

| Plate | Parts | PETG | A1 estimate |
|---|---|---:|---:|
| Snap test, separate | Two short sections of the actual joint | 5.16 g | 23 min |
| Cable test, separate | 180 mm guide and two test sections | 7.22 g | 37 min |
| Joint trial, separate | Short rail, 02 and 03 | 16.76 g | 55 min |
| 01 Graphite | 01 stem, 02 bridge, 03 trigger, 04 and 08 inner lobes | 36.85 g | 1 h 53 min |
| 02 Silver | 05 and 09 spacers, 07 and 11 forks | 6.37 g | 47 min |
| 03 Gold | 06 and 10 outer lobes | 9.87 g | 43 min |
| **Complete prototype** | **11 prints** | **53.09 g** | **3 h 24 min** |
| Conversion only, separate | 01 stem, 02 bridge, 07 and 11 forks | 25.75 g | 1 h 35 min |

Bambu Lab A1, 0.4 mm nozzle, Generic PETG, textured PEI, 0.20 mm layers, three walls, Arachne, 15% infill, 0.15 mm elephant-foot compensation. No supports or brim in these slices. Use one filament per plate. Verify the actual spool and bed settings. Times include preparation and exclude spool swaps, assembly and adjustment.

## 4 · Build the removable head

[Exploded head](study.html#2-head) · [Hardware dimensions and suppliers](SHOPPING.md)

With the stem marking toward you, axle A is closest to you and B is behind it. Build each side **from the outer end plate inward**. The fork with the two round screw seats goes on the left.

| Piece | Left | Right | Orientation and wire destination |
|---|---:|---:|---|
| Fork | 07 | 11 | Both sleeves point inward. |
| Gold outer lobe | 06 | 10 | Round bore on A, stud toward fork, ring around B. Wire goes to the rear pair on the same wing. |
| Two-hole spacer | 05 | 09 | Fit over both sleeves between lobes. |
| Black inner lobe | 04 | 08 | Round bore on B, stud toward bridge, ring around A. Wire goes to the front pair on the same wing. |

1. **Dry fit.** Assemble the joint as above. Try both head stacks without wires or rings. Seat all four sleeve tips in the bridge. Seat the two nuts in the deep hex pockets on the right. Insert the two 3 in #6-32 screws through the round seats on the left. Start both by hand and snug evenly. Both ends should be recessed. The stationary sleeves carry the clamp force. Each side leaves 0.8 mm of nominal axial play. If a lobe binds with seated screws, inspect the sleeves and pockets. Avoid crushing the thin sleeve walls. Check full nut engagement on both axles.
2. **Prepare the four lobe ends off the head.** Take the stacks apart. Mark four blanks using the guide. Start each L end on the face opposite the stud. Enter the hole nearer the pivot, turn around the recessed bridge on the stud side and return through its neighbour. Crimp as practised. The tube centre sits about 16 mm along the pull line from the eye centre. Leave the long T end free. Both wires on a side will exit into the gap between the two lobes.
3. **Rebuild the stacks.** Fit the outer ring over its stud and B as the outer lobe slides on. Add the spacer and inner lobe. Fit the inner ring around its stud and A. Keep the wires clear of the spacer and rings. Seat the forks and reinstall both screws and nuts. Try a light ring first and stop if a post bends.
4. **Fit the trigger ends.** Place a fresh tube over each T end. Enter the hole nearer the stem in the correct pair, pass around the underside bridge, return through the neighbouring hole and feed the end back through its tube. Each wing has a front pair and a rear pair. Keep the two wires separate. Position each tube about 12 mm up the wire from the wing.
5. **Set the length before closing the lower tubes.** Hold the trigger against the head-end stop and match the lobes to the [open view](study.html#2). Bring the two T marks together and remove slack without starting to close the lobe. Use temporary tape on the tails while comparing the four positions. Check movement gently while holding the uncrimped tails. Adjust for equal opening, then form each T tube individually. Keep pliers clear of adjacent wires. If access is tight, mark the setting, unload the rings and move the loose stack aside for access.
6. **Test before trimming.** Look for slipped marks, binding or damage to the nylon coating. Both stops should engage before the opposite axles hit the ends of their curved slots. Trim as on the test piece. Release from several partial pulls, then from full travel. Try each wing gently. Stop if a lobe lags, a ring slips, a fastener loosens, a wire catches or a printed part whitens or cracks. Reinspect after 100 unloaded cycles and again after a rest.

## What was checked

| CAD size | Trigger travel | Open to pulled span | Minimum projected wire clearance to spacer outline |
|---|---:|---:|---:|
| #1 Red | 20.79 mm | 52.07 → 38.79 mm | 0.89 mm |
| #2 Gold | 23.64 mm | 65.22 → 48.12 mm | 1.50 mm |
| #3 Blue | 26.41 mm | 84.73 → 63.38 mm | 3.64 mm |

**Hardware fit.** The axle sleeves retain their 5.6 mm outside diameter and 27 mm length. A 4.0 mm bore leaves 0.8 mm of plastic per side. The head is now 80 mm wide along the axles, up from 74 mm with the previous metal forks. The left screw recess is 3.2 mm deep and the right nut pocket is 6.2 mm deep. The asymmetry keeps both axle ends inside the forks. Both nut pockets measure 8.4 mm across flats.

The screw and nut seats are 70.6 mm apart. The nominal thread projects 2.70 mm past a 2.9 mm nut and stops 0.60 mm below the outer face. At the short end of the [length tolerance](https://amesweb.info/Fasteners/Machine-Screws/General-Data.aspx), 0.41 mm remains past the nut. Check the actual thread engagement. The head clearance check covers Ø7.0 × 2.65 mm and a Ø6.4 mm slim driver shaft.

**Size comparison.** The longer clip replaces the side hook. The grip, trigger stops and assembled length stay in the same positions. The new stem extends farther inside the head bridge. Measure each wire blank from the lobe end before forming the two loops. Use a ruler for the red and blue sizes. These marks are nominal starting points.

| Size | Printed stem length | Four marks on a 180 mm blank, in mm |
|---|---:|---|
| Red #1 | 177.18 mm | 29.4, 77.2, 113.6, 150.6 |
| Gold #2 | 180.03 mm | 25.1, 72.9, 117.9, 154.9 |
| Blue #3 | 182.81 mm | 19.9, 67.8, 123.0, 160.1 |

**Clip geometry.** Each arm is 1.75 mm thick and 6 mm wide at its straight section. The 9.8 mm tip pair fits through the 11 mm trigger opening. The 7.6 mm socket and 9.8 mm wide pads give 1.1 mm nominal engagement per side. There is 0.30 mm of axial play. The checks use an assumed inward deflection of 1.30 mm per shoulder and a rounded slot root. They check for contact on each locked shoulder, clearance while pressed, straight insertion and extraction, plus extra trigger motion at maximum play. This is a kinematic approximation. It cannot predict how hard the tabs are to press, whether they return fully, or how long they last.

The wire rides in the centre of the 5.4 mm lobe gap. Each printed loop has two Ø1.6 mm holes on 4.36 mm centres. The viewer shows nominal Ø1.8 × 2 mm tubes before crimping. The interference check uses a larger Ø2.4 × 2.6 mm cylinder at each of the eight tubes. That allowance is a design assumption. The formed cross-section depends on the tool and technique.

The three sizes passed 125 nominal positions each. Checks cover rigid parts, wire paths, both strands at each tube, clearance to other wires and tubes, end stops, and sampled dry insertion and driver paths. The nominal #2 path varies by less than 0.05 mm over the stroke. The wire can shift over the lobe saddle as it turns. The geometry check cannot establish friction, fatigue, tension, springback, tool access for crimping or retention. All seven Gold and trial plates sliced in Bambu Studio 2.7.1.62. The saved slice archives flag high bed temperature relative to the filament profile and mark the silver, gold and conversion plates as incompatible with traditional timelapse. Check the actual spool and bed preset and leave timelapse off. Fit, retention and fatigue have not been bench-tested.

To rebuild in this repository, install the shared cam requirements. In this folder run `python check.py`, `python viewer.py` and `python guide.py`. For the renders use Mitsuba 3.9.1 with `python render_study.py` and `python render_study.py --joint`. Finish with `python prototype.py` to generate and check the projects, individual STLs and ZIP files. It reads the local joint trial's A1 settings with the Toytem fit project as a fallback. Slicing is a separate step.
