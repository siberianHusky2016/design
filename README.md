# Toy cam sizes

Open the OpenSCAD file to edit a design, or load its matching STL into a slicer. Each STL contains separate pieces laid out for printing. All dimensions are in millimetres.

| Size | OpenSCAD | STL | Fully open lobe span | Parts |
| --- | --- | --- | --- | --- |
| #1 | [Source](Cam%20%231.scad) | [Mesh](Cam%20%231.stl) | 52.1 mm target | 22 |
| #2 | [Source](Cam%20%232.scad) | [Mesh](Cam%20%232.stl) | 64.9 mm target | 22 |
| #3 | [Source](Cam%20%233.scad) | [Mesh](Cam%20%233.stl) | 84.5 mm modeled | 21 |

The targets for #1 and #2 use the full-open dimensions of the [Black Diamond Camalot C4](https://s3.us-west-2.amazonaws.com/catsy.865/13747_G_Camalot_C4-ULC4_IS-WEB.pdf). The size numbers are model names. The original [Friend project](references/Friend.3mf) supplies the #3 head and lists 84 mm as its maximum. All three values above refer to the distance across the opposing lobes at the open stop. These are toy models.

## Installing Pin 5

Each trigger link pivots on a two-piece Pin 5 where it meets the sleeve. The [Pin 5 replacement STL](Pin%205.stl) contains **two stepped pins and two caps**, enough to retrofit one existing toy. All four pieces sit flange-down for printing. Each full cam STL already includes them.

1. Remove the old Pin 5 from each side. Line up the link eye with its sleeve ear and insert the new pin from the link side. Its wider shaft runs in the link and its narrow tip passes through the ear.
2. Dry-fit the cap from the sleeve side. Press its peg into the socket until the cap rests against the **end of the pin**. Swing the link to check that it moves freely. The pin's shoulder gives the link 0.8 mm of axial play, and its tip gives the sleeve ear another 0.3 mm.
3. Pull the cap out, place a small dab of glue inside the blind socket, then seat the cap again. Keep the link, sleeve ear and outside of the shaft dry. Repeat on the other side.

![Cross-section showing the trigger link, sleeve ear and glue-in Pin 5 cap](docs/pin-5-joint.png)

Edit [source/pin-5.scad](source/pin-5.scad) to change the fit for all sizes. The cap's 3.0 mm peg enters a 3.2 mm socket, giving 0.2 mm of clearance across the diameter. The 3.8 mm peg leaves 0.4 mm at the bottom of the 4.2 mm socket. The step diameters match the original link and sleeve holes.

## Swapping heads

All three sizes use the same stem geometry, sleeve, and pins. Each stem carries its own engraved size. The two smaller heads each have four size-specific lobes, two matching trigger links, and a removable stop. Keep those seven pieces together when switching sizes. The #3 uses the original four lobes and two links with the full-length trigger stroke.

1. Fit the four lobes and both links from the chosen size, following the assembled and exploded views in the reference 3MF. Use the Pin 5 instructions above for the two sleeve joints. Gluing the caps makes each pair of links captive on its sleeve. For later size swaps, keep a sleeve with each pair of links or install fresh Pin 5 sets when replacing the links.
2. For #1 or #2, slide the trigger toward the cam head to uncover the **long stem slot nearest the round hook eye**. The small loose part beside the stem in the print layout is the stop.
3. Place the stop through the slot about 4 mm short of its seated position. Its flat end faces the moving trigger pin. Its two retaining lips point toward the hook eye. Slide it toward the eye until the round end seats and the lips straddle the stem faces. The pin then stops against the flat end.
4. To change sizes, move the trigger away, slide the stop toward the head to free the lips, then lift it out. Install the stop that belongs to the new head. Check the motion of a printed set before treating the modeled travel as its measured span.

![Trigger stop location and installation in the common stem](docs/stop-installation.png)

## Edit and export

Open the desired `.scad` file. Its `size_label` controls the underside text independently of the head geometry. The **View and export** selector can show all parts, the stem, the head kit, or the Pin 5 replacement set. Common lettering, recess depths and emblem height are in [source/cam.scad](source/cam.scad). The underside numeral is recessed 0.40 mm, the side lettering 0.50 mm, and the top emblem is raised 0.40 mm.

The physical widths for #1 and #2 and the linkage calculations are in [source/linkage.scad](source/linkage.scad). These two designs retain the stock 8.2 mm axle bore, 6.2 mm trigger-pin socket and 6.5 mm thickness of each lobe including its axle collar. A motion check through the designed travel gives lobe spans of 36.2–52.1 mm for #1 and 43.9–64.9 mm for #2. The #3 uses the original lobe meshes.

Run `python3 export.py 2` from this directory to rebuild Cam #2. Run `python3 export.py` to rebuild all three. Either command also refreshes the standalone Pin 5 STL. Set `OPENSCAD` to the executable path if OpenSCAD is installed elsewhere.

The centered stem comes from RoLeJo’s `references/Friend.3mf`. The original layout, stock hardware, and lettering outlines come from the prior `FriendEdited.stl` in the Git history.
