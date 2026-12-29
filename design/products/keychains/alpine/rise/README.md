# Alpine Rise

**Experimental keychain only. Never use it for climbing or load support.**

[Compare the motion](Alpine-rise.html) · [Assembly guide](Alpine-rise-assembly.pdf) · [3D model](Alpine-rise.glb)

Two tilted oval cams replace the round pegs on the inner lobes of [Alpine O-ring B](../oring_b/README.md).
The rubber contacts different points on each oval as the grips move.
When the grips open, the ring loses tension. The changing contact geometry increases its leverage enough to raise the estimated opening torque.

Select **Compare** and press **Release both** from full squeeze. Drag **Reset** to inspect any position.
Select **Inside** to see the dashed lines from the axle to the upper contact points.
Select **3D view** for the complete keychain. The animation shows the mechanism at each angle. It does not predict reset speed.

## Print options

| Build | A1 project | STLs | PETG | Estimated time |
| --- | --- | --- | ---: | ---: |
| Complete keychain | [Seven parts](Alpine-rise-A1.3mf) | [Full set](Alpine-rise-A1.zip) | 4.69 g | 43 min 44 s |
| Upgrade from O-ring B | [Parts 04 and 05](Alpine-rise-parts-04-05.3mf) | [Replacement pair](Alpine-rise-parts-04-05.zip) | 1.64 g | 21 min 06 s |

The released body measures 38.2 × 41.8 × 13.6 mm without the keyring.
Use one 11 mm ID × 1 mm rubber O-ring, one #6-32 × 3/8 in round-head screw and one matching plain nut.

1. For an O-ring B upgrade, replace both inner lobes together. Keep B’s rear sleeve with the 9.2 mm groove.
2. If you have the original O-ring version with a 10 mm groove, use the full Rise kit.
3. Keep the saved orientations, 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
4. Remove burrs from the oval rims. Follow the [assembly guide](Alpine-rise-assembly.pdf) to route the rubber with two temporary thread loops.
5. Press each grip separately, then both together. Check for sticking when the lobes start to open and near the stops.
6. If the ring rolls off, wears or loses tension, stop. Inspect the contact faces and replace damaged rubber.

## Return torque

The right oval measures 4.90 × 2.70 mm and tilts 8° counterclockwise in the released front view.
Its center is 3.50 mm right of the axle and 7.50 mm above it. The opposite lobe carries its mirror image.

| Both grips | Fully squeezed | Halfway open | Fully open |
| --- | ---: | ---: | ---: |
| O-ring B torque per grip | 1.94 N·mm | 2.13 N·mm | 1.65 N·mm |
| Rise torque per grip | 1.70 N·mm | 2.61 N·mm | 2.96 N·mm |
| Rise mean stretch | 29.8% | 26.5% | 21.8% |
| Rise contact radius | 8.66 mm | 9.21 mm | 9.71 mm |
| Rise effective lever arm | 1.90 mm | 3.20 mm | 4.28 mm |

The contact radius measures the distance to the point where the upper rubber strand leaves the oval.
The effective lever arm accounts for the pull from both strands on that oval.

Rise starts with less opening torque than B. It finishes with more torque and holds the ring at higher tension at rest.
B has 9.9% mean stretch at rest. Rise has 21.8%, which can increase wear and relaxation.

The [calculation](band.py) assumes uniform stretch, constant rubber volume and an illustrative Young’s modulus of 5 MPa for both designs.
It differentiates elastic energy with respect to the combined grip angle. Friction, local bending, hysteresis and aging can change the actual return.
Physical fit, return and durability remain untested.

## Rebuild and check

The checks cover 841 grip combinations, contact geometry, the torque curve, assembly, axial play and a centered 20 mm split ring.
The viewer uses the [O-ring B model](../oring_b/Alpine-oring-B.glb). The print check compares the [B meshes](../oring_b/Alpine-oring-B-A1.zip).
Use the [cam dependencies](../../../../../shared/cams/requirements.txt). Run these commands from the repository root.

```sh
python -m design.products.keychains.alpine.rise.check
python -m design.products.keychains.alpine.rise.insertion
python -m design.products.keychains.alpine.rise.retention
python -m design.products.keychains.alpine.rise.make
python -m design.products.keychains.alpine.rise.guide
python -m design.products.keychains.alpine.rise.viewer
```
