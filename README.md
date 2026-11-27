# Friend cam model

`FriendEdited.stl` contains the 19 laid-out parts of the toy cam. All dimensions are in millimetres.

## Change a marking

1. Open `FriendEdited.scad` in OpenSCAD. Select **Stem only** under **View and export** to inspect the marked part.
2. Edit `size_label` near the top of the file, for example `size_label = "0.75";`. Keep the quotes. Both `"2"` and `"0.75"` fit at the default font size. For longer text, check the space between the round eye and the slot. The side lettering has its own `brand_label` and `side_label` settings.
3. Save the source. From this directory, run `python3 export.py` to rebuild the full `FriendEdited.stl`. The exporter renders the stem in OpenSCAD and copies the other 18 parts at their original positions. Set `OPENSCAD` to the executable path if the exporter cannot locate it.

The default size numeral is recessed 0.40 mm into the bed-facing surface. The side markings are recessed 0.50 mm. The top emblem stands 0.40 mm above the stem.

`source/stem.stl` is the centered base mesh from RoLeJo’s `references/Friend.3mf`. The side artwork and emblem in `source/artwork.scad` were traced from the original edited STL. The untouched parts from that same layout are in `source/other-parts.stl`.
