# MildCountry Legacy

**Warning. Never use a toy cam for climbing, fall protection or load support.**

These original single-axle kits use rigid trigger links and a stem eye for the [Cam D](../../carabiners/CamD/README.md).
For the twin-axle models with a thumb loop, see [MildCountry V2](../MildcountryV2/README.md).

Choose the [five Alpine plates](#alpine-set) for a set of three toys.
For one size, use the [single-cam kits](#single-cam).

[Print files](prints/) · [Plate map](docs/alpine-plates.pdf) · [Assembly](#installing-the-alpine-trigger-housing) · [Source files](src/) · [Renders](renders/)

## Printing a cam

### Alpine set

![Alpine set with black stems and trigger housings, orange grips, white pivots and red, orange and blue heads](renders/alpine.png)

For all three toys, print each of the five numbered [Alpine plates](prints/alpine/) once. Open one STL at a time at **100% in millimetres**. Keep the supplied layout and orientation. Each of the 54 parts prints in one filament. The [plate map](docs/alpine-plates.pdf) shows which parts go together.

| Plate | Parts | What to keep together |
| --- | ---: | --- |
| [01 Black](prints/alpine/01%20Black.stl) | 12 | Three groups from left to right, #1 through #3. Each has a stem, its pair of links and a housing. |
| [02 White](prints/alpine/02%20White.stl) | 24 | One row of eight pins and caps per cam |
| [03 Orange](prints/alpine/03%20Orange.stl) | 10 | Three Pin 3 shaft and button pairs, plus the four #2 lobes |
| [04 Red](prints/alpine/04%20Red.stl) | 4 | All four #1 lobes |
| [05 Blue](prints/alpine/05%20Blue.stl) | 4 | All four #3 lobes |

For just the **four black parts of one cam**, choose [#1](prints/alpine/single/Cam%20%231%20black.stl), [#2](prints/alpine/single/Cam%20%232%20black.stl) or [#3](prints/alpine/single/Cam%20%233%20black.stl). Each file has one engraved stem, two matching trigger links and one housing with paired fins. Skip these files if you printed 01 Black.

### Single cam

For one toy, use the **complete kit** for your size, or combine **one [Common.stl](prints/split/Common.stl)** with **one matching unique STL**. Both routes give the same 18 pieces. For three complete toys, print the common set three times and each unique set once.

| Set | Pieces per cam |
| --- | --- |
| Common · 11 | Sleeve, one each of Pins 1, 2, 4 and 7, one Pin 3 shaft and its button, two Pin 5 pivots and their two caps |
| Unique · 7 | Four lobes, two matching trigger links and the stem engraved with the size |

The cam ends at the original stem eye. The hook, latch and hinge pin (Pin 6) shown in the old reference images are omitted. For an optional clip, print one [Cam D with its matching gate](../../carabiners/CamD/README.md) separately.

The stem fits all three sizes. Its engraved number determines which file includes it. The complete and split STLs preserve the original part positions. For these files, import at 100% scale in millimetres. In Bambu Studio, use **Split → To Objects** and **Arrange** to fit the pieces on the plate. Keep the supplied print orientations.

| Size | Edit | Complete kit | Unique set | Replacement links |
| --- | --- | --- | --- | --- |
| #1 | [OpenSCAD](src/Cam%20%231.scad) | [18 pieces](prints/complete/Cam%20%231.stl) | [7 pieces](prints/split/Cam%20%231%20unique.stl) | [Pair](prints/replacements/Cam%20%231%20links.stl) |
| #2 | [OpenSCAD](src/Cam%20%232.scad) | [18 pieces](prints/complete/Cam%20%232.stl) | [7 pieces](prints/split/Cam%20%232%20unique.stl) | [Pair](prints/replacements/Cam%20%232%20links.stl) |
| #3 | [OpenSCAD](src/Cam%20%233.scad) | [18 pieces](prints/complete/Cam%20%233.stl) | [7 pieces](prints/split/Cam%20%233%20unique.stl) | [Pair](prints/replacements/Cam%20%233%20links.stl) |

### Upgrading a printed cam

![Cam 1 before and after, showing the continuous rim, the new released position and the enlarged numeral](renders/mildcountry-placement.png)

**For #1, replace just [both links](prints/replacements/Cam%20%231%20links.stl) to uncover MILDCOUNTRY.** The slider returns 13.1 mm farther toward the head. The original Alpine stem, lobes, housing and pins still fit. Check the [stop orientation](#swapping-heads) before gluing. Glued joints may need new pins and caps.

For all three changes on #1, print [04 Red](prints/alpine/04%20Red.stl) and [#1 black](prints/alpine/single/Cam%20%231%20black.stl). The black plate includes a spare housing. In Bambu Studio, use **Split → To Objects** and remove that housing if reusing yours. Keep all four lobes of a size together. Mixing old and new profiles gives uneven contact.

For individual replacements, use the files below. Print the stem and lobes flat and both halves of [Pin 3](prints/replacements/Pin%203.stl) upright as supplied. Each part prints in one filament. These are toys only. Never use them for climbing or to support weight.

| Size | Four matching lobes | Grooves per lobe | Engraved stem |
| --- | --- | ---: | --- |
| #1 | [Lobes](prints/replacements/Cam%20%231%20lobes.stl) | 16 | [Stem](prints/replacements/Cam%20%231%20stem.stl) |
| #2 | [Lobes](prints/replacements/Cam%20%232%20lobes.stl) | 20 | [Stem](prints/replacements/Cam%20%232%20stem.stl) |
| #3 | [Lobes](prints/replacements/Cam%20%233%20lobes.stl) | 26 | [Stem](prints/replacements/Cam%20%233%20stem.stl) |

The existing links fit the new housing. Use the [matching full-width Pin 5 set](prints/replacements/Pin%205.stl) with this housing. The earlier stepped pins are too short to reach both fins.

The round-bottom grooves are about 1.66 mm wide and 0.70 mm deep. The #1 and #2 rims rise smoothly over the link eyes so the grooves continue past the pin sockets. This increases the fully squeezed lobe spans by 2.6 mm and 2.1 mm respectively. The open spans and all pin locations stay the same.

All three sizes passed a CAD motion check at 2,001 positions each. The five Alpine plates and three single-cam black plates sliced without supports in Bambu Studio using a P1S, 0.4 mm nozzle, 0.20 mm Standard profile and Generic PETG. Check the actual stack for side play and free movement before gluing. The revised parts have not been physically tested.

## Cam dimensions

| Size | Lobe span, squeezed to open | Trigger travel | Link length between pins |
| --- | --- | --- | --- |
| #1 | 38.8–52.1 mm | 21.9 mm | 57.5 mm |
| #2 | 46.0–64.9 mm | 27.1 mm | 68.3 mm |
| #3 | 57.2–84.5 mm | 35.0 mm | 65.0 mm |

The table gives modeled dimensions. The targets for #1 and #2 use the full-open dimensions of the [Black Diamond Camalot C4](https://s3.us-west-2.amazonaws.com/catsy.865/13747_G_Camalot_C4-ULC4_IS-WEB.pdf). The size numbers are model names. The original [Friend project](../../references/cams/Friend.3mf) supplies the #3 head and lists 84 mm as its maximum. Lobe span measures the distance across the opposing lobes. The trigger housing is 42.4 mm wide on every size. These are toy models.

## Installing the Alpine trigger housing

![Black housing showing both fins, then the same housing with the orange guide and white pivots. Stem and links omitted for clarity.](renders/alpine-trigger.png)

The [black housing](prints/replacements/Trigger%20housing.stl) is one piece. It slides on the stem and holds the orange [Pin 3](prints/replacements/Pin%203.stl) and both white [Pin 5 pivots](prints/replacements/Pin%205.stl). Each link sits between two matching 4.8 mm fins. The view above omits the stem and links so the openings are visible.

1. Slide the housing over the **bare axle end** of the stem before installing the lobes. Point the rounded fins toward the head. The larger thumb eye cannot pass through the housing.
2. Dry-fit the orange guide in the long slot. Put each lower link eye between its two fins and dry-fit the white pivots. Check the full stroke before gluing any caps.
3. For an upgrade, replace the old housing and both stepped pivots together. A glued cam may also need replacement axle hardware or a new Pin 3 if those joints cannot be disassembled intact.

The [housing design](src/source/trigger-housing.scad) keeps the 16.4 × 10.4 mm stem opening. The horizontal holes are 8.2 × 8.3 mm for the guide and 6.2 × 6.3 mm for the pivots. The extra 0.10 mm of height compensates for layer rounding at 0.20 mm.

## Installing Pin 3

Pin 3 passes through the sliding sleeve and the long slot in the stem. One continuous shaft replaces the two loose buttons. Each end has an 11 mm flange that cannot pass through the nominal 8.2 mm sleeve bore. The joint sits inside the outer button, clear of the slot.

For just the grip change, print the [Pin 3 replacement pair](prints/replacements/Pin%203.stl) upright as supplied. The shaft and button fit all three sizes. Each complete kit and each common set already includes one pair.

Each spool has a 9 mm waist, a 10.5 mm outer lip and two integral rings, 1 mm wide and 0.2 mm high. For a contrasting finish, skim the ring crests with a nearly dry fine brush while turning the loose part. Let the paint cure before assembly. Leave the flange seats, shaft, peg and socket bare.

1. Remove both old Pin 3 halves. Align the sleeve holes with the **long** stem slot. Insert the shaft peg-first all the way through both sleeve walls.
2. Dry-fit the button until its face rests against the end of the 8 mm shaft. The distance between the flanges is 16.8 mm for the 16.4 mm sleeve. Check for a little side play and smooth motion through the full trigger stroke. If it binds, check the fit before gluing.
3. Remove the button. Put a small dab of adhesive inside its blind socket and press it back onto the peg. Keep the flange faces, shaft, sleeve and stem free of glue. Let the adhesive cure before using the trigger. Once bonded, the shaft captures the sleeve on the stem.

The [shared Pin 3 design](src/source/pin-3.scad) keeps the original 40 mm grip span. Its 4 mm peg enters a 4.2 mm socket with 0.6 mm of room at the bottom. The nominal radial clearance is 0.1 mm at both the peg and the guide shaft. Print tolerances can use up that clearance.

## Installing Pin 5

The [Pin 5 replacement STL](prints/replacements/Pin%205.stl) contains **two full-width pins and two caps** for one Alpine housing. Print all four flange down. The new 6 mm shafts will not fit the smaller holes in the earlier single-sided housing.

1. Align the link eye with both fins. Pass the shaft through the rear fin, the link and the front fin.
2. Press the cap peg into the socket until the cap rests against the **end of the pin**. Check that the link pivots freely. The 6.8 mm gap leaves 0.8 mm total play for the 6 mm link. The 16.8 mm shaft leaves 0.4 mm total play across the housing.
3. Check the fit and travel on both sides. Remove each cap. Put a small dab of glue inside its blind socket. Put the cap back on the pin. Keep the link, fins and outside of the shaft dry.

![Pin 5 running through the rear fin, link and front fin with the cap ready to insert](renders/pin-5-joint.png)

Edit [pin-5.scad](src/source/pin-5.scad) to change the cap fit for all sizes. The 3.0 mm peg enters a 3.2 mm socket, giving 0.2 mm of clearance across the diameter. The 3.8 mm peg leaves 0.4 mm at the bottom of the 4.2 mm socket.

## Swapping heads

All three sizes share the same stem geometry, sleeve and pins. Each head has four lobes and two matching links. Keep those six parts together. Each stem carries its own engraved size.

1. Fit the four lobes and both links using the [original assembly views](renders/reference-assembly.png) for the lobe order. Turn the small elastic hooks inward near the slider. On #1 and #2, both shoulders also face the stem. Keep the long slot clear.
2. Dry-fit the Pin 5 joints. Check the stops in the table below. On #1 the small shoulder sits right beside the lobe pin. On #2 the larger shoulder sits partway along the link.
3. Once the trigger moves freely between both stops, glue the Pin 5 caps as described above. Replace the Pin 5 hardware when changing links if the caps are glued.

| Size | Trigger released | Fully squeezed |
| --- | --- | --- |
| #1 | Guide at the axle end of the slot | Both shoulders meet the stem. About 13 mm of slot travel remains unused. |
| #2 | Both shoulders meet the stem | Guide at the thumb end of the slot |
| #3 | Guide at the axle end of the slot | Guide at the thumb end of the slot |

![Link shoulders in contact at full squeeze on #1 and release on #2, with all three links shown to scale](renders/trigger-links.png)

On older builds, remove any loose slot filler and replace the links as a pair. The old housing uses stepped pivots. If switching to the Alpine housing, replace both pivots with the full-width Pin 5 set.

## Mildcountry markings and paint

All three stems use the [hand-drawn artwork](../../shared/artwork.scad). The letters keep their two weights. The updated D–C gap is 1.05 mm, and the R–Y outlines come within 0.67 mm. The two bars sit lower in the original ring, with 1.10 mm of space above them and 0.90 mm between them. The [earlier paint preview](renders/mildcountry-paint.png) shows white paint in the recessed lettering and orange-red paint on the raised emblem and grip rings. Each piece uses one filament.

The full-size MILDCOUNTRY mark clears the released housing by 10.2 mm on #1 and #3 and 2.3 mm on #2. The slider still covers part of the word as you squeeze it. The raised emblem sits 2 mm closer to the thumb eye, with at least 2.18 mm clearance at full squeeze. The back number sits directly opposite it.

![Optional painted finish on the revised #1, showing a red head with silver rims, black grips, white letters and a red back numeral](renders/cam-1-finish.png)

For a finish inspired by the [Wild Country Friend](https://www.wildcountry.com/en-us/friend-40-0000003005), leave the red lobe faces exposed. Dry-brush the curved edges silver. Use dark grips. Paint the number red. Keep paint out of the bores, sockets and sliding joints. The illustration shows optional colors on the printed parts. The toy retains its single axle.

1. Practice on the optional [marking sample STL](prints/samples/Marking%20sample.stl). It reproduces the vertical engraving, raised emblem and recessed 1 at full size. Use the same filament, layer height and orientation as the stem. To rebuild it, render and export [Marking sample.scad](src/Marking%20sample.scad) separately.
2. Clean and dry the loose stem. For the recessed letters and number, put a drop of opaque water-based acrylic on a palette. Use a fine brush or toothpick to paint the floors of the grooves. Lift fresh excess with a barely damp, lint-free cloth wrapped tightly over a flat plastic card. Keep paint below the sliding surface.
3. For the raised emblem, unload a small flat brush on scrap until it leaves only a thin film. Skim the top of the ring and bars. Let the first pass dry before repeating. Keep paint and any clear finish off the sleeve track, guide slot and pin holes. Let the paint cure per its instructions before reassembly.

For marker preparation and optional protection, see [POSCA on plastic](https://www.posca.com/en/support/plastique/). Test the finish on the sample because adhesion and wicking along layer lines depend on the print.

## Edit and export cams

Open the desired `.scad` file. Its `size_label` controls the underside text independently of the head geometry. The **View and export** selector offers **Common parts** and **Unique parts** alongside the complete kit, stem, head kit, **Lobes only**, trigger links, **Trigger housing**, **Pin 3 set** and **Pin 5 set**. **Head kit only** exports the four lobes and two links. Common lettering, recess depths and emblem height are in [src/source/cam.scad](src/source/cam.scad). The underside numeral uses an 8 mm bold font recessed 1.20 mm, the side lettering 0.50 mm, and the top emblem is raised 0.40 mm.

The widths and linkage calculations are in [linkage.scad](src/source/linkage.scad). All three sizes use [lobes.scad](src/source/lobes.scad) to cut the same groove size into a scaled [smooth profile](src/source/lobe-profile.scad). The 8.2 mm axle bore, 6.2 mm trigger-pin socket and 6.5 mm overall lobe thickness stay constant. See [cam dimensions](#cam-dimensions) for the resulting spans. Edit the rounded cross sections in [stem.scad](src/source/stem.scad).

Run these commands from `cams/MildcountryLegacy/`. The scripts locate files relative to their own directory.
If OpenSCAD is outside your `PATH`, set `OPENSCAD` to its executable path.

| Command | Result |
| --- | --- |
| `python3 export.py` | Rebuild all three sizes and the five combined color plates. |
| `python3 export.py 2` | Rebuild Cam #2 and the shared parts. Use `1` or `3` for another size. |
| `python3 verify.py` | Check the complete kits, split sets, replacements, Alpine layouts and marking sample without writing files. |

Each [export](export.py) updates the complete kit, single-cam black plate, unique set, lobes, stem and links for each selected size.
It also updates the common set, trigger housing, Pin 3 and Pin 5 in [prints](prints/).
Only a full export runs [alpine.py](alpine.py) for all five combined plates.
After you change a part, run the full export before you check all plates.

## Earlier Cam D plates

The [two archived Cam D plates](archive/cam-d/) combine the clip with earlier Legacy #1 parts. The links and lobe profiles differ from the current Legacy kit. Keep those plates separate from the replacement parts and V2 kits.

## Original files and attribution

The centered stem comes from RoLeJo’s [Friend.3mf](../../references/cams/Friend.3mf).
The original layout, stock hardware and lettering outlines come from the [original FriendEdited STL](../../references/cams/FriendEdited.stl).

The [BD Number 2 reference ZIP](../../references/cams/BD%20Number%202%20Cam%20-%20859393.zip) uses Git LFS.
If your clone contains a small pointer file, install Git LFS.
Run `git lfs pull` from the repository root to get the archive.
You can edit, export and print the cams without it.
