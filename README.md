# Toy cams and carabiners

| Folder | Contents |
| --- | --- |
| [designs](designs/) | Editable cam models, their source meshes and the carabiner designer's download link |
| [prints](prints/) | Cam STLs and the downloaded carabiner print job |
| [references](references/) | [Original cam files](references/cams/), including the earlier FriendEdited STL, and the [Gear Stik organizer](references/gear-organizer/) |
| [docs](docs/) | [Cam assembly diagrams](docs/cams/) and a [carabiner comparison](docs/carabiners/overview.png) |

## Printing a cam

For one toy, use the **complete kit** for your size, or combine **one [Common.stl](prints/cams/split/Common.stl)** with **one matching unique STL**. Both routes give the same 21 pieces. For three complete toys, print the common set three times and each unique set once.

| Set | Pieces per cam |
| --- | --- |
| Common · 14 | Sleeve, hook, latch, one each of Pins 1, 2, 4, 6 and 7, two Pin 3s, two Pin 5s and two caps |
| Unique · 7 | Four lobes, two matching trigger links and the stem engraved with the size |

The stem fits all three sizes. Its engraved number determines which file includes it. The print layouts preserve the original part positions. Import at 100% scale in millimetres. In Bambu Studio, use **Split → To Objects** and **Arrange** to fit the pieces on the plate.

| Size | Edit | Complete kit | Unique set | Replacement links |
| --- | --- | --- | --- | --- |
| #1 | [OpenSCAD](designs/cams/Cam%20%231.scad) | [21 pieces](prints/cams/complete/Cam%20%231.stl) | [7 pieces](prints/cams/split/Cam%20%231%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%231%20links.stl) |
| #2 | [OpenSCAD](designs/cams/Cam%20%232.scad) | [21 pieces](prints/cams/complete/Cam%20%232.stl) | [7 pieces](prints/cams/split/Cam%20%232%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%232%20links.stl) |
| #3 | [OpenSCAD](designs/cams/Cam%20%233.scad) | [21 pieces](prints/cams/complete/Cam%20%233.stl) | [7 pieces](prints/cams/split/Cam%20%233%20unique.stl) | [Pair](prints/cams/replacements/Cam%20%233%20links.stl) |

## Carabiners

The [downloaded G-code](prints/carabiners/pre-sliced/SUlClDE-MixPrint_0,4mm_PET-G_%5B19h%5D.gcode) is a pre-sliced PETG job with three standard D frames, three rotation-stopper frames, one tactical strap frame and seven gates. It contains printer instructions for that plate. The [comparison image](docs/carabiners/overview.png) shows all three designs.

The local download contained only the G-code. Check the printer profile before using that job. For a new slice, use the [Finder shortcut](designs/carabiners/Original%20files%20on%20Printables.webloc) or [Printables](https://www.printables.com/model/267210-the-suicide-carabiner/files) to get the individual files. Each frame takes one universal gate. These are accessory clips for noncritical gear. Design by n.leinad, CC BY-NC-SA.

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

## Installing Pin 5

Each trigger link pivots on a two-piece Pin 5 where it meets the sleeve. The [Pin 5 replacement STL](prints/cams/replacements/Pin%205.stl) contains **two stepped pins and two caps**, enough to retrofit one existing toy. All four pieces sit flange-down for printing. Each full cam STL already includes them.

1. Remove the old Pin 5 from each side. Line up the link eye with its sleeve ear and insert the new pin from the link side. Its wider shaft runs in the link and its narrow tip passes through the ear.
2. Dry-fit the cap from the sleeve side. Press its peg into the socket until the cap rests against the **end of the pin**. Swing the link to check that it moves freely. The pin's shoulder gives the link 0.8 mm of axial play, and its tip gives the sleeve ear another 0.3 mm.
3. Pull the cap out, place a small dab of glue inside the blind socket, then seat the cap again. Keep the link, sleeve ear and outside of the shaft dry. Repeat on the other side.

![Cross-section showing the trigger link, sleeve ear and glue-in Pin 5 cap](docs/cams/pin-5-joint.png)

Edit [designs/cams/source/pin-5.scad](designs/cams/source/pin-5.scad) to change the fit for all sizes. The cap's 3.0 mm peg enters a 3.2 mm socket, giving 0.2 mm of clearance across the diameter. The 3.8 mm peg leaves 0.4 mm at the bottom of the 4.2 mm socket. The step diameters match the original link and sleeve holes.

## Swapping heads

All three sizes share the same stem geometry, sleeve and pins. Each head has four lobes and two matching links. Keep those six parts together. Each stem carries its own engraved size.

1. Fit the four lobes and both links as shown in the [reference assembly views](docs/cams/reference-assembly.png). On #1 and #2, turn the links so the shoulders face inward toward the flat sides of the stem. Leave the long stem slot clear.
2. Dry-fit the Pin 5 joints. Release the trigger and check that the two shoulders meet the stem as the lobes reach full opening. Squeeze the trigger and check that both shoulders swing clear and the guide pin reaches the hook end of the slot. The #3 uses its original straight links and both ends of the slot.
3. After checking the motion, glue the Pin 5 caps as described above. The glued joints keep each pair of links captive on its sleeve. For subsequent size swaps, keep a sleeve with each pair of links or install fresh Pin 5 sets when replacing the links.

To upgrade an earlier #1 or #2, remove the old slot filler and replace both short links with the longer pair for that size. Keep the existing stem, sleeve and lobes. The [replacement folder](prints/cams/replacements/) contains the pairs as separate STLs.

![Three assembled cams with close-ups of the new shoulder touching and clearing the stem](docs/cams/trigger-links.png)

## Edit and export

Open the desired `.scad` file. Its `size_label` controls the underside text independently of the head geometry. The **View and export** selector offers **Common parts** and **Unique parts** alongside the complete kit, stem, head kit, trigger links and Pin 5 set. **Head kit only** exports just the four lobes and two links. Common lettering, recess depths and emblem height are in [designs/cams/source/cam.scad](designs/cams/source/cam.scad). The underside numeral is recessed 0.40 mm, the side lettering 0.50 mm, and the top emblem is raised 0.40 mm.

The physical widths for #1 and #2 and the linkage calculations are in [designs/cams/source/linkage.scad](designs/cams/source/linkage.scad). These two designs retain the stock 8.2 mm axle bore, 6.2 mm trigger-pin socket and 6.5 mm thickness of each lobe including its axle collar. A motion check through the designed travel gives lobe spans of 36.2–52.1 mm for #1 and 43.9–64.9 mm for #2. The #3 uses the original lobe meshes.

Run `python3 export.py` from the project root to rebuild all three cams, or `python3 export.py 2` for Cam #2. Each run updates the selected complete kits, unique sets and replacement links, plus the shared common set and Pin 5 replacement set in [prints/cams](prints/cams/). After editing shared hardware, rebuild all three kits. Set `OPENSCAD` to the executable path if OpenSCAD is installed elsewhere.

The centered stem comes from RoLeJo’s `references/cams/Friend.3mf`. The original layout, stock hardware, and lettering outlines come from the [original FriendEdited STL](references/cams/FriendEdited.stl).
