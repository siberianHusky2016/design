# Toytem Blue 1.25 V5.4.1, print and assembly plan

[Orange print report](README.md) · [A1 trigger project](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/Toytem%20V5.4.1%20Trigger%20A1.3mf) · [Blue kit](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/Toytem%20Blue%201.25%20V5.4.1%20A1.3mf) · [Blue setup sheets](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/bench.pdf) · [Assembly instructions](../../design/products/toytem/README.md)

**V5.4.1 implements four changes.** Two solid keys replace the split tabs. Both faces curve toward the wing tips. A shallow black circle frames the white logo. The frame brims stay off the grip. The spring seats, axle fit and wire routing remain unchanged. The kit uses the original alignment method without a cradle.

The CAD and slicer checks passed. [Blue print results](../2026-12-28-toytem-blue-1.25/README.md) cover the working trigger, weak return and frame cleanup.

## 1. Make the trigger easy to close

| Solid alignment keys | Curved grip and recessed logo |
|:---:|:---:|
| [![The keeper slides onto two solid keys.](blue-preview/joint.webp)](blue-preview/joint.webp) | [![The white logo sits flush with the surrounding rim.](blue-preview/rear.webp)](blue-preview/rear.webp) |

Gold highlights the two keys in the drawing. Both keys print in black as part of body 03. Each key measures 4.4 mm long and has a 0.50 mm root radius. The nominal side clearance is 0.20 mm. The sliced Blue project has 0.198 mm minimum clearance along the sampled insertion paths.

1. Use matching V5.4.1 parts 02 and 03. Keep the two separate guide pins.
2. Slide keeper 02 over the pins and both tapered keys. The seam must close by hand before tightening.
3. Fit the nut and center screw. Leave plug 16 off for the first tests.
4. Pull the center, then each wing separately. The bar must tilt freely without separation between the halves.
5. If a wing lifts or a key cracks, stop. Photograph both shoulders. Do not force the halves together.

The center screw clamps the joint. Only the black screw plug snaps into place.

## 2. Shape both faces and recess the logo

| Change | V5.4.1 design | What to inspect on Blue |
|---|---|---|
| Finger pads | The front keeps its rounded taper. The rear has a 45° transition into a 5.5 mm radius for face-down printing. | Compare both faces edge-on. Check for sag, sharp ridges and wire contact. |
| Rear logo | The Ø13 mm recess is now 0.40 mm deep. The white arcs and dot rise 0.40 mm from its floor to the rim. The center backing measures 1.325 mm. | The three white shapes must stay distinct. Check the black floor for loose strands and the outer rim for gaps. |
| Edge finish | Three one-layer brims follow the frame feet. The pin brims stay separate. The trigger and plug have no brim. | Remove the frame and pin brims. Check that the grip edges feel smooth. Before painting, mask the guide ends and sliding surfaces. |

[See the logo section before and after the extra 0.20 mm cut.](blue-preview/logo-section.png)

The first trial slice covered only about 78% of each white arc on layer one. With first-layer compensation off for the trigger group, both arcs reached 98.7%. The dot reached 98.1%. The two black backing layers covered all three shapes.

## 3. Hold the lobes while attaching the wires

Each spring sets the angle between two lobes. A pair can still turn together on the axle. On Blue, a 3° turn changes the width by only 0.04 mm but offsets the wire-hole midpoints by 1.70 mm.

1. Print the [Blue setup sheets](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/bench.pdf) on A4 at 100%. Check the 50 mm bar.
2. Fit the relaxed springs as shown on page 2. Blue rotates both seats together. The open preload remains 26°.
3. Hold both trigger pins at their upper stops. Match the open outline on page 1 with the axle centered.
4. Set 65.9 mm between crimp centers on the inner leads and 67.1 mm on the outer leads.
5. Crimp one lower loop at a time. Check both pairs again before trimming the tails. Inspect all crimps for slip and sharp strands.

## 4. Decide when to print the full kit

| A1 project | Slicer estimate | Pass condition |
|---|---|---|
| [Trigger only](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/Toytem%20V5.4.1%20Trigger%20A1.3mf) | 55 min 42 s · 9.58 g | Both shoulders seat by hand. Neither end lifts. The logo and grip finish pass inspection. |
| [Blue spring fit](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/Toytem%20Blue%201.25%20V5.4.1%20Spring%20fit%20A1.3mf) | 25 min 17 s | Both spring tabs seat by hand. The pocket rims stay intact. |
| [Full Blue kit](https://github.com/siberianHusky2016/design/blob/6115e58adaf6f113a94a6d82de628791a64ef53f/releases/toytem/v5.4.1/1.25-blue/Toytem%20Blue%201.25%20V5.4.1%20A1.3mf) | 3 h 03 min 15 s · 44.76 g | Both pairs reopen without a nudge. No wire catches, seam opens or plug loosens. |

The V5.4.1 kit included two spare springs. The first two projects were optional fit trials. From V5.4.2 onward, [standard kits](../../design/products/toytem/README.md) include only the two installed springs.

**Bench check.** Wear eye protection. Release from 2, 9 and 18 mm five times each, upright and inverted. Repeat after 100 unloaded pulls and again after an overnight rest with the trigger released. Check plug 16 after ten inversions and 100 pulls. Stop at the first crack, sharp wire end, slip or bind.

**Tabletop toy only. Never use for climbing or load support.**
