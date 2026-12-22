# Toy cams and carabiners

| Folder | Contents |
| --- | --- |
| [designs](designs/) | Editable [cams](designs/cams/) and [BlockDiamond clips](designs/carabiners/BlockDiamond.scad) with their source meshes |
| [prints](prints/) | [Cam STLs and 3MF kits](prints/cams/) and [clip STLs and 3MF projects](prints/carabiners/) |
| [references](references/) | [Original cam files](references/cams/), [carabiner source archive](references/carabiners/) and [Gear Stik organizer](references/gear-organizer/) |
| [docs](docs/) | [Cam assembly diagrams](docs/cams/) and [carabiner renders](docs/carabiners/blockdiamond-frames.png) |

The [BD Number 2 reference ZIP](references/cams/BD%20Number%202%20Cam%20-%20859393.zip) uses Git LFS. If your clone contains a small pointer file, install Git LFS and run `git lfs pull` from the project folder. The designs and print files work without this archive.

## Toytem and Needle prototypes

**Tabletop souvenirs only. Never use either toy for climbing or protection.** Physical fit and return remain untested.

Choose a Toytem size. Each Bambu project contains three plates and 43 parts. The black frame, white head and colored links each use one spool. Each bar has its own return band.

| Toytem project | Front span, pulled → open | Rear span, pulled → open | Trigger travel |
|---|---:|---:|---:|
| [#1 Blue](prints/cams/pocket/numbered/1/Toytem%201.3mf) | 40.1 → 52.1 mm | 37.7 → 49.0 mm | 12 mm |
| [#2 Red](prints/cams/pocket/numbered/2/Toytem%202.3mf) | 45.2 → 64.9 mm | 37.9 → 54.5 mm | 18 mm |
| [#3 Orange](prints/cams/pocket/numbered/3/Toytem%203.3mf) | 64.1 → 84.5 mm | 53.8 → 70.9 mm | 16.2 mm |

[3D viewer](docs/cams/pocket/assembly.html) · [Fit check](prints/cams/pocket/Fit%20check.3mf) · [Assembly guide and STLs](docs/cams/pocket/README.md) · [Plate maps and sorting templates](docs/cams/pocket/numbered.pdf) · [Tabletop test](docs/cams/pocket/bench-check.pdf)

Keep the black cheeks, white lobes and links together by size. All three sizes use the same plain white axle caps. The renders show optional paint and decorative ribbon.

![The three Toytem sizes at the same scale](docs/cams/pocket/numbered/lineup.png)

The [original Toytem](prints/cams/pocket/Toytem%20colors.3mf) and [Mildcountry Needle](prints/cams/pocket/Needle.3mf) still have 21 mm of travel. See the [hand check](docs/cams/pocket/grip-check.pdf) and [original plate maps](docs/cams/pocket/parts.pdf).

## Printing a cam

### Alpine set · one of each size

![Alpine set with black stems and trigger housings, orange grips, white pivots and red, orange and blue heads](docs/cams/alpine.png)

For all three toys, print each of the five numbered [Alpine plates](prints/cams/alpine/) once. Open one STL at a time at **100% in millimetres**. Keep the supplied layout and orientation. Each of the 54 parts prints in one filament. The [plate map](docs/cams/alpine-plates.pdf) shows which parts go together.

| Plate | Parts | What to keep together |
| --- | ---: | --- |
| [01 Black](prints/cams/alpine/01%20Black.stl) | 12 | Three groups from left to right, #1 through #3. Each has a stem, its pair of links and a housing. |
| [02 White](prints/cams/alpine/02%20White.stl) | 24 | One row of eight pins and caps per cam |
| [03 Orange](prints/cams/alpine/03%20Orange.stl) | 10 | Three Pin 3 shaft and button pairs, plus the four #2 lobes |
| [04 Red](prints/cams/alpine/04%20Red.stl) | 4 | All four #1 lobes |
| [05 Blue](prints/cams/alpine/05%20Blue.stl) | 4 | All four #3 lobes |

For just the **four black parts of one cam**, choose [#1](prints/cams/alpine/single/Cam%20%231%20black.stl), [#2](prints/cams/alpine/single/Cam%20%232%20black.stl) or [#3](prints/cams/alpine/single/Cam%20%233%20black.stl). Each file has one engraved stem, two matching trigger links and one housing with paired fins. Skip these files if you printed 01 Black.

### Single cam

For one toy, use the **complete kit** for your size, or combine **one [Common.stl](prints/cams/split/Common.stl)** with **one matching unique STL**. Both routes give the same 18 pieces. For three complete toys, print the common set three times and each unique set once.

| Set | Pieces per cam |
| --- | --- |
| Common · 11 | Sleeve, one each of Pins 1, 2, 4 and 7, one Pin 3 shaft and its button, two Pin 5 pivots and their two caps |
| Unique · 7 | Four lobes, two matching trigger links and the stem engraved with the size |

The cam ends at the original stem eye. The hook, latch and hinge pin (Pin 6) shown in the old reference images are omitted. For an optional clip, print one [Cam D with its matching gate](#cam-d-for-toy-cams) separately.

The stem fits all three sizes. Its engraved number determines which file includes it. The complete and split STLs preserve the original part positions. For these files, import at 100% scale in millimetres. In Bambu Studio, use **Split → To Objects** and **Arrange** to fit the pieces on the plate. Keep the supplied print orientations.

| Size | Edit | Complete kit | Unique set | Replacement links |
| --- | --- | --- | --- | --- |
| #1 | [OpenSCAD](designs/cams/Cam%20%231.scad) | [18 pieces](prints/cams/complete/Cam%20%231.stl) | [7 pieces](prints/cams/split/Cam%20%231%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%231%20links.stl) |
| #2 | [OpenSCAD](designs/cams/Cam%20%232.scad) | [18 pieces](prints/cams/complete/Cam%20%232.stl) | [7 pieces](prints/cams/split/Cam%20%232%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%232%20links.stl) |
| #3 | [OpenSCAD](designs/cams/Cam%20%233.scad) | [18 pieces](prints/cams/complete/Cam%20%233.stl) | [7 pieces](prints/cams/split/Cam%20%233%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%233%20links.stl) |

### Upgrading a printed cam

![Cam 1 before and after, showing the continuous rim, the new released position and the enlarged numeral](docs/cams/mildcountry-placement.png)

**For #1, replace just [both links](prints/cams/replacements/Cam%20%231%20links.stl) to uncover MILDCOUNTRY.** The slider returns 13.1 mm farther toward the head. The original Alpine stem, lobes, housing and pins still fit. Check the [stop orientation](#swapping-heads) before gluing. Glued joints may need new pins and caps.

For all three changes on #1, print [04 Red](prints/cams/alpine/04%20Red.stl) and [#1 black](prints/cams/alpine/single/Cam%20%231%20black.stl). The black plate includes a spare housing. In Bambu Studio, use **Split → To Objects** and remove that housing if reusing yours. Keep all four lobes of a size together. Mixing old and new profiles gives uneven contact.

For individual replacements, use the files below. Print the stem and lobes flat and both halves of [Pin 3](prints/cams/replacements/Pin%203.stl) upright as supplied. Each part prints in one filament. These are toys only. Never use them for climbing or to support weight.

| Size | Four matching lobes | Grooves per lobe | Engraved stem |
| --- | --- | ---: | --- |
| #1 | [Lobes](prints/cams/replacements/Cam%20%231%20lobes.stl) | 16 | [Stem](prints/cams/replacements/Cam%20%231%20stem.stl) |
| #2 | [Lobes](prints/cams/replacements/Cam%20%232%20lobes.stl) | 20 | [Stem](prints/cams/replacements/Cam%20%232%20stem.stl) |
| #3 | [Lobes](prints/cams/replacements/Cam%20%233%20lobes.stl) | 26 | [Stem](prints/cams/replacements/Cam%20%233%20stem.stl) |

The existing links fit the new housing. Use the [matching full-width Pin 5 set](prints/cams/replacements/Pin%205.stl) with this housing. The earlier stepped pins are too short to reach both fins.

The round-bottom grooves are about 1.66 mm wide and 0.70 mm deep. The #1 and #2 rims rise smoothly over the link eyes so the grooves continue past the pin sockets. This increases the fully squeezed lobe spans by 2.6 mm and 2.1 mm respectively. The open spans and all pin locations stay the same.

All three sizes passed a CAD motion check at 2,001 positions each. The five Alpine plates and three single-cam black plates sliced without supports in Bambu Studio using a P1S, 0.4 mm nozzle, 0.20 mm Standard profile and Generic PETG. Check the actual stack for side play and free movement before gluing. The revised parts have not been physically tested.

## BlockDiamond carabiners

**Accessory clips for light gear only. Never use these for climbing, fall protection or supporting a person.** The name and diamond mark are a joke. These clips have no load rating.

### Cam D for toy cams

The **Cam D** fits the modeled 16 mm stem eye on all three cam sizes. The frame color identifies the size. All three clips use the same frame geometry and silver gate.

![Red #1, yellow #2 and blue #3 Cam D clips with silver gates and recessed shoulders](docs/carabiners/cam-d-colors.png)

| Bambu Studio project | Plate 1 · frame and inlays | Plate 2 · gate |
| --- | --- | --- |
| [Cam #1](prints/carabiners/cam/Cam%20D%20with%20Gate.3mf) | Red in slot 1, black in slot 2 | Silver in slot 3 |
| [Cam #2](prints/carabiners/cam/Cam%20D%20%232%20with%20Gate.3mf) | Yellow in slot 1, black in slot 2 | Silver in slot 3 |
| [Cam #3](prints/carabiners/cam/Cam%20D%20%233%20with%20Gate.3mf) | Blue in slot 1, black in slot 2 | Silver in slot 3 |

Print both plates at **100%**. Keep the parts flat with **MILDCOUNTRY** up. The full-size Universal Gate is too large for this frame.

For a single color, use the engraved STL. The 3MF fills the letters even if you assign the same filament to both parts.

To check the lettering on your plate, print the [marking test strip](prints/carabiners/cam/Cam%20D%20marking%20test.stl) at **100%** with the marks down. The strip reproduces the underside of the spine. Bambu Studio estimates 0.84 g of PETG. [Compare the original engraving, the larger engraving and the black inlay](docs/carabiners/cam-d-markings.png).

The 3.8 mm [cam emblem](designs/cams/source/artwork.scad) sits 1.5 mm to the left of **MILDCOUNTRY**. The two bars are 0.45 mm thick. The [back markings](designs/carabiners/source/cam-markings.scad) show **22N ↔** along the spine, **7N ↕** across it and **10N** beside an open gate. **These markings are decorative. The clip has no load rating.**

![Blue Cam D with the front emblem and wordmark on the left and all three marks on the right](docs/carabiners/cam-d-sides.png)

| File | Contents |
| --- | --- |
| [Single-color STL](prints/carabiners/cam/Cam%20D%20with%20Gate.stl) | Frame with recesses on both faces and the matching gate side by side |
| [Frame](prints/carabiners/cam/Cam%20D%20frame.stl) or [gate](prints/carabiners/cam/Cam%20D%20gate.stl) | Individual replacement STLs |
| [OpenSCAD](designs/carabiners/Cam%20D.scad) · [STEP](prints/carabiners/cam/Cam%20D%20with%20Gate.step) | Editable model and a faceted two-solid export |

The **77.5 × 50.2 × 5.1 mm** frame matches the length of the previous hook. It is about 10 mm wider than that hook. The frame and gate use 72.94% of their original dimensions.

The [rounded edges](designs/carabiners/source/cam-roundover.scad) follow the spine and bends. A 45° bevel meets the bed. The [I-beam channels](designs/carabiners/source/cam-channels.scad) extend 0.8 mm into each shoulder on both faces. They stop before the catch and pivot seats.

The front recesses are 0.6 mm deep. The back characters are 4.2 mm tall and 0.8 mm deep. The arrows and open gate have 0.84 mm strokes. In OpenSCAD, `depth` controls the front recesses and `back_depth` controls the back recesses.

Bambu Studio sliced all six plates and the single-color STL without supports. The test used a Bambu P1S profile, a 0.4 mm nozzle, 0.20 mm layers, three walls, Arachne and Generic PETG.

1. Print one pair first. Check the plate temperature against your filament and plate settings.
2. Use [Daniel Nilsson’s gate assembly drawing](docs/carabiners/gate-assembly.png). Seat the first post in the curved slot. Swing the gate into the frame. Seat the second post in the round hole.
3. Check that the spring arms move separately and the gate returns to the catch. The gate needs no glue or Pin 6.
4. Hold the gate open. Feed the hooked tip through the stem eye. Slide the eye around the bend. Release the gate. Check that it closes fully.

The earlier CAD check found clearance between the stem, frame and open gate at 6,348 sampled positions. The [assembled clip](docs/carabiners/cam-d.png) uses the closed gate pose from the original Rhino file. The modeled #1 stem clears the frame by 0.30 mm in this pose. Physical fit, spring return and durability still need a test print.

In OpenSCAD, `cam_size` selects the preview color. To resize the pair, change `length_mm`. Export both pieces together. Clear `recessed_shoulders` to remove the channels. Clear `rounded` to restore the original chamfers. Clear `show_emblem` for the wordmark alone, or choose **BlockDiamond** under `front` for the earlier logo. Clear `back_mark` to remove all three back markings.

For a multicolor print, export **Engraved frame** and **Inlay** at the same origin. Import them as one multipart object. Put the **Gate** on a separate plate.

### Full-size clips

![Black BlockDiamond lettering and diamond on the side of a teal frame](docs/carabiners/blockdiamond.png)

Choose **one frame** from either column and print **one [Universal Gate](prints/carabiners/Universal%20Gate.stl)** per frame. The gate is unchanged and comes separately. [View all three frames](docs/carabiners/blockdiamond-frames.png).

| Frame | Two colors, flush black inlay | Single color, 0.6 mm recess |
| --- | --- | --- |
| Standard D | [3MF](prints/carabiners/two-color/BlockDiamond%20-%20Standard%20D.3mf) | [STL](prints/carabiners/engraved/BlockDiamond%20-%20Standard%20D.stl) |
| Rotation Stop | [3MF](prints/carabiners/two-color/BlockDiamond%20-%20Rotation%20Stop.3mf) | [STL](prints/carabiners/engraved/BlockDiamond%20-%20Rotation%20Stop.stl) |
| Tactical Strap | [3MF](prints/carabiners/two-color/BlockDiamond%20-%20Tactical%20Strap.3mf) | [STL](prints/carabiners/engraved/BlockDiamond%20-%20Tactical%20Strap.stl) |

The [Standard D with Gate STEP](prints/carabiners/BlockDiamond%20-%20Standard%20D%20with%20Gate.step) includes one engraved frame and one gate, laid flat side by side in millimetres. You can also open the [frame](designs/carabiners/step/BlockDiamond%20-%20Standard%20D.step) and [gate](designs/carabiners/step/Universal%20Gate.step) separately. These solid conversions preserve the STL facets and have no feature history. Edit the engraving in [BlockDiamond.scad](designs/carabiners/BlockDiamond.scad).

Open the 3MF as a project in Bambu Studio. Slot 1 is the teal frame. Slot 2 prints the black lettering and logo in the last three 0.20 mm layers. For a single filament, use the [engraved version](docs/carabiners/blockdiamond-engraved.png). The recess can also take a paint fill.

The frames and gate passed a test slice with the P1S 0.4 mm nozzle and Generic PETG. Bambu Studio flagged the default 70 °C textured plate temperature for this filament profile. Check your spool and plate settings before slicing. Physical fit and durability remain untested.

### Editing the mark

Open [BlockDiamond.scad](designs/carabiners/BlockDiamond.scad). Select the frame, edit `label`, toggle `show_diamond` or adjust `depth`. The default word follows the spine. Custom text uses a straight baseline, so check the margins. Choose **Blank frame** to remove both marks.

F5 previews the black fill. F6 renders the selected output. For a new two-color job, export **Engraved frame** and **Inlay** separately without moving either. Import the pair together as one multipart object, then assign the inlay to black. The inlay is co-printed in place.

### Original files and attribution

The [original archive](references/carabiners/Thingiverse%205334642.zip) includes the Rhino model, STLs and illustrations by Daniel Nilsson (Nleinad), [Thingiverse 5334642](https://archive.org/details/thingiverse-5334642). The remix uses the same [CC BY-NC-SA 4.0 license](https://creativecommons.org/licenses/by-nc-sa/4.0/). The three [blank meshes](designs/carabiners/source/) have the original text pockets filled and the top faces retriangulated. The strap mesh also had degenerate triangles repaired. New lettering is on the long side of each frame, leaving the top of the strap version clear.

The [original mixed-plate G-code](prints/carabiners/pre-sliced/SUlClDE-MixPrint_0,4mm_PET-G_%5B19h%5D.gcode) still prints the [old markings](docs/carabiners/overview.png). It was sliced for an Ender 3 Pro. Use the files above for BlockDiamond. The [Finder shortcut](designs/carabiners/Original%20files%20on%20Printables.webloc) opens the [original Printables listing](https://www.printables.com/model/267210-the-suicide-carabiner/files).

| Part | Original STL on Printables | Copies on the downloaded plate |
| --- | --- | --- |
| Standard D | `SUlClDE_Standard_Frame.stl` | 3 |
| Rotation stop | `SUlClDE_RotationStop_Frame.stl` | 3 |
| Tactical strap | `SUlClDE_TacticalStrap_Frame.stl` | 1 |
| Shared gate | `SUlClDE_Universal_Gate.stl` | 7 |

## Cam dimensions

| Size | Lobe span, squeezed to open | Trigger travel | Link length between pins |
| --- | --- | --- | --- |
| #1 | 38.8–52.1 mm | 21.9 mm | 57.5 mm |
| #2 | 46.0–64.9 mm | 27.1 mm | 68.3 mm |
| #3 | 57.2–84.5 mm | 35.0 mm | 65.0 mm |

The table gives modeled dimensions. The targets for #1 and #2 use the full-open dimensions of the [Black Diamond Camalot C4](https://s3.us-west-2.amazonaws.com/catsy.865/13747_G_Camalot_C4-ULC4_IS-WEB.pdf). The size numbers are model names. The original [Friend project](references/cams/Friend.3mf) supplies the #3 head and lists 84 mm as its maximum. Lobe span measures the distance across the opposing lobes. The trigger housing is 42.4 mm wide on every size. These are toy models.

## Installing the Alpine trigger housing

![Black housing showing both fins, then the same housing with the orange guide and white pivots. Stem and links omitted for clarity.](docs/cams/alpine-trigger.png)

The [black housing](prints/cams/replacements/Trigger%20housing.stl) is one piece. It slides on the stem and holds the orange [Pin 3](prints/cams/replacements/Pin%203.stl) and both white [Pin 5 pivots](prints/cams/replacements/Pin%205.stl). Each link sits between two matching 4.8 mm fins. The view above omits the stem and links so the openings are visible.

1. Slide the housing over the **bare axle end** of the stem before installing the lobes. Point the rounded fins toward the head. The larger thumb eye cannot pass through the housing.
2. Dry-fit the orange guide in the long slot. Put each lower link eye between its two fins and dry-fit the white pivots. Check the full stroke before gluing any caps.
3. For an upgrade, replace the old housing and both stepped pivots together. A glued cam may also need replacement axle hardware or a new Pin 3 if those joints cannot be disassembled intact.

The [housing design](designs/cams/source/trigger-housing.scad) keeps the 16.4 × 10.4 mm stem opening. The horizontal holes are 8.2 × 8.3 mm for the guide and 6.2 × 6.3 mm for the pivots. The extra 0.10 mm of height compensates for layer rounding at 0.20 mm.

## Installing Pin 3

Pin 3 passes through the sliding sleeve and the long slot in the stem. One continuous shaft replaces the two loose buttons. Each end has an 11 mm flange that cannot pass through the nominal 8.2 mm sleeve bore. The joint sits inside the outer button, clear of the slot.

For just the grip change, print the [Pin 3 replacement pair](prints/cams/replacements/Pin%203.stl) upright as supplied. The shaft and button fit all three sizes. Each complete kit and each common set already includes one pair.

Each spool has a 9 mm waist, a 10.5 mm outer lip and two integral rings, 1 mm wide and 0.2 mm high. For a contrasting finish, skim the ring crests with a nearly dry fine brush while turning the loose part. Let the paint cure before assembly. Leave the flange seats, shaft, peg and socket bare.

1. Remove both old Pin 3 halves. Align the sleeve holes with the **long** stem slot. Insert the shaft peg-first all the way through both sleeve walls.
2. Dry-fit the button until its face rests against the end of the 8 mm shaft. The distance between the flanges is 16.8 mm for the 16.4 mm sleeve. Check for a little side play and smooth motion through the full trigger stroke. If it binds, check the fit before gluing.
3. Remove the button. Put a small dab of adhesive inside its blind socket and press it back onto the peg. Keep the flange faces, shaft, sleeve and stem free of glue. Let the adhesive cure before using the trigger. Once bonded, the shaft captures the sleeve on the stem.

The [shared Pin 3 design](designs/cams/source/pin-3.scad) keeps the original 40 mm grip span. Its 4 mm peg enters a 4.2 mm socket with 0.6 mm of room at the bottom. The nominal radial clearance is 0.1 mm at both the peg and the guide shaft. Print tolerances can use up that clearance.

## Installing Pin 5

The [Pin 5 replacement STL](prints/cams/replacements/Pin%205.stl) contains **two full-width pins and two caps** for one Alpine housing. Print all four flange down. The new 6 mm shafts will not fit the smaller holes in the earlier single-sided housing.

1. Align the link eye with both fins. Pass the shaft through the rear fin, the link and the front fin.
2. Press the cap peg into the socket until the cap rests against the **end of the pin**. Check that the link pivots freely. The 6.8 mm gap leaves 0.8 mm total play for the 6 mm link. The 16.8 mm shaft leaves 0.4 mm total play across the housing.
3. After dry-fitting both sides and checking travel, remove each cap, apply a small dab of glue inside its blind socket and reseat the cap. Keep the link, fins and outside of the shaft dry.

![Pin 5 running through the rear fin, link and front fin with the cap ready to insert](docs/cams/pin-5-joint.png)

Edit [pin-5.scad](designs/cams/source/pin-5.scad) to change the cap fit for all sizes. The 3.0 mm peg enters a 3.2 mm socket, giving 0.2 mm of clearance across the diameter. The 3.8 mm peg leaves 0.4 mm at the bottom of the 4.2 mm socket.

## Swapping heads

All three sizes share the same stem geometry, sleeve and pins. Each head has four lobes and two matching links. Keep those six parts together. Each stem carries its own engraved size.

1. Fit the four lobes and both links using the [original assembly views](docs/cams/reference-assembly.png) for the lobe order. Turn the small elastic hooks inward near the slider. On #1 and #2, both shoulders also face the stem. Keep the long slot clear.
2. Dry-fit the Pin 5 joints. Check the stops in the table below. On #1 the small shoulder sits right beside the lobe pin. On #2 the larger shoulder sits partway along the link.
3. Once the trigger moves freely between both stops, glue the Pin 5 caps as described above. Replace the Pin 5 hardware when changing links if the caps are glued.

| Size | Trigger released | Fully squeezed |
| --- | --- | --- |
| #1 | Guide at the axle end of the slot | Both shoulders meet the stem. About 13 mm of slot travel remains unused. |
| #2 | Both shoulders meet the stem | Guide at the thumb end of the slot |
| #3 | Guide at the axle end of the slot | Guide at the thumb end of the slot |

![Link shoulders in contact at full squeeze on #1 and release on #2, with all three links shown to scale](docs/cams/trigger-links.png)

On older builds, remove any loose slot filler and replace the links as a pair. The old housing uses stepped pivots. If switching to the Alpine housing, replace both pivots with the full-width Pin 5 set.

## Mildcountry markings and paint

All three stems use the [hand-drawn artwork](designs/cams/source/artwork.scad). The letters keep their two weights. The updated D–C gap is 1.05 mm, and the R–Y outlines come within 0.67 mm. The two bars sit lower in the original ring, with 1.10 mm of space above them and 0.90 mm between them. The [earlier paint preview](docs/cams/mildcountry-paint.png) shows white paint in the recessed lettering and orange-red paint on the raised emblem and grip rings. Each piece uses one filament.

The full-size MILDCOUNTRY mark clears the released housing by 10.2 mm on #1 and #3 and 2.3 mm on #2. The slider still covers part of the word as you squeeze it. The raised emblem sits 2 mm closer to the thumb eye, with at least 2.18 mm clearance at full squeeze. The back number sits directly opposite it.

![Optional painted finish on the revised #1, showing a red head with silver rims, black grips, white letters and a red back numeral](docs/cams/cam-1-finish.png)

For a finish inspired by the [Wild Country Friend](https://www.wildcountry.com/en-us/friend-40-0000003005), leave the red lobe faces exposed, dry-brush the curved edges silver, use dark grips and paint the number red. Keep paint out of the bores, sockets and sliding joints. The illustration shows optional colors on the printed parts. The toy retains its single axle.

1. Practice on the optional [marking sample STL](prints/cams/samples/Marking%20sample.stl). It reproduces the vertical engraving, raised emblem and recessed 1 at full size. Use the same filament, layer height and orientation as the stem. To rebuild it, render and export [Marking sample.scad](designs/cams/Marking%20sample.scad) separately.
2. Clean and dry the loose stem. For the recessed letters and number, put a drop of opaque water-based acrylic on a palette. Use a fine brush or toothpick to paint the floors of the grooves. Lift fresh excess with a barely damp, lint-free cloth wrapped tightly over a flat plastic card. Keep paint below the sliding surface.
3. For the raised emblem, unload a small flat brush on scrap until it leaves only a thin film. Skim the top of the ring and bars. Let the first pass dry before repeating. Keep paint and any clear finish off the sleeve track, guide slot and pin holes. Let the paint cure per its instructions before reassembly.

For marker preparation and optional protection, see [POSCA on plastic](https://www.posca.com/en/support/plastique/). Test the finish on the sample because adhesion and wicking along layer lines depend on the print.

## Edit and export cams

Open the desired `.scad` file. Its `size_label` controls the underside text independently of the head geometry. The **View and export** selector offers **Common parts** and **Unique parts** alongside the complete kit, stem, head kit, **Lobes only**, trigger links, **Trigger housing**, **Pin 3 set** and **Pin 5 set**. **Head kit only** exports the four lobes and two links. Common lettering, recess depths and emblem height are in [designs/cams/source/cam.scad](designs/cams/source/cam.scad). The underside numeral uses an 8 mm bold font recessed 1.20 mm, the side lettering 0.50 mm, and the top emblem is raised 0.40 mm.

The widths and linkage calculations are in [linkage.scad](designs/cams/source/linkage.scad). All three sizes use [lobes.scad](designs/cams/source/lobes.scad) to cut the same groove size into a scaled [smooth profile](designs/cams/source/lobe-profile.scad). The 8.2 mm axle bore, 6.2 mm trigger-pin socket and 6.5 mm overall lobe thickness stay constant. See [cam dimensions](#cam-dimensions) for the resulting spans. Edit the rounded cross sections in [stem.scad](designs/cams/source/stem.scad).

Run `python3 export.py` from the project root to rebuild all three cams, or `python3 export.py 2` for Cam #2. Each run updates the selected complete kits, single-cam black plates, unique sets, replacement lobes, stems and links, plus the common set, trigger housing and Pin 3 and Pin 5 sets in [prints/cams](prints/cams/). Only a build of all three sizes regenerates the five combined color plates with [alpine.py](alpine.py). Run the full export after any change you want on those plates. Set `OPENSCAD` to the executable path if OpenSCAD is installed elsewhere.

The centered stem comes from RoLeJo’s `references/cams/Friend.3mf`. The original layout, stock hardware, and lettering outlines come from the [original FriendEdited STL](references/cams/FriendEdited.stl).
