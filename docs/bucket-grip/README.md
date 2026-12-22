# Bucket grip V2

**Leave the bucket handle attached.** Lift the open grip onto it from below. Two wide nylon ties wrap around the outside after the grip is seated. Four rounded finger rests sit between the ties.

![V2 installed under the original handle. The two blue ties close at the top, clear of the fingers.](installed.webp)

## Parts and printing

Use one printed grip and two **7.6 × 225 mm nylon cable ties**. The model uses the dimensions of the [HellermannTyton T120S](https://www.hellermanntyton.com/products/cable-ties-inside-serrated/t120s/111-12819), with a 1.6 mm thick strap. The blue straps and black handle in the illustrations are separate from the printed part.

| V2 part | Bambu Studio project | STL | PETG | Total estimate |
| --- | --- | --- | ---: | ---: |
| 1 · Fit sample, 22 mm | [Open 3MF](../../prints/bucket-grip/01%20Fit%20sample.3mf) | [STL](../../prints/bucket-grip/01%20Fit%20sample.stl) | 10.7 g | 33 min |
| 2 · Full grip, 126 mm | [Open 3MF](../../prints/bucket-grip/02%20Bucket%20Grip.3mf) | [STL](../../prints/bucket-grip/02%20Bucket%20Grip.stl) | 72.1 g | 2 h 48 min |

Choose one file format per part. Open the 3MF as a project and slice it before printing. Keep the supplied orientation on one end, 100% scale, in millimetres. The full part stands 126 mm tall.

- Bambu P1S, 0.4 mm nozzle, Generic PETG, textured PEI plate.
- 0.20 mm layers, six walls, six top and bottom layers, 40% gyroid, no supports.
- Back seam toward the open slot. First-layer elephant foot compensation 0.05 mm. The full grip has a 6 mm outer brim.

**Try the sample first.** It reproduces one end of the grip, including a complete strap groove. Centre its groove about 51 mm from the middle of the handle with the taller edge facing the middle. The 15 mm channel should slide over the 14 mm raised edges and seat without spreading. Lay an unlocked tie around the outside to check that it fits between the shoulders. This sample checks local fit. Use the full part to check the curve and finger spacing.

## Install on the bucket

| 1 · Line up from below | 2 · Wrap around the outside |
| --- | --- |
| ![The open grip below the black handle. Move it directly upward.](open.webp) | ![Section through an end groove. The tie surrounds the original black handle and the orange saddle.](cut.webp) |

1. Empty the bucket. Remove the print brim and smooth any burrs. Swing the attached handle upright.
2. Hold the grip with the four finger rests facing down. Centre the slot under the widest bulge. Push straight up until the original handle rests evenly on the curved floor. Check for rocking before adding ties.
3. Wrap each open tie around both pieces in an end groove. Keep the lower strap centred and flat. Close it over the black handle with the locking head away from the fingers. Snug the two ties evenly by hand. Check that neither can slide down the taper or off the end, then trim the tails flush.
4. Swing the handle down and back up to check clearance. Test with the empty bucket and then a light load close to the ground. Stop if the grip shifts, cracks or rocks, if a strap walks out of its groove, or if the handle binds.

## How it carries

Your fingers press the grip upward against the original handle, which still attaches to the bucket. The straps retain the grip when you release it. The new design removes the internal strap tunnels. At the centreline there is at least 12.3 mm of printed section beneath the handle across the finger span, including the shell and infill.

**The assembly has no verified 20 lb rating.** The tie manufacturer's tensile specification applies to the tie alone. CAD checks confirmed a clear upward path for a modelled 14 mm handle and both projects sliced without warnings. Physical fit, comfort, strap retention and load capacity remain untested.

## Fine-tuning

| Channel | Finger rests |
| --- | --- |
| ![Curved open slot seen from above](alone.webp) | ![Four shallow finger rests between the two strap grooves](under.webp) |

Open [Bucket Grip.scad](../../designs/bucket-grip/Bucket%20Grip.scad) in OpenSCAD. Change **part** to **Fit sample** or **Grip**, render with F6, then export an STL.

- The slot leaves 0.5 mm on each side of the measured handle. Adjust **side_clearance** in 0.1 mm increments and reprint the sample if needed. Leave the slicer scale at 100%.
- **finger_pitch** defaults to 20.5 mm, giving 82 mm for four fingers. Changing the pitch also moves the strap grooves and changes the overall length. **finger_depth** defaults to 3.4 mm of relief from the underlying curve. Reduce it if the ridges press into your fingers.
- The open top accommodates the 32 mm crown and the 15 mm arms. The 150 mm **inner_radius** is estimated from the photograph. To refine it, mark two points on the inner arc 100 mm apart in a straight line. Measure the rise A in millimetres from their connecting line to the middle of the arc. Set the radius to 1250/A + A/2. The supplied model expects about 8.58 mm rise.
