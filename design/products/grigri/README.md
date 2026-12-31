# GRIGRI · Reference, desk model and keychain · V3

**For the current orange desk model, use [V4.1](v4/).** It uses two elastic returns and three #6-32 × 1 in screws. [Print kit](../../../releases/grigri/v4/) · [Assembly guide](../../../releases/grigri/v4/Bench.pdf)

[Compare in 3D](../../../releases/grigri/v3/grigri.html#compare) · [Reference GLB](../../../releases/grigri/v3/Reference.glb) · [Clip check](../../../releases/grigri/v3/grigri.html#clipped) · [Assembly guide](../../../releases/grigri/v3/bench.pdf) · [Print files](../../../releases/grigri/v3/)

**Never use either print for climbing, belaying, rappelling or load support.** The display clip holds the cover shut. A solid web blocks the rope path.

[![From left to right at the same scale, the blue digital reference, the blue desk model and the orange keychain.](../../../releases/grigri/v3/compare.png)](../../../releases/grigri/v3/grigri.html#compare)

## Compare the three models

The [blue D014BA02 product photo](https://www.petzl.com/dw/image/v2/BLQG_PRD/on/demandware.static/-/Sites-petzl-master-catalog/default/dw1aeb22e4/media/product/D014BA02-GRIGRI_LowRes_068Tx00000I6N6TIAV.jpeg?sh=1100) shows a brake hand above the axle and a climber below. A curved rope runs across the raised bridge, with **GRIGRI** between the two arcs. The [open view](https://www.petzl.com/dw/image/v2/BLQG_PRD/on/demandware.static/-/Sites-petzl-master-catalog/default/dw933dacfe/media/product/D014BA02-GRIGRI-focus-1_LowRes_068bK000011SMVxQAO.jpeg?sh=960) also shows the two attachment eyes.

| Version | Face and construction |
| --- | --- |
| [Digital reference](../../../releases/grigri/v3/reference.png) | Curved sheet, rolled lip, pressed collar, spun rivets, engraved graphics and the English warning on the photographed blue version |
| [Desk model](../../../releases/grigri/v3/desk.png) | Connected PRETZL lettering in an oval on the silver cam, visible through the curved window in the blue cover |
| [Keychain](../../../releases/grigri/v3/mini.png) | Tapered lip, single-line GRIGRI engraving, curved cam window, rounded triangular eye and raised rear grip |

The [reference](reference.py) uses 28 named meshes. Its closed envelope measures 103 × 60 × 44 mm. The [Vertical Museum’s 2019 specimen](https://www.verticalmuseum.com/Classic/Belay/LeverBelayPages/LeverBoxBelay0626.php#anchorVersionB) supplied the dimensions. The [engraving paths](markings.py) follow the photograph. The model omits serial numbers and certification marks. Surface contours and hidden geometry are estimates. The static study has no working internals or print project.

Open the [offline viewer](../../../releases/grigri/v3/grigri.html) in a browser. Keep the GLB, print files and PDF in the same folder. Select **Compare** and choose the desk model or keychain. Select **Wipe** and drag the divider to compare profiles. Both views rotate together. For the miniature, switch between actual size and equal height.

## Check the cover attachment

**For a V3 desk model, replace only part 06.** The [engraved cam](../../../releases/grigri/v3/06%20Cam.stl) has [joined PRETZL lettering inside an oval](../../../releases/grigri/v3/cam-detail.png). The [two-color A1 project](../../../releases/grigri/v3/06%20Cam-PRETZL-A1.3mf) fills the engraving with gray PETG, as shown in the viewer. Keep both volumes together. The saved orientation puts the letters on the print bed.

For V2, the [upgrade](../../../releases/grigri/v3/Desk-V2-upgrade.zip) contains 01 Chassis, 06 Cam and 08 Cover. The other seven STL files match V2 byte for byte. Reuse the screws, nuts, spring, O-ring and fitting pin. The V1 mechanism is incompatible.

1. Close the cover. Check that the two rounded triangular holes line up.
2. Pass a small accessory carabiner through both plates. If the nose or gate binds, stop.
3. Close the gate. Check that the cover stays shut while the cam and handle move.
4. Remove the clip before you open the cover.

The common opening measures 17.7 × 15.3 mm. The [CAD check](clip.py) uses a straight 12 mm gauge and a curved 10 mm gauge with a 20 mm bend radius. Minimum clearances are 0.85 and 0.84 mm respectively. With a centered 10 mm bar, the cover turns about 2.4° before contact. A different nose, bend or gate can change the fit. The [example clip](../../../releases/grigri/v3/clipped.png) is visible under **Clip cover** in the viewer. It is separate from the print files.

## How the gearless release works

[Petzl’s technical notice](https://www.petzl.co.jp/download/pdf/ifu/D014BA.pdf) describes the cam action under tension and the handle release. The [standard GRIGRI product page](https://www.petzl.com/gb/en/operators/products/belay-devices-with-cam-assisted-blocking/grigri/GRIGRI_OPE_a2mw0000002a0uIAAQ.html) describes a 3:1 mechanical advantage. That figure does not specify a fixed ratio between the two angles.

[Patent drawings 2 through 4b](https://patentimages.storage.googleapis.com/2e/a7/94/fe3c829197b079/EP2301631B1.pdf#page=8) show the handle pivot on the cam. A pin on the handle bears against a shoulder on the frame. The [English description](https://patents.google.com/patent/US20110073417A1/en) explains how the pin moves from the frame to the cam for direct drive.

V3 retains the moving pivot, printed pin and two stops from V2. The model approximates the sequence in the patent. The actual production angles and force ratios remain unknown.

[![The folded handle travels with the cam. The orange handle pin then meets the green shoulder and finally the silver stop.](../../../releases/grigri/v3/motion.gif)](../../../releases/grigri/v3/grigri.html#release)

### Try the motion

Open the [viewer](../../../releases/grigri/v3/grigri.html) in a browser. Keep the print files and PDF in the same folder. Select **Release**, then **Play motion**. The rear cutaway hides the grip to show its pin and spring.

1. Set **Cam** to 40° with the handle folded. The handle pivot follows the cam.
2. Move **Handle on cam** toward 135°. The orange pin swings freely until it touches the green shoulder.
3. Continue to 174°. The pin pushes against the shoulder and moves the cam back to about 14°.
4. Keep the handle at 174°. Move **Cam** to 0°. The pin leaves the shoulder, and the silver stop carries the handle and cam together.
5. Return the handle to 0°. Select **O-ring** to inspect the other return.

These angles describe the toy. The contact angle depends on the starting cam position. With the cam already at rest, the handle unfolds without a release stroke. A fingertip provides resistance in the desk test. Never insert a rope.

The cover still swings through 135°. The cam now stops at 40° so the pin approaches the correct side of the shoulder. The model uses a solid pin in place of the floating ring in the patent. The model does not reproduce real braking forces or belay technique.

[![Open desk model. The handle pivots on the long end of the silver cam.](../../../releases/grigri/v3/open.png)](../../../releases/grigri/v3/grigri.html#open)

## Choose a print

Use PETG, a 0.4 mm nozzle and textured PEI. Keep the saved orientations and layer heights. Only the projecting grip needs supports.

| Print | A1 project | STL | Estimated time | PETG |
| --- | --- | --- | ---: | ---: |
| Desk model · 103 × 60 × 44 mm | [Three plates](../../../releases/grigri/v3/Desk-A1.3mf) | [Nine parts and fitting pin](../../../releases/grigri/v3/Desk-STL.zip) | 4 h 32 min | 58.3 g |
| Replacement cam · flush PRETZL mark | [Silver and gray](../../../releases/grigri/v3/06%20Cam-PRETZL-A1.3mf) | [Engraved version](../../../releases/grigri/v3/06%20Cam.stl) | 59 min | 11.8 g |
| Keychain · projecting grip · 18.92 mm thick | [Three colors with supports](../../../releases/grigri/v3/Mini-projecting-A1.3mf) | [One solid](../../../releases/grigri/v3/Mini-projecting.stl) | 2 h 44 min | 33.0 g |
| Keychain · compact grip · 13.4 mm thick | [Three colors](../../../releases/grigri/v3/Mini-A1.3mf) | [One solid](../../../releases/grigri/v3/Mini.stl) | 1 h 51 min | 21.4 g |
| Keychain · compact grip · 13.4 mm thick | [One color](../../../releases/grigri/v3/Mini-single-A1.3mf) | [One solid](../../../releases/grigri/v3/Mini.stl) | 42 min | 5.5 g |

The standard kit prints a silver cam with the lettering and oval recessed 0.60 mm. For the two-color cam, omit 06 from the silver plate and print the replacement project instead.

Bambu Studio 02.09.02.65 sliced all seven plates. Times include startup. Material estimates include purge. Allow extra time for manual plate changes. Physical fit, spring return and durability remain untested.

### Print the keychain

For an orange and white PLA front with a black PETG back, use the [two-piece sliding lock](mini_lock/). The [assembly viewer](../../../releases/grigri/v3/Orange-lock/Assembly.html) shows the three studs and the catch. The one-piece versions below use PETG throughout.

[Inspect both grips and the sliced layers in 3D](../../../releases/grigri/v3/Mini-3D.html) · [Download the projecting grip GLB](../../../releases/grigri/v3/Mini-projecting.glb)

**The projecting grip version measures 44.29 × 25.80 × 18.92 mm without the ring.** Each dimension is 43% of the [103 × 60 × 44 mm reference](#compare-the-three-models). The compact version keeps the same length and width.

[![Side views of the earlier 16.60 mm Mini, the revised 18.92 mm Mini and the reference at 43% scale.](../../../releases/grigri/v3/mini-proportions.png)](../../../releases/grigri/v3/grigri.html#wipe-mini)

- **Projecting grip.** The black handle extends 5.4 mm behind the rear plate and 1.2 mm past the cam housing. The silver cam spans 6.0 mm between the two plates. The flat section of the orange cover is 1.2 mm thick.
- **Compact grip.** The handle rises 2.6 mm above a recessed plate. The grip and the other rear pads rest on the bed. This version needs no supports.

The [color comparison](../../../releases/grigri/v3/mini-colors.png) shows the front, back and both sides at the same scale. Each color covers a similar share of each view, within 1.3 percentage points of the digital reference. The comparison groups the markings with the parts beneath them.

[![Two views of the projecting grip, its channel and the three silver pivots.](../../../releases/grigri/v3/mini-handle.png)](../../../releases/grigri/v3/Mini-projecting.glb)

The projecting grip uses 71 layers at 0.20 mm and 47 layers at 0.10 mm. The compact grip uses 44 layers at 0.20 mm and 46 layers at 0.10 mm. Both grips are fixed. Each STL contains one solid.

1. Clean the plate. Keep the grip on the bed.
2. For three colors, keep the graphite, silver and orange PETG volumes together.
3. For the projecting grip, leave the bed supports on.
4. After the print cools, remove the supports under the plate and cam housing.
5. Check the handle channel and the eye for support material.
6. Fit a separate 20 mm split ring through the eye.

The eye measures 8.0 × 6.9 mm. The viewer shows a separate ring with 1.25 mm wire. The print dimensions exclude the ring. The sliced paths keep all six GRIGRI letters separate. Check the lettering and ring fit on the first print.

### Desk model returns

- **Cam.** The [Alpine O-ring B design](../keychains/alpine/oring_b/band.py) supplies the 11 × 1 mm loop and its contact geometry. The moving peg stretches the ring around a 9.2 mm axle. Mean extension rises from 9.9% to 17.7% as the cam turns.
- **Handle.** A single loop around that axle cannot provide a consistent return through 174°. A separate [PETG spiral](spring.py) winds around the moving sleeve. The strip measures 0.64 × 3.4 mm. The tapered key in part 04 gives it 18° of preload. The print files contain the relaxed spring. The viewer shows the installed shape.

The [Toytem Blue print](../../../print-log/2026-12-28-toytem-blue-1.25/README.md#spring-return) sometimes stalled near the open stop. This spring also has little torque near rest. Gravity can oppose the return when the model is upright.

### First assembly

Use the [illustrated guide](../../../releases/grigri/v3/bench.pdf). V3 needs two M3 × 25 mm button head screws and one M3 × 16 mm button head screw. Add three plain M3 nuts and one O-ring with an 11 mm inside diameter and a 1 mm cross section.

- Use the 16 mm screw at the center of the cam.
- Fit the cam first. Remove the blue fitting pin after the short peg enters the loop.
- Seat the spring tab in the handle. Keep the hub plate parallel as you lower its key into the spring notch. If the hub lifts or the spring buckles, stop.
- Check the return with the model flat. Open the handle slowly and release it. Check the last 2 mm after short and full pulls. Repeat after 100 cycles and an overnight rest.

## Checks and rebuild

Use Python 3.12 from the repository root. The [model](model.py) contains the contact geometry. The [print generator](printing.py) sets the part orientations and colors.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design.products.grigri.check
python -m design.products.grigri.make
```

The checks cover 56,457 pin positions, 101 cam and cover positions, 59 handle positions and all six stops. The centered split ring has 1.16 mm clearance in the CAD model. The spring calculation covers 193 positions from the free shape through full travel and 33 steps of key insertion.

The model predicts 1.06% peak bending strain, 0.36 mm minimum turn spacing and 0.31–3.31 N mm of return torque. The minimum modeled clearance on the key ramp is only 0.057 mm. The calculations exclude friction, creep, fatigue, print variation and local stresses at the anchors.

The build writes the GLB, viewer and print files to `build/grigri/v3/`. The following optional commands generate the PDF, motion preview and studio images. For an existing Chromium installation, set `CHROMIUM_BIN` to the executable path and skip the browser installation. The motion preview also needs FFmpeg on the path or in `FFMPEG`.

```sh
python -m pip install playwright mitsuba==3.9.1
python -m playwright install chromium
python -m design.products.grigri.guide
python -m design.products.grigri.motion
python -m design.products.grigri.render
```

The renders go to `build/grigri/v3-renders/`. After any geometry change, slice each project with the saved layout. Check that the spring strip prints continuously on all 17 layers.
