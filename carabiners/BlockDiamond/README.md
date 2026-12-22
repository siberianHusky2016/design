# BlockDiamond

**WARNING** — Use these clips for light gear only. Never use them for climbing, fall protection or support of a person. The clips have no load rating. The name and diamond mark are a joke.

![The three full-size BlockDiamond frames](renders/blockdiamond-frames.png)

Each full-size clip needs **one frame and one [Universal Gate](prints/Universal%20Gate.stl)**. All three frames use the same gate. The smaller [Cam D](../CamD/README.md) has its own gate.

## Print a clip

| Frame | Two colors · flush black inlay | One color · 0.6 mm recess |
| --- | --- | --- |
| Standard D | [3MF](prints/BlockDiamond%20-%20Standard%20D.3mf) | [STL](prints/BlockDiamond%20-%20Standard%20D.stl) |
| Rotation Stop | [3MF](prints/BlockDiamond%20-%20Rotation%20Stop.3mf) | [STL](prints/BlockDiamond%20-%20Rotation%20Stop.stl) |
| Tactical Strap | [3MF](prints/BlockDiamond%20-%20Tactical%20Strap.3mf) | [STL](prints/BlockDiamond%20-%20Tactical%20Strap.stl) |

1. Choose one frame from the table.
2. For two colors, open the 3MF as a project in Bambu Studio. Assign teal to slot 1 and black to slot 2.
3. For one color, use the STL for your frame. You can fill the [engraved recess](renders/blockdiamond-engraved.png) with paint.
4. Check the plate temperature against your spool and plate settings.
5. Print the frame and a separate [Universal Gate](prints/Universal%20Gate.stl).
6. Fit the gate as shown in [Daniel Nilsson’s assembly drawing](renders/gate-assembly.png).

Slot 2 prints the lettering and logo in the last three 0.20 mm layers. The frame and inlay print together.

![Black BlockDiamond lettering and diamond on the long side of a teal frame](renders/blockdiamond.png)

All three frames and the gate passed a test slice with a P1S profile, a 0.4 mm nozzle and Generic PETG. Bambu Studio flagged the default 70 °C setting for the textured plate. Physical fit and durability still need a test print.

## Edit the frame

Open [BlockDiamond.scad](src/BlockDiamond.scad) in OpenSCAD. Keep the [blank meshes](src/meshes/) beside the file in the `meshes` folder. The lettering uses Liberation Sans Bold.

| Control | Effect |
| --- | --- |
| `frame` | Selects Standard D, Rotation Stop or Tactical Strap |
| `label` | The default word follows the spine. Custom text uses a straight baseline. |
| `show_diamond` | Adds or removes the diamond |
| `depth` | Sets the recess depth in millimeters |
| `output` | Selects **Engraved frame**, **Inlay** or **Blank frame**. The blank has neither mark. |

1. Press **F5** to preview the black fill. Check the margins of custom text.
2. Press **F6** to render the selected output.
3. For two colors, export **Engraved frame** and **Inlay** separately at the same origin.
4. Import both files as one multipart object. Assign black to the inlay.

The [Standard D with Gate STEP](prints/BlockDiamond%20-%20Standard%20D%20with%20Gate.step) contains one engraved frame and one gate, flat and side by side. The [frame STEP](src/step/BlockDiamond%20-%20Standard%20D.step) and [gate STEP](src/step/Universal%20Gate.step) are also available separately. All three files use millimeters. They preserve the STL facets and have no feature history.

## Original files and attribution

Daniel Nilsson (Nleinad) created the [original design](https://archive.org/details/thingiverse-5334642). The [Thingiverse 5334642 archive](../../references/carabiners/Thingiverse%205334642.zip) contains his Rhino model, STLs and illustrations. The original and this remix use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

The remix fills the original text pockets and replaces the triangles on the top faces of all three blank meshes. It also repairs degenerate triangles in the strap mesh. The new lettering runs along the long side of each frame. The top of the strap version stays clear. The Universal Gate is unchanged.

The [original Printables listing](https://www.printables.com/model/267210-the-suicide-carabiner/files) also opens from this [Finder shortcut](docs/Original%20files%20on%20Printables.webloc). The [original mixed-plate G-code](prints/pre-sliced/SUlClDE-MixPrint_0,4mm_PET-G_%5B19h%5D.gcode) targets an Ender 3 Pro and prints the [old markings](renders/overview.png). For BlockDiamond, use the [frame table](#print-a-clip).

| Part | Original STL on Printables | Copies on the original plate |
| --- | --- | ---: |
| Standard D | `SUlClDE_Standard_Frame.stl` | 3 |
| Rotation Stop | `SUlClDE_RotationStop_Frame.stl` | 3 |
| Tactical Strap | `SUlClDE_TacticalStrap_Frame.stl` | 1 |
| Universal Gate | `SUlClDE_Universal_Gate.stl` | 7 |
