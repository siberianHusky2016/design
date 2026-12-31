# Lessons from the prints

Read this before starting a design or preparing a plate. Each lesson links to the print that taught it.

## Design

- **Check how the elastic stays in place during assembly.** The [GRIGRI fitting pin](2026-12-31-grigri-pretzl/README.md#fitting-pin-and-handle) slipped out and broke before the cam could take over. Check the band at each step, including before the cover goes on.
- **Check a pinned guide for rocking.** The [B4 Blue .3 guide](2026-12-30-blockdiamond-b4-blue-03/README.md#head-and-guide) felt loose even with the pin installed. Pin travel alone cannot predict how much the plate will move.
- **Do not use thin printed snaps in the stem.** They broke twice, first [a leg](2026-12-24-mildcountry-v2.1-blue-3-first-stem/README.md), then [the socket](2026-12-25-mildcountry-v2.1-blue-3-complete/README.md). A solid key with a 2 in screw [worked the first time](2026-12-25-mildcountry-v2.2-gold-2/README.md).
- **Check axle fit and end plate seating separately.** On [Red #1](2026-12-26-mildcountry-v2.5-red-1/README.md), the axles fit smoothly but one plate tilted. Compare all four projections on the bare bridge. Check both hooks at each tip after assembly.
- **If a part must touch, design it to touch.** Eight support pads passed every CAD check and [never reached the lobes](2026-12-25-mildcountry-v2.2-gold-2/README.md).
- **Recess any marking that matters.** A marking made only of a second color [disappears](2026-12-25-mildcountry-v2.2-gold-2/README.md) when the part is printed in one color.
- **Lettering on the plate side needs contrast.** On textured PEI, [red on red is unreadable](2026-12-23-cam-d-22n-red/README.md) and [black on blue is clear](2026-12-23-mildcountry-v2-blue-3/README.md). The current clip uses 0.64 mm strokes. A 0.40 mm logo on the Toytem cover was [barely visible](2026-12-26-toytem-v4.1-red/README.md).
- **Loose covers need a real catch.** Friction posts with 0.07 mm of grip [fall out](2026-12-26-toytem-v4.1-red/README.md).
- **Fit the spring tab by hand.** Hammering the tab into the [Red inner lobe](2026-12-26-toytem-v4.1-red/README.md) cracked the pocket wall. Replace a damaged lobe.
- **Check the last 2 mm of return.** A 0.90 mm strip [returned Red fully](2026-12-26-toytem-v4.1-red/README.md). [Blue sometimes stalls](2026-12-28-toytem-blue-1.25/README.md#spring-return) near the open stop. Check each pair and the wire paths separately.
- **Check the trigger joint before wiring.** One of the four [Orange shoulder tabs](2026-12-27-toytem-v5.3-orange/README.md#findings-and-plan) broke during assembly. The plug has its own hooks. Check each wing separately with the plug off.
- **Align each lobe pair to the frame.** On [Orange](2026-12-27-toytem-v5.3-orange/README.md), the spring fit smoothly but the unwired pair could turn as a unit. Compare the wire holes and the open outline at both ends of the axle.

## Slicing and printing

- **Keep fragile posts clear of supports.** The [GRIGRI cover and cam](2026-12-31-grigri-pretzl/README.md) looked good face up. On the black chassis and handle, that choice put the posts inside supports. Support removal damaged the posts.
- **Count separate first-layer strips on a spiral.** The [B4 Blue .3 cover](2026-12-30-blockdiamond-b4-blue-03/README.md#spiral-cover-retry) tangled with nine narrow strips on the bed. Two trim rails joined them into one base for the retry. Final adhesion and cleanup remain open.
- **Check the brim in the sliced axle paths.** After two reported failures, the [axle B reprint](2026-12-27-toytem-v5.3-orange/README.md#print-history) used a 3 mm brim and wider tip supports. V2.7 applies those settings to both MildCountry axles. Check adhesion on the first print.
- **Check the second layer above each brim.** The wider [Blue frame](2026-12-28-toytem-blue-1.25/README.md#trigger-and-frame) overlaps the brim despite a clear first layer.
- **Check the brim on each group.** The [small white parts](2026-12-24-mildcountry-v2.1-blue-3-first-stem/README.md) inherited a 6 mm brim from the upright stem. The fringe was hard to remove.
- **Check both the support base and the release gap.** [Black Oxide](2026-12-22-toytem-red-oxide/README.md) supports were hard to remove. After the [Gold failure](2026-12-25-mildcountry-v2.2-gold-2-first-plate/README.md), a [retry](2026-12-25-mildcountry-v2.2-gold-2-retry/README.md) with wider, denser bases and the same 0.25 mm top gap finished.
- **Save the exact project sent to the printer.** The combined Blue #3 plate [lost its black lettering](2026-12-24-mildcountry-v2.1-blue-3-first-stem/README.md). The Toytem plate [packed parts 1.6 mm apart and lost three of them](2026-12-26-toytem-v4.1-red-overnight/README.md).
- **Keep delicate parts away from everything else.** Leave at least 4 mm around the springs, and print them separately from the clip. The slicer predicted six minutes saved. The [reprint](2026-12-26-toytem-v4.1-red-springs/README.md) took an estimated 50 minutes.
- **Lay parts so the layers run along the load.** The [upright stem](2026-12-24-mildcountry-v2.1-blue-3-first-stem/README.md) had its layers across the thin legs, and one snapped.
- **Keep supports off surfaces that slide or show.** They left the [axle](2026-12-25-mildcountry-v2.2-gold-2/README.md) and [one face of the stem](2026-12-25-mildcountry-v2.1-blue-3-complete/README.md) rough.
- **Look at the sliced preview in color before starting.** The missing clip lettering was visible there.

## Working method

- **Follow a finding until a print settles it.** Clip lettering was reported [too slim](2026-12-21-cam-d-first-red/README.md), then [too thick](2026-12-23-mildcountry-v2-blue-3/README.md). The [orange clip](2026-12-25-cam-d-orange-white/README.md) used thinner strokes locally. The stock project still printed [thick letters](2026-12-26-toytem-v4.1-red-overnight/README.md) the next day.
- **Tie the shopping list to one exact version.** Two design chats running at once led to [2 in screws for a head that needed 3 in](2026-12-23-mildcountry-v2-blue-3/README.md).
- **If a joint fails, try a small piece first.** The V2.1 sample had a 20-minute estimate. The [two-color replacement](2026-12-25-mildcountry-v2.1-blue-3-complete/README.md) had a 1 h 57 min estimate. The socket chipped during assembly. The sample alone cannot rule out damage during assembly.

## Still open

Check these on the next print.

| Model | Question | From |
|---|---|---|
| GRIGRI | Do the posts print intact without supports? Do both bands stay seated and return the parts to their stops after 100 cycles and an overnight rest? | [Contour Face-Up](2026-12-31-grigri-pretzl/README.md#findings-and-plan) |
| BlockDiamond | Does the stem seat without sanding? Do both cover ends stay attached, and do the wider lobes move independently after wiring? | [B4 Blue .3](2026-12-30-blockdiamond-b4-blue-03/README.md#findings-and-plan) |
| MildCountry | Do the lobes lean without the pads? Do all four rings stay in their grooves after 100 pulls and overnight rest? | [Red #1](2026-12-26-mildcountry-v2.5-red-1/README.md#what-to-check) |
| MildCountry | Do both collars seat by hand without sanding? Do the end plates sit square with all eight hooks open? | [Axle checks](2026-12-26-mildcountry-v2.5-red-1/V2.6-PLAN.md#2-find-the-cause-of-the-tilt) |
| MildCountry | Do both trigger faces feel curved? Do both fingers clear the wire tails through the full pull? | [Trigger trial](2026-12-26-mildcountry-v2.5-red-1/V2.6-PLAN.md#1-curve-both-trigger-faces) |
| Toytem | Does the logo-up keeper match the preferred texture and still close by hand? | [Blue trigger](2026-12-28-toytem-blue-1.25/README.md#trigger-and-frame) |
| Toytem | Do both lobe pairs stay aligned after crimping against the open outline? | [Blue alignment trial](2026-12-27-toytem-v5.3-orange/BLUE-PLAN.md#3-hold-the-lobes-while-attaching-the-wires) |
| Toytem | Do the three small sets of brim pads hold the frame flat and separate cleanly? | [Blue frame](2026-12-28-toytem-blue-1.25/README.md#trigger-and-frame) |
| Toytem | Does the 44.5° pair seat by hand and reopen from 2 mm after 100 cycles and overnight rest? | [Blue spring return](2026-12-28-toytem-blue-1.25/README.md#spring-return) |
| Cam D | Do the 0.64 mm letters match the front? | [Orange clip](2026-12-25-cam-d-orange-white/README.md) · [Red retry](2026-12-26-toytem-v4.1-red-springs/README.md) |
