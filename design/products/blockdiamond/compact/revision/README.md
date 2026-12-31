# BlockDiamond B4 Blue .3 · Study 12

**Tabletop souvenir only. Never use for climbing or load support.** The CAD and A1 trial slices passed. The prototype still needs a physical test.

[Print report and seven photos](../../../../../print-log/2026-12-30-blockdiamond-b4-blue-03/) · [3D comparison](../../../../../build/blockdiamond/study12/Blue-03.html) · [Bench guide and wire template](../../../../../build/blockdiamond/study12/Blue-03-bench.pdf) · [A1 kit](../../../../../build/blockdiamond/study12/B4-Blue-03-Study-12.zip)

![Study 12 assembled in CAD with wider lobes, a white stem and guide, a black cover, and a narrow curved thumb loop](../../../../../print-log/2026-12-30-blockdiamond-b4-blue-03/Study-12.webp)

The print links refer to local build outputs. This revision applies only to Blue .3. Keep the Study 11 parts and wire template separate. **Use the matching frame 01, trigger 05 and cover 13 from this kit.** The earlier cover has no receiver windows. The new cuffs also need deeper seats on the guide and trigger.

## Trigger stop, thumb platform and cover sockets

![The revised thumb platform, full-pull stop and cover windows in inspection colors](../../../../../print-log/2026-12-30-blockdiamond-b4-blue-03/Study-12-details.png)

- **Hard stop.** Two pads on loop 02 meet the underside of the trigger hub at 11.94 mm of travel. The recess between them clears both crimps and the four wire tails. The stop works with the loop fully seated and secure. Until then, limit the pull by hand.
- **Thumb platform.** The inside of the arch has a 20 × 11.2 mm platform with rounded edges and a 0.65 mm central dip. The neck stays 6.8 mm thick. The lower rim stays 5 mm thick.
- **Cover sockets.** Each rigid cuff has two opposing 1.2 × 3.8 mm windows. The teeth on the guide and trigger engage these windows clear of the working turns. Each cuff projects 1.2 mm into its dock. The active turns retain their original geometry.

[Loop only, A1](../../../../../build/blockdiamond/study12/upgrade/B4-Blue-03-S12-Loop-A1-black.3mf) · 1 h 30 min · 7.58 g black PETG · No supports. This optional plate replaces only part 02 on an unglued Study 12 stem. It does not update the cover docks. The full Grip project already includes the new loop.

## Inspect the assembly

Select [Stop](../../../../../build/blockdiamond/study12/Blue-03.html#stop) and move the trigger to 100%. The green faces show contact. Select [Rest](../../../../../build/blockdiamond/study12/Blue-03.html#rest) to inspect the platform. Open the [upper](../../../../../build/blockdiamond/study12/Blue-03.html#upper) and [lower](../../../../../build/blockdiamond/study12/Blue-03.html#lower) sections to see each orange tooth in its teal window.

Drag to pan the camera. Select **Orbit** or hold Shift while you drag to rotate the cam. Use the wheel or pinch to zoom. **Reset** restores the camera for the selected view.

Select **Explode** to separate the parts. Move **Part separation** to inspect the gaps. Select **Assemble** to return the parts to their fitted positions. Both revisions use the same controls. The dashed lines show alignment. The exploded view illustrates the layout and does not simulate disassembly.

## Improvement plan and changes

| # | Print feedback | Implemented change | Physical check |
|---|---|---|---|
| 1 | The cover tangled. | Two 0.20 mm rails join all nine strips with 18 tabs. Sliced bed contact rose from 126.8 to 525.6 mm². | Watch the first three layers. After the bed cools, clip both rails. Check all the gaps. |
| 2 | The stem tip frayed. | A solid tip with a 1.6 mm taper replaces the wedge notch. The stem prints horizontally. | Try the fit sample first. The tip must reach the 27.66 mm mark by hand. |
| 3 | The thumb loop felt bulky. | A rounded fork follows the [Z4 reference](../../../../../references/cams/BlackDiamond/). Neck thickness fell from 13.05 to 6.80 mm. The rim is 5 mm thick. | Check for rocking before glue. The last 15 mm has 0.16 mm clearance per side and a vent for excess glue. |
| 4 | The lobes looked thin. | Each tread grew from 2.80 to 5.90 mm along the axle. The opening stays at 36 mm. | Check each lobe at both stops. |
| 5 | Small spacers went missing. | Four grooved half-axles replace 12 loose bushings and spacers plus the two split shafts. Integral shoulders set the wire gap. | Check that each lobe turns on the smooth shaft. Keep the O-rings in their grooves. |
| 6 | Use the 2 in screws. | Two #6-32 screws run through the smooth half-axles. Recessed end plates capture the heads and nuts. | Measure the hardware. Seat both plates evenly. Check that the screws do not pinch the lobes. |
| 7 | The guide rocked. | The bridge, guide and stem are one white part. The cross pin and its hole are gone. The print height fell from 135.85 to 21 mm. | Peel the supports from below. Check the slide and four wire channels. |
| 8 | The cover had no lock. | Two catches at each end engage dedicated cuff windows. The cover needs no glue. | Check both teeth on each cuff. Stop for a crack, whitening or a loose end. |
| 9 | The trigger felt acceptable. | The 48 mm curved grip, wire passages and sliding bore stay the same. The new seat carries the lower catches. | Clear the crimp seats underneath. Check travel before and after the wires go in. |

The new loop uses 27.5% less solid volume than the Study 11 loop. The screw, nut and wedge are gone from the loop. **The trade-off is head width.** The new head measures 54.35 mm across the end plates. The old split-axle head measured 37.70 mm. The loop also becomes permanent after the glue cures.

### How the lobes fit

![Exploded screw side, from the bridge through the inner lobe, two grooved half-axles, outer lobe and recessed plate](../../../../../print-log/2026-12-30-blockdiamond-b4-blue-03/Study-12-pair.webp)

The [Toytem axle](../../../toytem/parts/axle.py) separates the smooth bearing surface from the screw threads. The [MildCountry axle](../../../../components/joints/snap_axle.py) puts the bearing and ring features on the shaft. Study 12 combines those features. Both lobes on each side share two reversible 6 mm shafts. They slide on from opposite ends. The central shoulders leave a 3.10 mm gap for the wires. The outer faces of the pivot hubs keep the studs clear of the end plates and bridge.

## Print sequence

Use the saved orientations on an A1 with a 0.4 mm nozzle, PETG Basic and textured PEI. Leave timelapse off. Each project uses one color. The times and weights are slicer estimates.

| Project | Parts | Time | PETG |
|---|---|---:|---:|
| [Optional joint test](../../../../../build/blockdiamond/study12/plates/B4-Blue-03-S12-Fit-A1-black.3mf) | Black sample tip 21 and socket 22 | 59 min | 3.69 g |
| [Frame](../../../../../build/blockdiamond/study12/plates/B4-Blue-03-S12-Frame-A1-white.3mf) | White frame 01 and four half-axles 08 | 1 h 56 min | 8.48 g |
| [Lobes](../../../../../build/blockdiamond/study12/plates/B4-Blue-03-S12-Lobes-A1-blue.3mf) | Two blue 06 and two blue 07 | 2 h 47 min | 9.60 g |
| [Grip](../../../../../build/blockdiamond/study12/plates/B4-Blue-03-S12-Grip-A1-black.3mf) | Black loop 02, trigger 05 and plates 11 and 12 | 2 h 45 min | 12.24 g |
| [Guard](../../../../../build/blockdiamond/study12/plates/B4-Blue-03-S12-Guard-A1-black.3mf) | Black cover 13 with removable rails | 42 min | 1.66 g |
| **Complete kit** | **14 pieces on four plates, excluding the test** | **8 h 10 min** | **31.98 g** |

The fit sample uses the same print directions and support gap as the full parts. Both samples use black PETG. The full stem uses white PETG. Check the final joint again before glue.

The frame plate uses about 2.22 g of supports. The stem rests above a continuous support interface with a 0.20 mm gap. Clear the support under the guide fingers from the bed side. Keep the 0.70 mm relief beside each finger open. On the trigger, remove the support under both wings and inside both shallow crimp seats. Check the slide with the cover off.

## Hardware and assembly

Use two #6-32 × 2 in round-head screws and two plain hex nuts. Fit four 11 mm ID × 1 mm O-rings. The model assumes a 50.80 mm length under the head, a 7.0 × 2.65 mm head and a 7.94 × 2.90 mm nut. The nominal stack uses 47.10 mm between the seats. The screw extends 0.80 mm beyond the nut inside the recess. Omit washers.

Use four 180 mm lengths of 0.61 mm flexible beading wire and six fresh #2 crimp tubes. Use eye protection, cutters, a crimper, a hand driver and adhesive suitable for PETG.

1. **Dry fit.** Mark the stem 27.66 mm from its tip. Seat the loop to the mark by hand. Remove the loop. Check each pair of lobes and the O-rings before you crimp any wire.
2. **Upper crimps.** Use the full-size marks on page 2 of the [bench guide](../../../../../build/blockdiamond/study12/Blue-03-bench.pdf). Measure from the lobe end. Pass the wire over the saddle. Match A and B in one tube. Crimp and check for slip. Trim the short tail to 1 mm. Keep the long end.
3. **Head.** Put both 06 lobes on the screw side and both 07 lobes on the nut side. Point the studs away from each other. Fit each ring around its stud and the groove on the shaft through the curved slot. Insert the screws through plate 11, pair 06, the bridge, pair 07 and plate 12. Seat the nuts evenly. Check all four returns.
4. **Cover.** Face the A1. Mark the right end of the cool cover for the guide. After trimming, face the textured flat toward the screw heads. Check that all four windows are open. The two cuffs use the same window pattern.
5. **Catches.** Route each wire through its nearest guide hole. Keep the four wires in separate corners inside the cover. Slide the cover over the free stem end. Press only the solid cuff. Thread the trigger and fit the second cuff. Check each tooth in its own window. Keep the spiral gaps free.
6. **Lower crimps.** Hold the lobes open and the trigger underside 76 mm below the axle centers. Match the two C marks for each side in one tube. Adjust the marks for slack. Hold the trigger still. Close that pair of lobes by hand to release about 11 mm of wire. Draw the tube clear. Approach from outside the stem. Align the marks again. Crimp, check for slip and trim to 1 mm. Ease the lobes open. Repeat for the other pair.
7. **Loop last.** Hold the dry loop firmly against its seat. Try a 2 mm pull, then half travel. Stop at the first resistance. Check each lobe independently. If all four return freely, remove the loop. Apply adhesive only to the final 15 mm of the stem tip. Seat the loop to the mark. Keep adhesive away from the two pads. Let the bond cure fully. Inspect the cuffs, rings and crimps after 100 unloaded cycles and an overnight rest.

| Wire, two of each | A (mm) | B (mm) | C (mm) |
|---|---:|---:|---:|
| Inner lobe | 34.87 | 70.18 | 145.13 |
| Outer lobe | 34.81 | 70.12 | 145.19 |

## Verification and open risks

- The [stop checks](../../../../../build/blockdiamond/study12/stop-checks.json) cover 73 positions with up to 0.46 mm of relative side play. A further 0.10 mm of pull causes solid interference in all 73 cases. The nominal crimp clearance is 1.04 mm. The smallest tested gap is 0.38 mm with 0.25 mm of additional crimp movement toward the stem.
- The thumb rest cleared 20, 22, 24 and 26 mm cylindrical gauges. The measured surface of the sliced model follows the intended curve within 0.03 mm. These checks cannot predict comfort.
- The [complete assembly](../../../../../build/blockdiamond/study12/body-checks.json) cleared 47 poses. The [head](../../../../../build/blockdiamond/study12/head-checks.json) passed 235 positions with axial play and 164 insertion samples. The formed wire path gives 11.94 mm of pull over 42°. The straight path gives 11.45 mm. If a lobe stops first, release the trigger. Do not force it against the collar.
- The [sliced head](../../../../../build/blockdiamond/study12/head-paths.json) has 0.041 mm of projected clearance at the tightest stop. A small flat on each pivot hub raises the nominal ring clearance from 0.14 to 0.37 mm. Check for stringing, brim residue and drag.
- The [cover checks](../../../../../build/blockdiamond/study12/protector-checks.json) include 144 insertion positions and 112 sliced catch sections. The spacing between the docks increases from 32.20 to 44.14 mm. Including the recessed ends, the cover extends from 34.60 to 46.54 mm. Its return force, catch strength, adhesion and fatigue remain untested. Four O-rings provide the lobe return.
- Toolpaths cannot predict actual shrinkage, support scars, glue strength or crimper access. The narrowest space between the lower tube and the stem is about 1.5 mm. Keep the jaws on the outside.

## Rebuild

Use the existing [cam environment](../../../../../shared/cams/requirements.txt). Rendering needs Mitsuba 3.9 and Pillow. The Studio wrapper takes an editable project and an output directory. It must preserve positions and write the same files as the [pin plate exporter](../pin_plate.py).

```sh
M=design.products.blockdiamond.compact.revision
D=build/blockdiamond/study12
python -m "$M.model"
python -m "$M.printing" --slicer "$SLICER"
python -m "$M.upgrade" --slicer "$SLICER"
python -m "$M.checks"
python -m "$M.stop_checks"
python -m "$M.head_checks"
python -m "$M.head_checks" --slices
python -m "$M.protector_checks" "$D/slices"
python -m "$M.viewer"
python -m "$M.render" --width 1520 --spp 81
python -m "$M.bench"
python -m "$M.package"
```

Without a Studio wrapper, omit `--slicer "$SLICER"` to build only the editable projects and STLs. The toolpath checks, bench guide and kit require the local slice outputs.
