# Toytem Blue 1.25, print and assembly

**The trigger works. The lobes sometimes stop short of fully open.** The builder was happy with the earlier fixes. The [44.5° trial](#spring-return) tests a replacement pair on the existing Blue head.

| [![Blue from the plug side](photos/IMG_2894.jpg)](photos/IMG_2894.jpg) | [![Blue from the logo side](photos/IMG_2895.jpg)](photos/IMG_2895.jpg) | [![Nut end of the axle and edge of the frame](photos/IMG_2896.jpg)](photos/IMG_2896.jpg) |
|:---:|:---:|:---:|
| Plug side | Logo side | Axle and frame |

[Spring trial](#spring-return) · [Trigger and frame](#trigger-and-frame) · [Lobe comparison](#why-red-looks-different) · [Original feedback](#what-i-said)

## Spring return

**[Two Blue springs only · pre-sliced A1 file](trials/blue-44.5/Toytem-Blue-44.5-A1.gcode.3mf)** · [Editable project](trials/blue-44.5/Toytem-Blue-44.5-A1.3mf) · [Setup PDF](trials/blue-44.5/Toytem-Blue-44.5-setup.pdf) · [First layer](trials/blue-44.5/First-layer.png) · [Print settings](trials/blue-44.5/Read-me.txt)

The A1 estimate is 12 min 26 s and 1.65 g of blue PETG. This plate contains only 06 and 07. Use the 0.4 mm nozzle and textured PEI. Map project filament 1 to blue PETG. For this experiment, turn off bed leveling, flow calibration and timelapse.

The builder reports weak return near the open stop. The photos show a crimp close to a blue spiral and a wire tail past another crimp. They cannot establish contact or drag.

| [![Cable paths across the head](photos/IMG_2897.jpg)](photos/IMG_2897.jpg) | [![Both springs and the four treads](photos/IMG_2898.jpg)](photos/IMG_2898.jpg) | [![Crimp in front of a spring and wire tail at the far end](photos/IMG_2899.jpg)](photos/IMG_2899.jpg) |
|:---:|:---:|:---:|
| Check wire tails | Compare both pairs | Check the crimp through the stroke |

The [trial pair](../../design/products/toytem/spring_trial.py) changes the free spiral and increases preload from 26° to 44.5°. The 0.975 × 3.40 mm strip has 2.553 turns with variable pitch. The lobe pockets, axle, wire lengths and 18 mm stroke stay the same.

| Center pull | V5.4 spring | Trial spring | Change |
|---:|---:|---:|---:|
| 0 mm, open | 0.453 N | 0.688 N | +51.7% |
| 2 mm | 0.683 N | 0.876 N | +28.3% |
| 9 mm | 1.351 N | 1.452 N | +7.5% |
| 18 mm | 2.955 N | 2.988 N | +1.1% |

The [model](../../design/products/toytem/parts/spring.py) assumes 1.7 GPa and two springs. It excludes friction, gravity, print variation and PETG creep. The predicted peak bending strain is 1.185%, close to the project’s 1.2% design limit. The minimum gap between turns is 0.634 mm.

The trial passed 533 motion checks and 241 collision poses. The spring stayed at least 0.596 mm inside the lobe span. Against the released Blue toolpaths, the projected clearances were 0.220 mm at the hub and 0.227 mm at the tab.

### Spring print result

**Finished · 28 Dec 2026, 18:00:49 MST.** The A1 reported 27 of 27 layers and no errors. The camera showed both blue springs on the bed. Fit and return remain untested.

The Mac sent one copy of the [verified slice](https://github.com/siberianHusky2016/design/blob/ee27b9d81815911861279cac803bb7669284372f/print-log/2026-12-28-toytem-blue-1.25/trials/blue-44.5/Toytem-Blue-44.5-A1.gcode.3mf) at 17:49 MST. The first layer started at 17:55 MST. The A1 used navy blue PETG Basic from A3. Bed leveling, flow calibration and timelapse were off.

**Bench test · Pending**

1. Wear eye protection. Check each lead for slack, sharp tails and contact with a spring or guide.
2. Check that both trigger pins reach the upper stops. Check for drag at the axle, rails and slots.
3. Compare the two unwired lobe pairs separately. If one sticks, check its bore, spring seats and running clearance first.
4. Fit the new pair together. Use 06 at the screw end and 07 at the nut end. Seat the tabs by hand.
5. Use the 44.5° guide for this pair only. Never add preload to the old springs. Use fresh tubes for any new crimps.
6. Release from 2, 9 and 18 mm five times each, upright and inverted. Both pairs must open without a nudge.
7. Repeat after 100 unloaded cycles and an overnight rest with the trigger released. Stop at any bind, crack, slip or permanent set.

## Trigger and frame

[Logo-up trigger project](trials/Toytem%20logo-up%20trigger%20A1.3mf) · [Frame cleanup project](trials/Toytem%20Blue%2001%20Stem%20cleanup%20trial%20A1.3mf)

| [![Plate texture and recessed white mark](photos/IMG_2900.jpg)](photos/IMG_2900.jpg) | [![Diagonal lines around the textured black plug](photos/IMG_2901.jpg)](photos/IMG_2901.jpg) | [![Rough bands along the two lower legs](photos/IMG_2902.jpg)](photos/IMG_2902.jpg) |
|:---:|:---:|:---:|
| Logo on textured PEI | Preferred diagonal finish | Residue on both legs |

**Trigger · Works.** The builder reports that the earlier problems are resolved. The current logo prints against the bed. Flipping body 03 puts its keys and wing tips against the plate. The [trial](../../design/products/toytem/trigger_trial.py) puts the logo on the upward face of keeper 02 instead. The slice shows the preferred 45° lines around the recess. The three white layers finish at 9.0 mm.

**Finish · Not printed yet.** Use the trial halves together. Insert the nut into logo keeper 02. Insert the screw and plug 16 into keyed body 03. Check the nut slot and screw seat for sag. Check the seam and both wing pulls before fitting the plug.

**Frame · Not enough clearance.** The first layer clears the brim. The wider second layer overlaps it along both feet and the head. That overlap can leave a fringe. The [trial](../../design/products/toytem/stem_trial.py) keeps the same frame and replaces long contact strips with small pads. It also increases the gap above the rail supports from 0.20 to 0.28 mm.

[![Sliced paths at one eye. Total projected brim overlap drops from 52.69 to 2.93 square millimeters.](Stem-brim-comparison.png)](Stem-brim-comparison.png)

**Cleanup · Not printed yet.** Check for lifting at each foot and sag under the rails and arch. Compare the residue on the lower legs after removal. The 94% decrease applies to projected overlap. Removal force remains unknown.

## Why Red looks different

All three sizes share the [lobe builder](../../design/products/toytem/parts/lobe.py), bore and cable geometry. Each has a separate [arc, heel and window layout](../../design/products/toytem/specs.py). The printed [Red V4.1](../2026-12-26-toytem-v4.1-red/README.md) already had the square corner. Red V5.4.2 added 0.40 mm at two points near the spring pocket and had deeper grooves. The printed [Orange V5.3](../2026-12-27-toytem-v5.3-orange/README.md) matches the current Orange lobe meshes.

[![The widest point on Red is 10.30 mm below the axle. Blue and Orange measure 2.65 and 1.75 mm.](Lobe-comparison.png)](Lobe-comparison.png)

At 18 mm of centered travel, the [cable model](../../design/products/toytem/motion.py) turns each inner lobe 66.25° and each outer lobe 65.31° on all three sizes. Blue changes span by only 14.02 mm. The actual travel of this print was not measured.

### V5.4.3 follow-up

**Not printed yet.** The [four Red lobes](trials/Toytem%20Red%201.50%20V5.4.3%20-%204%20rounded%20lobes%20A1.3mf) now have a rounded nose. The widest point moved from 10.30 to 2.20 mm below the axle. Use matching V5 springs. The gray line shows the old contour.

[![Blue, rounded Red and Orange at the same scale. The old Red corner extends below the new curve.](Rounded-Red.png)](Rounded-Red.png)

| Red span | V5.4.2 | V5.4.3 |
|---|---:|---:|
| Open | 52.20 mm | 52.20 mm |
| 9 mm pull | 40.37 mm | 45.21 mm |
| 18 mm pull | 31.94 mm | 31.94 mm |

Only the four Red lobe meshes changed. The head cleared the guide by at least 6.487 mm across 241 collision checks. The spring stayed at least 0.603 mm inside the lobe span.

The 44.5° Blue experiment uses one pair on a separate plate. The logo-up trigger remains a separate trial. Neither change affects the standard kits.

## Print history

| | |
|---|---|
| Inspection | 28 Dec 2026, Mountain time. The builder supplied nine photos and identified the spring material as PETG. |
| References | [Blue V5.4.1 handoff](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/Toytem%20Blue%201.25%20V5.4.1%20A1.3mf) and [V5.4.2 release](https://github.com/siberianHusky2016/design/blob/87d193bb4d00d72a40515bdfe350180661e13e0f/releases/toytem/v5.4.2/1.25-blue/Toytem%20Blue%201.25%20V5.4.2%20A1.3mf). Both have the same installed geometry. V5.4.2 omits the two spare springs. |
| Original kit | The Mac launched the Blue V5.4.1 kit at 16:02 MST on 27 Dec. The kit assigned the springs to white. |
| First blue pair | The Mac launched 06 and 07 separately in navy blue PETG at 11:35 MST on 28 Dec. These were the original 26° V5.4.1 springs. |
| New blue pair | The [44.5° pair](#spring-print-result) finished on 28 Dec. The bench check is pending. |
| Source chat | Dev VM · `01a2bf17-5047-7842-b63a-abea592f55f1` “Improve spring reset and stem cleanup” |
| Printer history | Mac · `01a2b4ff-f934-7d80-993a-b78580deb6f7` “Check printer connection” |
| Other trials | The [logo-up trigger and frame](../../design/products/toytem/README.md#blue-print-trials) remain separate from the spring job. |

**Tabletop toy only. Never use for climbing or load support.**

## What I said

> Printed the blue cam. Lets do some reflections:
>
> 1. All previous identified problems are addressed, I am overall satisfied.&#x20;
> 2. The lobes:&#x20;
>    1. SInce this is the smallest size, it does not rotate as much as the others. So this spring is not nearly powerful enough, especially near the neutral position. It has problem resetting. We need to make the spring much more powerful (espicially this is PETG spring)
> 3. The trigger
>    1. it works well. But I like the texture on the non-logo side than the logo side. Can we, in the future, print it inverted so the logo side has the nicer texture?
> 4. The stem
>    1. It was difficult to separate it from the filler, and the sideways auroa like filaments are really difficult to remove. Can we do something about that?
> 5. As an additional question, I realized the printed Red totem had a different lobe shape than the other two, Just want to confirm all of our current iteration of totem designs share the same lobe shape right?
