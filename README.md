# Toy cams and carabiners

| Folder | Contents |
| --- | --- |
| [designs](designs/) | Editable [cams](designs/cams/) and [BlockDiamond clips](designs/carabiners/BlockDiamond.scad) with their source meshes |
| [prints](prints/) | [Cam STLs](prints/cams/) and [clip STLs and 3MF projects](prints/carabiners/) |
| [references](references/) | [Original cam files](references/cams/), [carabiner source archive](references/carabiners/) and [Gear Stik organizer](references/gear-organizer/) |
| [docs](docs/) | [Cam assembly diagrams](docs/cams/) and [carabiner renders](docs/carabiners/blockdiamond-frames.png) |

The [BD Number 2 reference ZIP](references/cams/BD%20Number%202%20Cam%20-%20859393.zip) uses Git LFS. If your clone contains a small pointer file, install Git LFS and run `git lfs pull` from the project folder. The designs and print files work without this archive.

## Printing a cam

For one toy, use the **complete kit** for your size, or combine **one [Common.stl](prints/cams/split/Common.stl)** with **one matching unique STL**. Both routes give the same 18 pieces. For three complete toys, print the common set three times and each unique set once.

| Set | Pieces per cam |
| --- | --- |
| Common · 11 | Sleeve, one each of Pins 1, 2, 4 and 7, one Pin 3 shaft and its button, two Pin 5 pivots and their two caps |
| Unique · 7 | Four lobes, two matching trigger links and the stem engraved with the size |

The cam ends at the original stem eye. The hook, latch and hinge pin (Pin 6) shown in the old reference images are omitted. For an optional clip, print one [Cam D with its matching gate](#cam-d-for-toy-cams) separately.

The stem fits all three sizes. Its engraved number determines which file includes it. The print layouts preserve the original part positions. Import at 100% scale in millimetres. In Bambu Studio, use **Split → To Objects** and **Arrange** to fit the pieces on the plate.

| Size | Edit | Complete kit | Unique set | Replacement links |
| --- | --- | --- | --- | --- |
| #1 | [OpenSCAD](designs/cams/Cam%20%231.scad) | [18 pieces](prints/cams/complete/Cam%20%231.stl) | [7 pieces](prints/cams/split/Cam%20%231%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%231%20links.stl) |
| #2 | [OpenSCAD](designs/cams/Cam%20%232.scad) | [18 pieces](prints/cams/complete/Cam%20%232.stl) | [7 pieces](prints/cams/split/Cam%20%232%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%232%20links.stl) |
| #3 | [OpenSCAD](designs/cams/Cam%20%233.scad) | [18 pieces](prints/cams/complete/Cam%20%233.stl) | [7 pieces](prints/cams/split/Cam%20%233%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%233%20links.stl) |

## BlockDiamond carabiners

**Accessory clips for light gear only. Never use these for climbing, fall protection or supporting a person.** The name and diamond mark are a joke. These clips have no load rating.

### Cam D for toy cams

One **Cam D** fits the modeled 16 mm eye on all three sizes. Print the pair at **100%** with both parts flat as supplied. The full-size Universal Gate is too large for this frame.

![Front and back of the same Cam D showing the circular emblem to the left of MILDCOUNTRY and 2.2N with a double-headed arrow on the back](docs/carabiners/cam-d-sides.png)

Print with **MILDCOUNTRY** facing up. The 3.8 mm [cam emblem](designs/cams/source/artwork.scad) sits 1.5 mm to the left of the M. Its two bars are 0.45 mm thick for a 0.4 mm nozzle. Turn the clip over with the spine still at the top to read **2.2N ↔**. This is a decorative toy marking. The clip has no load rating. [View the clip on the stem](docs/carabiners/cam-d.png).

| File | Contents |
| --- | --- |
| [Single-color STL](prints/carabiners/cam/Cam%20D%20with%20Gate.stl) | Frame engraved on both faces and matching gate side by side |
| [Two-color Bambu project](prints/carabiners/cam/Cam%20D%20with%20Gate.3mf) | Teal frame and gate in slot 1, flush black inlays on both faces in slot 2 |
| [Frame](prints/carabiners/cam/Cam%20D%20frame.stl) or [gate](prints/carabiners/cam/Cam%20D%20gate.stl) | Individual replacement STLs |
| [OpenSCAD](designs/carabiners/Cam%20D.scad) · [STEP](prints/carabiners/cam/Cam%20D%20with%20Gate.step) | Editable model and a faceted two-solid export |

The **77.5 × 50.2 × 5.1 mm** frame matches the length of the previous hook. It keeps the Standard D proportions, so it is about 10 mm wider than that hook. The frame and gate both use 72.94% of their original dimensions. The [rounded edges](designs/carabiners/source/cam-roundover.scad) follow the spine and bends, leaving the catch and pivot seats intact. A 45° bevel meets the bed. The lettering sits on the flat face in a 0.6 mm recess.

1. Print one pair first. Both versions sliced without supports on a Bambu P1S with a 0.4 mm nozzle, 0.20 mm layers and Generic PETG. The 3MF uses three walls and Arachne. Bambu Studio flagged the stock 70 °C textured plate setting. Check it against your spool and plate before printing.
2. Follow [Daniel Nilsson’s gate assembly drawing](docs/carabiners/gate-assembly.png). Seat the first post in the curved slot, swing the gate into the frame and seat the second post in the round hole. Check that the spring arms move separately and the gate returns to the catch. No glue or Pin 6 is needed.
3. Hold the gate open. Feed the hooked tip through the stem eye, slide the eye around the bend and release the gate. Check that it closes fully.

The CAD check used the open and closed gate poses from the original Rhino file. The stem cleared the frame and open gate through 6,348 sampled positions and cleared the closed gate at the bend. The image shows the closed reference pose. Physical fit, spring return and durability still need a test print.

To resize the pair, change `length_mm` in OpenSCAD and export both pieces together. Turn off `show_emblem` for the wordmark alone, or choose **BlockDiamond** under `front` for the earlier logo. Clear `back_mark` for a plain underside or turn off `rounded` to compare the original chamfers. For two colors, export **Engraved frame** and **Inlay** at the same origin. The inlay contains both faces. Add the **Gate** as a separate object.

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

| Size | Fully open lobe span | Trigger travel | Link length between pins |
| --- | --- | --- | --- |
| #1 | 52.1 mm | 21.9 mm | 70.6 mm |
| #2 | 64.9 mm | 27.1 mm | 68.3 mm |
| #3 | 84.5 mm | 35.0 mm | 65.0 mm |

The table gives modeled dimensions. The targets for #1 and #2 use the full-open dimensions of the [Black Diamond Camalot C4](https://s3.us-west-2.amazonaws.com/catsy.865/13747_G_Camalot_C4-ULC4_IS-WEB.pdf). The size numbers are model names. The original [Friend project](references/cams/Friend.3mf) supplies the #3 head and lists 84 mm as its maximum. Each lobe span is the distance across the opposing lobes at the open stop. These are toy models.

## Installing Pin 3

Pin 3 passes through the sliding sleeve and the long slot in the stem. One continuous shaft replaces the two loose buttons. Each end has an 11 mm flange that cannot pass through the nominal 8.2 mm sleeve bore. The joint sits inside the outer button, clear of the slot.

For an existing cam, print just the [Pin 3 replacement pair](prints/cams/replacements/Pin%203.stl) upright as supplied. The shaft and button fit all three sizes. Each complete kit and each common set already includes one pair.

1. Remove both old Pin 3 halves. Align the sleeve holes with the **long** stem slot. Insert the shaft peg-first all the way through both sleeve walls.
2. Dry-fit the button until its face rests against the end of the 8 mm shaft. The distance between the flanges is 16.8 mm for the 16.4 mm sleeve. Check for a little side play and smooth motion through the full trigger stroke. If it binds, check the fit before gluing.
3. Remove the button. Put a small dab of adhesive inside its blind socket and press it back onto the peg. Keep the flange faces, shaft, sleeve and stem free of glue. Let the adhesive cure before using the trigger. Once bonded, the shaft captures the sleeve on the stem.

The [shared Pin 3 design](designs/cams/source/pin-3.scad) keeps the original 40 mm grip span. Its 4 mm peg enters a 4.2 mm socket with 0.6 mm of room at the bottom. The nominal radial clearance is 0.1 mm at both the peg and the guide shaft. Print tolerances can use up that clearance.

## Installing Pin 5

Each trigger link pivots on a two-piece Pin 5 where it meets the sleeve. The [Pin 5 replacement STL](prints/cams/replacements/Pin%205.stl) contains **two stepped pins and two caps**, enough to retrofit one existing toy. All four pieces sit flange-down for printing. Each full cam STL already includes them.

1. Remove the old Pin 5 from each side. Line up the link eye with its sleeve ear and insert the new pin from the link side. Its wider shaft runs in the link and its narrow tip passes through the ear.
2. Dry-fit the cap from the sleeve side. Press its peg into the socket until the cap rests against the **end of the pin**. Swing the link to check that it moves freely. The pin's shoulder gives the link 0.8 mm of axial play, and its tip gives the sleeve ear another 0.3 mm.
3. Pull the cap out, place a small dab of glue inside the blind socket, then seat the cap again. Keep the link, sleeve ear and outside of the shaft dry. Repeat on the other side.

![Cross-section showing the trigger link, sleeve ear and glue-in Pin 5 cap](docs/cams/pin-5-joint.png)

Edit [designs/cams/source/pin-5.scad](designs/cams/source/pin-5.scad) to change the fit for all sizes. The cap's 3.0 mm peg enters a 3.2 mm socket, giving 0.2 mm of clearance across the diameter. The 3.8 mm peg leaves 0.4 mm at the bottom of the 4.2 mm socket. The step diameters match the original link and sleeve holes.

## Swapping heads

All three sizes share the same stem geometry, sleeve and pins. Each head has four lobes and two matching links. Keep those six parts together. Each stem carries its own engraved size.

1. Fit the four lobes and both links as shown in the [original assembly views](docs/cams/reference-assembly.png). On #1 and #2, turn the links so the shoulders face inward toward the flat sides of the stem. Leave the long stem slot clear.
2. Dry-fit the Pin 5 joints. Release the trigger and check that the two shoulders meet the stem as the lobes reach full opening. Squeeze the trigger and check that both shoulders swing clear and the guide pin reaches the end of the slot nearest the stem eye. The #3 uses its original straight links and both ends of the slot.
3. After checking the motion, glue the Pin 5 caps as described above. To reuse a stem and its captive sleeve, replace the Pin 5 hardware when changing links. To keep the links permanently attached, keep the corresponding stem, sleeve and links together.

To upgrade an earlier #1 or #2, remove the old slot filler and replace both short links with the longer pair for that size. Keep the existing stem, sleeve and lobes. The [replacement folder](prints/cams/replacements/) contains the pairs as separate STLs.

![Three assembled cams with close-ups of the new shoulder touching and clearing the stem](docs/cams/trigger-links.png)

## Mildcountry markings and paint

All three stems use the [hand-drawn artwork](designs/cams/source/artwork.scad). The letters keep their two weights. The updated D–C gap is 1.05 mm, and the R–Y outlines come within 0.67 mm. The two bars sit lower in the original ring, with 1.10 mm of space above them and 0.90 mm between them. The [paint preview](docs/cams/mildcountry-paint.png) shows a charcoal stem with white lettering and an orange-red emblem. The STLs use a single filament.

The [placement study](docs/cams/mildcountry-placement.png) compares the current stems with a proposed layout. Only the **Current** rows are in the print files. The #1 sleeve hides about 2.9 mm of the M when open. At full squeeze, the sleeve edge stops about 0.18 mm short of the raised emblem on all three sizes in CAD. Dry-fit and check the full travel before painting.

1. Practice on the optional [marking sample STL](prints/cams/samples/Marking%20sample.stl). It reproduces the vertical engraving and raised top at full size. Use the same filament, layer height and orientation as the stem. To rebuild it, render and export [Marking sample.scad](designs/cams/Marking%20sample.scad) separately.
2. Clean and dry the loose stem. For the recessed letters and number, put a drop of opaque water-based acrylic on a palette. Use a fine brush or toothpick to paint the floors of the grooves. Lift fresh excess with a barely damp, lint-free cloth wrapped tightly over a flat plastic card. Keep paint below the sliding surface.
3. For the raised emblem, unload a small flat brush on scrap until it leaves only a thin film. Skim the top of the ring and bars. Let the first pass dry before repeating. Keep paint and any clear finish off the sleeve track, guide slot and pin holes. Let the paint cure per its instructions before reassembly.

For marker preparation and optional protection, see [POSCA on plastic](https://www.posca.com/en/support/plastique/). Test the finish on the sample because adhesion and wicking along layer lines depend on the print.

## Edit and export cams

Open the desired `.scad` file. Its `size_label` controls the underside text independently of the head geometry. The **View and export** selector offers **Common parts** and **Unique parts** alongside the complete kit, stem, head kit, trigger links, **Pin 3 set** and **Pin 5 set**. **Head kit only** exports just the four lobes and two links. Common lettering, recess depths and emblem height are in [designs/cams/source/cam.scad](designs/cams/source/cam.scad). The underside numeral is recessed 0.40 mm, the side lettering 0.50 mm, and the top emblem is raised 0.40 mm.

The physical widths for #1 and #2 and the linkage calculations are in [designs/cams/source/linkage.scad](designs/cams/source/linkage.scad). These two designs retain the stock 8.2 mm axle bore, 6.2 mm trigger-pin socket and 6.5 mm thickness of each lobe including its axle collar. A motion check through the designed travel gives lobe spans of 36.2–52.1 mm for #1 and 43.9–64.9 mm for #2. The #3 uses the original lobe meshes.

Run `python3 export.py` from the project root to rebuild all three cams, or `python3 export.py 2` for Cam #2. Each run updates the selected complete kits, unique sets and replacement links, plus the common set and both Pin 3 and Pin 5 replacement sets in [prints/cams](prints/cams/). After editing shared hardware, rebuild all three kits. Set `OPENSCAD` to the executable path if OpenSCAD is installed elsewhere.

The centered stem comes from RoLeJo’s `references/cams/Friend.3mf`. The original layout, stock hardware, and lettering outlines come from the [original FriendEdited STL](references/cams/FriendEdited.stl).
