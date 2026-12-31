# BlockDiamond B4 Blue .3, Study 11 print and partial assembly

**Assembly stopped at the dry fit.** The stem tip needed sanding. The thumb loop felt bulky, the lobes looked too thin and the routing plate rocked on the stem. The first spiral cover tangled on the printer. The builder chose to stop before wiring the cam. Trigger travel and lobe return remain untested on a complete assembly.

[Study 12 improvement plan and revised parts](../../design/products/blockdiamond/compact/revision/README.md) · [Cover retry](#spiral-cover-retry) · [Print history](#print-history) · [Original feedback](#what-i-said)

| [![Whole cam in the box with the wedge, a long screw and one lobe loose](photos/IMG_2917.jpg)](photos/IMG_2917.jpg) | [![Ragged white material on the stem inside the empty wedge pocket](photos/IMG_2918.jpg)](photos/IMG_2918.jpg) | [![Four cable ports on the blue guide and the exposed white stem above the trigger](photos/IMG_2923.jpg)](photos/IMG_2923.jpg) |
|:---:|:---:|:---:|
| 2917 · Partial assembly | 2918 · Stem at the wedge pocket | 2923 · Guide and trigger, cover off |

## Findings and plan

These numbers follow the builder’s [nine comments](#what-i-said). The dimensions below describe the printed **Study 11 design** in CAD. **Study 12 · Not printed yet.** The last column gives the physical check for each change.

| # | What happened | What the design tells us | What to check on Study 12 |
|---|---|---|---|
| 1 | **Failed.** The cover became a tangle with no recognizable base. | Nine separate strips started on the bed. Early lift is plausible. The exact cause is unknown. | Print the cover alone on two removable rails. Watch the first three layers and check each gap after trimming. |
| 2 | The builder sanded the frayed stem tip to fit it into the loop. | The notched end printed last on a 135.85 mm upright part. The photos cannot separate print damage from fitting marks. | Dry-fit the new solid, tapered tip. The tip must seat by hand without sanding, splitting or rocking. |
| 3 | The broad triangular socket dominated the thumb loop. | The 31 mm socket held a screw, hex nut and sliding wedge. The thick section reached 13.05 mm front to back. | Try the curved loop with a short glue socket and no wedge or screw. Check thumb clearance. Look for movement at the socket after the adhesive cures. |
| 4 | The lobes looked too narrow. | Each tread was only 2.80 mm wide along the axle. The 36 mm opening is a different dimension. | Compare the wider treads edge-on. Turn each lobe separately and check both stops. |
| 5 | The builder disliked the separate spacers. Two outer bushings went missing. | Four inner bushings, four spacers and four outer bushings sat on two printed axles. | Fit each pair directly over the smooth printed axle sections. Their shoulders set the wire gap. Check side play, O-ring seating and clearance for all four wires. |
| 6 | The builder has 2 in screws. | The photographed head uses printed split axles. The loose screw in 2917 was outside the head. | Check two #6-32 × 2 in screws as cores inside the printed axles. Measure under the head and check nut engagement. The lobes must stay free with the ends seated. |
| 7 | The routing plate felt shaky and weak. | A split pin held the guide on the stem. The estimated 0.12 mm pin travel did not measure rocking of the whole plate. | Check the one-piece guide and stem for sag or rough support marks. Feed a 0.61 mm wire through each of the four ports. |
| 8 | Neither end of the cover had a secure connection. | The original shallow seats relied on adhesive at both faces. They could locate a cuff but could not lock it in place. | Check the catches at both ends while pulling and releasing. Check that neither cuff slips and that the turns stay clear of the stem and wires. |
| 9 | The builder found the trigger acceptable. | The grip was on the stem. The photos show no trigger cables. | Keep the grip shape. Check movement first on the bare stem, then with the cover and cables installed. |

### CAD comparison at the same scale

| Study 11 · Intended assembly | Study 12 · Revised prototype |
|---|---|
| [![Screw and wedge in the broad fork, blue guide and narrow lobes](Study-11.webp)](Study-11.webp) | [![Curved open loop, one-piece white stem and wider lobes](Study-12.webp)](Study-12.webp) |

Both images show CAD assemblies. The photos record the actual stopping point. See the [new axle arrangement](Study-12-pair.webp) and [bench checks](../../design/products/blockdiamond/compact/revision/README.md#verification-and-open-risks).

### Follow-up design requests

The [current prototype](../../design/products/blockdiamond/compact/revision/#trigger-stop-thumb-platform-and-cover-sockets) adds a trigger stop, a thumb platform and two windows in each end of the cover. The original dry fit did not test these changes.

[![Stop at full pull, rounded thumb platform and dedicated cover sockets](Study-12-details.png)](Study-12-details.png)

### Head and guide

| [![Edge view of three thin blue lobes, white bushings and the black guide pin](photos/IMG_2919.jpg)](photos/IMG_2919.jpg) | [![Two exposed split axle tips on the unfinished side of the head](photos/IMG_2920.jpg)](photos/IMG_2920.jpg) | [![View across the central bridge, lobe hubs and exposed ends of the axles](photos/IMG_2921.jpg)](photos/IMG_2921.jpg) | [![Black end plate fitted at one end, with a fourth lobe lying in the box](photos/IMG_2922.jpg)](photos/IMG_2922.jpg) |
|:---:|:---:|:---:|:---:|
| 2919 · Pin and tread widths | 2920 · Open side | 2921 · Gaps at the hubs | 2922 · End plate side |

**Additional observations from Codex.** Thin lips project from the guide edge and a white bushing in [2919](photos/IMG_2919.jpg) and [2921](photos/IMG_2921.jpg). A strand hangs from the trigger tip in [2923](photos/IMG_2923.jpg). Check for loose plastic near the bearing faces and cable holes before assembly. The unfinished head cannot establish whether the end plate sits square or the lobes bind.

**Assembly check.** The old guide could slide out of the way for crimping once the pin was out. The new one stays fixed. Check jaw access with the loop off. Finish the six crimps and check all four returns before bonding the thumb loop. Stop if a lead catches, a ring climbs off its seat or a cuff lifts.

## Spiral cover retry

Part 13 surrounds the cables between the guide and the trigger. Four separate O-rings return the lobes. The reported printing failure affected **the cover**.

[![Study 11 first layers at the same scale. Two removable rails join all nine strips on the retry.](First-layer.png)](First-layer.png)

The retry kept the working turns unchanged. It moved the part to the center of its own plate, joined both edges with trim rails and slowed the first layer from 15 to 10 mm/s. The sliced contact area grew from 126.8 to 487.6 mm². All nine strips shared one base.

**Retry result pending.** At 20:46 MST the A1 had reached layer 6 of 71 without a visible tangle. Parts of the bed were obscured. The seven inspection photos show no installed cover. They do not establish how the retry finished or how the rails came off.

## Print history

All times use Mountain time (UTC−7). The A1 had a 0.4 mm nozzle and textured PEI. Times and weights are **full-plate slicer estimates**. The first estimate includes parts that only ran on the recovery plate. Do not add the rows to estimate consumption.

| Local date and time | A1 project on the dev VM | Estimate | Last known result |
|---|---|---|---|
| 29 Dec 2026, 15:43 | [Full kit, 28 pieces](../../build/print-jobs/b4-blue-03-snap-guide/B4-Blue-03-Snap-Guide-A1.3mf) | 6 h 39 min · 28.81 g | The printer paused after the four blue lobes and guide were complete. The builder repaired the printer and kept all five blue parts. |
| 30 Dec, 15:34 | [Recovery, 23 black and white pieces](../../build/print-jobs/b4-snap-guide-recovery/B4-Recovery-A1.3mf) | 4 h 55 min · 22.33 g | The cover tangled. The builder later reported that the job was done. The photos show the stem, loop, trigger and part of the head assembled. |
| 30 Dec, 20:36 | [Cover 13 alone with trim rails](../../build/print-jobs/b4-protector-retry/B4-13-Protector-Retry-A1.3mf) | 40 min 15 s · 1.53 g | Started in black PETG. [Last observation](#spiral-cover-retry) at layer 6. |
| 30 Dec, 21:17 | [Two replacement outer bushings 10](../../build/print-jobs/b4-10-outer-bushings/B4-10-Outer-Bushings-x2-A1.3mf) | 17 min · 0.29 g | Prepared in white PETG. No launch confirmed in the source chat. |

The [Study 11 guide](../../design/products/blockdiamond/compact/snap-guide.md) at `0eb25c9` records the snap guide, printed axles and screw-and-wedge loop. The A1 projects and sliced files are local build outputs. [Checksums](SHA256SUMS) identify the exact copies. The recovery plate kept the original geometry and omitted the five blue parts.

- **PETG Basic** · Navy blue A3 for the guide and four lobes. Black A4 for the loop, wedge, two guide pins, axles, end plates, trigger and spiral. White A2 for the stem, bridge, bushings and spacers.
- **Inspection** · Seven photos on 30 Dec 2026 at 22:25–22:26 MST. Feedback at 22:33 MST.
- **Print setup and recovery** · Dev VM · `01a2c059-e91c-7381-9c99-0861819c7bb5` “Review cam print setup”
- **Inspection and revision** · Dev VM · `01a2ca97-07e9-7b73-b816-6b09be43762e` “Improve blue cam print design”

**Tabletop souvenir only. Never use for climbing or load support.**

## What I said

**30 Dec · Recovery request**

> Print partially finished (blue lobes and routing plate done).
> But printer broke and job paused.
> I fixed printer.
> Can you give me another plate, without blue parts.

**30 Dec · Cover failure and follow-up**

> printing of the spring protector (next to trigger) failed, it is a tangled mess. How should we print it next to avoid it?

> its entirely non-existance, just a tangled mess of filament. Base is not even visible

**30 Dec · Missing parts**

> I lost two white pieces (10 in the image above)
> Can you prepare another print

**30 Dec · Assembly feedback**

> This is a printing experiment report for the blue cam. Log this in the log directory with other reports
>
> 1. [Review cam print setup · devvm](codex://threads/01a2c059-e91c-7381-9c99-0861819c7bb5?hostId=remote-ssh-codex-managed%3Adevvm) As per stated in the chat log, the initial attempt at printing the spring failed. We need a better base
> 2. The tip of the stem that goes into the thumb loop is frailed, i needed to sand it to fit it in
> 3. Thumb loop: wayyy to blocky bulky. Make it much slimmer and natural and curvy like the real thumb loop. What contributes to the bulkiness is the use of the screw. Remove it. Just let the stem insert into the thumb loop. make the coupling tight and I will glue it
> 4. The lobes. Wayyy too narrow. Make it much wider
> 5. I do not like the spacers for the lobes. Consult the toytem/mildcountry design, of how the lobe fit right onto the axel
> 6. Consider the 2 inch screws I have. Are those useful for using for the axel? If so we can use them
> 7. The connection of the routing place connects to the stem with a small insert. It is shakey and weak. Consider how can we make the routing plate one piece with the stem? Can we print support to the stem in order to do that?
> 8. The spring shaped cover had no way of connecting to the trigger or the routing place. In real life, we need some kind of connection to secure it on both ends.&#x20;
> 9. Trigger is okay I guess
>
> Let me know if you spot any additional concerns. I intentionally did not finish assembling. I stopped due to dissapointment.&#x20;
>
> Give me an improvement plan and implement it. Show me the iterated product and describe what fixes were taken to address each concern.
