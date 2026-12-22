# Toy cams and carabiners

**These are souvenirs and accessory clips. Never use them for climbing, fall protection or supporting a person.**

Choose a product for its print files, assembly steps and editable source.

| Product | Design | Print files |
| --- | --- | --- |
| [Mildcountry](cams/Mildcountry/README.md) | Original cam in three sizes, with complete kits, Alpine plates and spare parts | [Kits](cams/Mildcountry/prints/complete/) · [Alpine set](cams/Mildcountry/prints/alpine/) |
| [Toytem](cams/Toytem/README.md) | Two independent triggers, a curved thumb press and replaceable bands | [#1 Blue](cams/Toytem/prints/%231%20Blue/Toytem%201.3mf) · [#2 Red](cams/Toytem/prints/%232%20Red/Toytem%202.3mf) · [#3 Orange](cams/Toytem/prints/%233%20Orange/Toytem%203.3mf) · [Original](cams/Toytem/prints/original/) |
| [Needle](cams/Needle/README.md) | Three lobes, one trigger and an oval thumb loop | [3MF](cams/Needle/prints/Needle.3mf) · [STL](cams/Needle/prints/Needle.stl) |
| [BlockDiamond](carabiners/BlockDiamond/README.md) | Standard D, Rotation Stop and Tactical Strap clips | [Frames and gate](carabiners/BlockDiamond/prints/) |
| [Cam D](carabiners/CamD/README.md) | Small clip for the Mildcountry stem eye | [Frames and gate](carabiners/CamD/prints/) |

![Toytem in blue, red and orange](cams/Toytem/renders/lineup.png)

[Toytem and Needle assembly viewer](shared/cams/docs/assembly.html) · [Fit gauge](shared/cams/prints/Fit%20check.3mf) · [Sorting guide](cams/Toytem/docs/numbered.pdf) · [Tabletop test](cams/Toytem/docs/bench-check.pdf)

## Where to edit

Product folders contain the CAD source in `src/` and the print files in `prints/`. Look for illustrations in `renders/` and printable guides in `docs/`. Each product README lists its build steps.

- [Mildcountry](cams/Mildcountry/src/), [BlockDiamond](carabiners/BlockDiamond/src/) and [Cam D](carabiners/CamD/src/) use OpenSCAD. Mildcountry and Cam D share the [mark artwork](shared/artwork.scad).
- [Toytem](cams/Toytem/src/) and [Needle](cams/Needle/src/) use Python. Their [workshop guide](shared/cams/README.md) covers the shared model, fit gauge, viewer and verification commands.

## References and archive

[Original cam files](references/cams/) · [Carabiner references](references/carabiners/) · [Gear Stik organizer](references/gear-organizer/) · [Archived Needle C prototype](archive/cams/README.md)

The [BD Number 2 reference ZIP](references/cams/BD%20Number%202%20Cam%20-%20859393.zip) uses Git LFS. If your clone contains a small pointer file, install Git LFS and run `git lfs pull` from the project folder. The designs and print files work without this archive.
