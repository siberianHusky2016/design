# Toytem Blue 1.25, next print plan

[Orange print report](README.md) · [Two-page A4 drawing](blue-review.pdf) · [Toytem assembly instructions](../../design/products/toytem/README.md)

**Start with the trigger joint.** One internal tab broke on Orange. Try the new joint on small samples, then print a complete trigger before the full Blue kit.

Keep the single screw, black plug, two guide pins, wire routes, spring geometry and axle fit. Use the smaller Blue lobes and their matching spring seats. All proposed changes still need a physical test.

## 1. Make the trigger easy to close

[![Orange split keys, proposed Blue solid keys, two curved wings and a circular logo recess](trigger-study.png)](blue-review.pdf)

The [V5.3 shoulder keys](../../design/products/toytem/parts/keyed_trigger.py) sit 21.35 mm to either side of center. Each key has two tabs. Each tab measures 5.6 mm long and 1.12 mm thick. Each tab must flex past a 0.16 mm catch. The separate hooks on plug 16 only retain the screw cover.

| Trial | Proposed design | Pass condition |
|---|---|---|
| Joint samples | Replace each pair with one solid key on body 03. Round its root, taper its tip and remove the catch from keeper 02. Compare 0.15 and 0.25 mm clearance per side in the actual print orientation. | Each sample seats by hand without sanding, whitening or cracking. Choose the smallest clearance that passes on three fresh pairs. |
| Complete trigger | Let the two keys align the halves. Let the center screw clamp them. Keep pins 14 and 15 separate. | The seam closes before tightening. Neither end lifts or rocks relative to the other half under center, left-only or right-only pulls. The whole trigger still tilts freely. |
| If a wing lifts | Try a longer flexible key with a rounded root, a gentler entry and less catch overlap. | Repeat both tests. Do not use extra screw torque to force the joint closed. |

Photograph both shoulders before and after the trial. If a tab breaks, keep the pieces to locate the fracture. A fit check in CAD cannot establish tab strength.

## 2. Shape both faces and recess the logo

**Curves.** The [current wing profile](../../design/products/toytem/parts/trigger.py) holds the rear face at 9 mm depth for bed contact. Taper both broad faces toward each wing tip. Start outside the wire holes, about 17 mm from center. Blend the rear corners into the finger pads. Preserve the central flat, the screw seat and the pin sockets.

Print a sample of one wing tip in its planned orientation. Check the first layers for unsupported edges. If the rear curve sags, use a shorter bevel under the round edge. Compare both faces edge-on and by touch. Reject a sharp lip, a stepped seam or a pad that crowds the wires.

**Logo.** Try a Ø13 mm circular field on body 03, centered across the grip at CAD Y = −85.2 mm. Recess the black background by 0.20 mm. Leave the white arcs and dot flush with the outer rim. This lets the white first layer touch the bed. Keep the front plug plain black.

The present 0.60 mm inlay leaves 1.325 mm behind it at the screw bore. Moving the entire inlay inward by 0.20 mm leaves only 1.125 mm. The [design check](../../design/products/toytem/tests/keyed_trigger.py) requires at least 1.20 mm.

1. Print a flat control and a recessed sample on the same plate.
2. Check three white layers, two solid black backing layers and the bridge across the recessed field.
3. Compare both at arm’s length under the same light. Both arcs, the dot and the circular edge must remain distinct.
4. If the field sags, try a narrow circular groove around the flat mark.
5. For a fully sunken mark, try a 6.875 mm blind bore instead of 7.075 mm. Support the first white layer. Check the remaining 0.45 mm nominal screw-tip clearance against the actual hardware.

## 3. Hold the lobes while attaching the wires

**Use a removable cradle for Blue.** Spring 06 joins lobes 09 and 08. Spring 07 joins 11 and 10. Each spring controls the angle between its two lobes. It has no anchor on frame 01. The entire pair can turn until the wires set its position.

A tighter axle adds drag. A permanent stop can limit the independent motion of the two pairs. A cradle can hold the open position during assembly and leave the mechanism unchanged.

[![A three-degree rotation barely changes the width but moves the wire holes out of line. The PDF includes both end views.](lobe-alignment.png)](blue-review.pdf)

| Blue CAD example | Width across one pair | Height difference between the two wire-hole midpoints |
|---|---:|---:|
| Open and centered | 42.30 mm | 0.00 mm |
| Same pair rotated together by 3° | 42.34 mm | 1.70 mm |

The example uses the [Blue lobe outline](../../design/products/toytem/parts/lobe.py) and [wire-hole coordinates](../../design/products/toytem/interfaces.py). It illustrates why a width gauge alone can miss a tilted pair. It is not a measurement of Orange.

### Cradle and assembly trial

1. Generate four broad stops from the open Blue profiles, one near each lobe nose. Locate the cradle on the frame neck and axle center.
2. Leave the spring turns, wires and pliers clear. Make the cradle lift off without passing a wire through it.
3. Print [page 2](blue-review.pdf#page=2) on A4 at 100%. Check the 50 mm bar.
4. Fit both spring pairs relaxed. Blue rotates both seats 108.5° clockwise from the screw end. The open preload stays at 26°.
5. Seat all four lobes against their stops. Hold both trigger pins at their upper stops.
6. Route 08 and 10 to keeper 02. Route 09 and 11 to body 03. Keep the wires outside the spirals.
7. Set 65.9 mm between crimp centers on the inner leads and 67.1 mm on the outer leads. Crimp one lower loop at a time.
8. Remove the cradle. Compare both ends with the full-size outlines before trimming the tails. Check the four wires for slack or contact.

**Proposed pass condition.** The cradle holds both pairs without hand balancing while the pliers close. After removal, the stem stays square to the axle. The midpoint between the two wire holes on each lobe sits 2.65 mm above the axle center. Aim for no more than 0.5 mm height difference within each pair. Check both outlines again after cycling. If one pair shifts, check the two lead lengths and spring seats first.

## 4. Decide when to print the full kit

| Order | Check | Proceed when |
|---|---|---|
| 1 · CAD and slice | Update the key tests for a slip fit. Keep the plug retention and logo backing tests. Run the family, motion and plate checks on the revised parts. | All sizes clear the rails, wire loops and pins through 18 mm of travel and ±11.5° tilt at mid-stroke. No new unsupported edges appear. |
| 2 · Small prints | Print the joint, wing and logo samples. Then print the complete trigger and the Blue spring-fit plate. | Both wings stay closed. The chosen logo prints cleanly. Both spring tabs seat by hand with intact pocket rims. |
| 3 · Blue kit and cradle | Save the exact A1 project. Inspect the sleeve brim and tall-part clearance. Keep the unrelated gate and axle B off this plate. | The sleeve stands straight, all four lobes rotate freely and the axle retains its 0.80 mm total design play. |
| 4 · Return and finish | Use one matched spring pair. Record its material. Test before paint and again after the paint dries. Fit the plug after the joint passes. | Both pairs return without a nudge. The wires clear the rails. The paint stays intact, the seam stays closed and the plug stays flush. |

**Bench check.** Wear eye protection. Use the assembled toy without a load. Release from 2, 9 and 18 mm five times each, upright and inverted. Repeat after 100 pulls. Repeat again after an overnight rest with the trigger released. Check the plug after ten inversions and 100 pulls. Stop at the first crack, sharp wire end, slip or bind.

Record both end views, a side view of the grip and close-ups of the keys. Log any hand adjustment needed during crimping. Keep the spring material constant for comparisons. Orange alone does not settle the difference between PLA and PETG.

**Tabletop toy only. Never use for climbing or load support.**
