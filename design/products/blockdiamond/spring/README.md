# BlockDiamond B4 spring sleeve

This is an untested tabletop souvenir. Never use it for climbing or load support.

One removable PETG sleeve fits between a fixed seat and a sliding collar. A continuous slit makes four turns around the tube. The collar presses against the end face and transfers force to the four lobe pins. The spring has no small press-fit tabs.

## Print one specimen

Use the single-part `B4 spring A1.3mf` project. The STL is an alternative for the same part. There are no spare springs on the plate.

- Keep the long flat against the bed. Every turn touches the plate. Sloped shoulders limit the overhang. A nominal 3.18 mm bridge closes the bore.
- Use black PETG Basic on the Bambu A1 with a 0.4 mm nozzle, 0.20 mm layers and textured PEI. Keep the existing orientation, single material and five wall loops.
- Check the first layer for five separate bands. Each band needs good adhesion. Keep the spring alone on the bed without supports or brim.
- Check the slit for strands and fused turns. Inspect the bore roof for sag. Discard a damaged or distorted sleeve.

These choices address the [failed combined plate](../../../../print-log/2026-12-26-toytem-v4.1-red-overnight/README.md), [cracked spring pocket](../../../../print-log/2026-12-26-toytem-v4.1-red/README.md) and [rough supported surfaces](../../../../print-log/LESSONS.md). Horizontal printing avoids supports inside a narrow helical slit. It also puts some turns across layer bonds. Only a physical test can establish if those bonds withstand repeated compression.

## Check fit and return

Keep fingers clear of the slit. Wear eye protection. Stop if the sleeve twists off a seat, rubs the guide, cracks, turns white or takes a permanent set.

| State | Seat spacing | Nominal regular gap | Estimated axial force |
| --- | ---: | ---: | ---: |
| Free | 28.40 mm | 2.40 mm | 0 N |
| Installed, lobes open | 27.00 mm | 2.05 mm | 2.18 N |
| Full pull | 23.09 mm | 1.07 mm | 8.25 N |

1. Measure the free length. Slide the sleeve onto the guide by hand.
2. Center the end faces on both seats. The guide has clearance. Check for sideways movement at both ends.
3. Use parallel faces to compress the sleeve to 27.0 mm. Check the return before the next step.
4. Compress slowly to 23.1 mm. If any turns touch, stop. Do not use coil contact as the travel limit.
5. Release from partial and full travel five times. Check that the sleeve returns without help.
6. Repeat after 100 unloaded cycles and an overnight rest at 27 mm. Record the free length again after removal.
7. If the sleeve passes, repeat with the assembled cam in both orientations. Check all four lobe stops on release.

The 16.8 mm outside diameter includes a small bed flat. The 9.6 mm minimum bore leaves 0.8 mm nominal radial space around an 8 mm gauge. The flat and roof break rotational symmetry. The slit ends are rounded.

## What the calculations cover

[The model](checks.py) assumes an isotropic shear modulus of 612 MPa from a 1.7 GPa elastic modulus and a Poisson ratio of 0.39. The [Toytem model](../../toytem/README.md#cad-limits) supplied the nominal elastic modulus. The other inputs are assumptions.

A rectangular torsion approximation uses a mean diameter of 13.2 mm, a nominal 3.6 × 3.0 mm band and 3.5 active turns. It gives about 1.55 N/mm. Changing the radial depth to 3.0 mm and the active count to four gives 0.97 N/mm. Using the full section and three turns gives 1.81 N/mm. This sensitivity check gives no measured bounds. The trigger force depends on the linkage.

Uniform closure of all four regular gaps predicts coil contact near 18.8 mm. If only three gaps share the compression, that estimate becomes 21.2 mm. In the latter case the full-pull gap is about 0.63 mm. Curved slot ends, print defects and local deformation can cause earlier contact. These values do not establish safe travel, stress or fatigue life. The model excludes guide friction, layer anisotropy, creep, finite helix angle and local stress concentrations.

The shorter CAD poses prescribe the gap change. The generator tests 18 poses with a centered Ø8 mm gauge. It checks the free STL after export. The optional slice check samples deposited paths and checks the bed contacts, bore and helical opening. It cannot predict sag or the dimensions after cooling.

## Rebuild from the repository root

Use Python 3.12 and the [cam packages](../../../../shared/cams/requirements.txt). Output goes to `build/blockdiamond/spring/`. The free STL already has the horizontal print orientation. In the assembly API, local +Z runs from the fixed seat to the sliding collar.

```sh
python -m design.products.blockdiamond.spring
```

For a trial slice, set `BAMBU_ENV` to a local shell script that sets `BS` and its runtime paths. The following commands run the slice and generate the A4 sheet. Install Mitsuba 3.9.1 for the optional render.

```sh
python -m design.products.blockdiamond.spring --slice-env "$BAMBU_ENV"
python -m design.products.blockdiamond.spring.render
python -m design.products.blockdiamond.spring.guide
```

The reference slice used Bambu Studio 02.09.02.65. Its estimate was 29 min 25 s and 3.09 g. The CLI logged missing optional standalone presets and a project color warning. The exported settings confirmed the embedded A1 profile, PETG, bed, first-slot black, nozzle and layer height. The plate warning field was empty. The paths contained no brim, support or sparse infill. No physical print was run.
