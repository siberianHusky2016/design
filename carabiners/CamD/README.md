# Cam D

**WARNING** — Use this accessory clip for light gear only. Never use it for climbing, fall protection or support of a person. The numbers and symbols are decorative. The clip has no load rating.

Cam D is a 77.5 mm accessory clip. All three projects use the same frame, black inlays and silver gate. Choose the color you want.

![Blue Cam D with the front emblem and wordmark on the left and three decorative marks on the right](renders/cam-d-sides.png)

## Print the frame and gate

| Bambu Studio project | Plate 1 · frame and inlays | Plate 2 · gate |
| --- | --- | --- |
| [Red](prints/Cam%20D%20with%20Gate.3mf) | Red in slot 1, black in slot 2 | Silver in slot 3 |
| [Yellow](prints/Cam%20D%20%232%20with%20Gate.3mf) | Yellow in slot 1, black in slot 2 | Silver in slot 3 |
| [Blue](prints/Cam%20D%20%233%20with%20Gate.3mf) | Blue in slot 1, black in slot 2 | Silver in slot 3 |

1. Open the project for your frame color in Bambu Studio. Start with one pair.
2. Check the plate temperature against your filament and plate settings.
3. Print both plates at **100%**. Keep the parts flat with **MILDCOUNTRY** up.
4. Use the matching gate. The full-size [Universal Gate](../BlockDiamond/README.md) is too large.

For one color, use the [engraved STL](prints/Cam%20D%20with%20Gate.stl). Even with one filament for both parts, the 3MF fills the letters.

| File | Contents |
| --- | --- |
| [Single-color STL](prints/Cam%20D%20with%20Gate.stl) | Frame with recesses on both faces and the matching gate side by side |
| [Frame](prints/Cam%20D%20frame.stl), [inlay](prints/Cam%20D%20inlay.stl) or [gate](prints/Cam%20D%20gate.stl) | Import the frame and inlay together as one multipart object |
| [OpenSCAD](src/Cam%20D.scad) · [STEP](prints/Cam%20D%20with%20Gate.step) | Editable model and a faceted export with two solids |

To check the lettering, print the [marking test strip](prints/Cam%20D%20marking%20test.stl) at **100%** with the marks down. The strip reproduces the underside of the spine. Bambu Studio estimates 0.84 g of PETG.

Bambu Studio sliced all six plates and the single-color STL without supports. The test used a Bambu P1S profile, a 0.4 mm nozzle, 0.20 mm layers, three walls, Arachne and Generic PETG.

## Fit the gate

1. Use [Daniel Nilsson’s gate assembly drawing](../BlockDiamond/renders/gate-assembly.png). Seat the first post in the curved slot.
2. Swing the gate into the frame. Seat the second post in the round hole.
3. Check that the spring arms move separately and the gate returns to the catch. The gate needs no glue.
4. Swing the gate through its full travel. Check that it closes fully before use.

## Edit the clip

Open [Cam D.scad](src/Cam%20D.scad) in OpenSCAD. Keep the repository layout intact. The model uses the [BlockDiamond source](../BlockDiamond/src/BlockDiamond.scad), its [gate mesh](../BlockDiamond/prints/Universal%20Gate.stl) and the [Mildcountry artwork](../../shared/artwork.scad). The reverse artwork uses fixed outlines in [cam-markings.scad](src/cam-markings.scad), so it needs no local font.

The shared [carabiner component](../../design/components/hardware/carabiner.py) reads the frame, inlay and gate STLs. Run `python -m carabiners.CamD.verify` from the repository root to compare all three color projects with these meshes.

| Control | Effect |
| --- | --- |
| `cam_size` | Selects the preview color |
| `length_mm` | Resizes the frame and gate together |
| `recessed_shoulders` | Adds or removes the shoulder channels |
| `rounded` | Switches between rounded edges and the original chamfers |
| `front` | Selects the Mildcountry or BlockDiamond logo |
| `show_emblem` | Adds or removes the emblem beside the Mildcountry wordmark |
| `back_mark` | Adds or removes all three marks on the back |
| `depth` and `back_depth` | Set the front and back recess depths in millimeters |

After a size change, export both pieces together with **Frame and gate**. For a multicolor print, export **Engraved frame** and **Inlay** at the same origin. Import them as one multipart object. Put **Gate** on a separate plate.

The frame measures **77.5 × 50.2 × 5.1 mm**. The frame and gate use 72.94% of their original dimensions.

The [rounded edges](src/cam-roundover.scad) follow the spine and bends. A 45° bevel meets the bed. The [I-beam channels](src/cam-channels.scad) extend 0.8 mm into each shoulder on both faces. They stop before the catch and pivot seats.

The 3.8 mm [cam emblem](../../shared/artwork.scad) sits 1.5 mm to the left of **MILDCOUNTRY**. Its two bars are 0.45 mm thick. The front recesses are 0.6 mm deep.

The [back markings](src/cam-markings.scad) show **22N ↔** along the spine, **7N ↕** across it and **10N** beside an open gate. Their recesses are 0.8 mm deep. Each outline uses a 0.125 mm inset, then scales back to its original width and height. This makes the strokes thinner while preserving each mark's position and angle. **These marks are decorative. The clip has no load rating.**

## Original files and attribution

Daniel Nilsson (Nleinad) created the [original clip](https://archive.org/details/thingiverse-5334642). The original and this remix use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

Cam D adapts the [BlockDiamond Standard D](../BlockDiamond/README.md#original-files-and-attribution) with a smaller frame and gate, rounded shoulders, recessed channels and new markings. The Mildcountry lettering uses outlines from `FriendEdited.stl`.
