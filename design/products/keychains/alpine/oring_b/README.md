# Alpine O-ring B

**Experimental keychain only. Never use it for climbing or load support.**

[Interactive comparison](Alpine-oring-B.html) · [3D model](Alpine-oring-B.glb) · [Assembly guide](Alpine-oring-B-assembly.pdf)

An 11 mm inside diameter O-ring with a 1 mm cross section wraps around the axle groove and two pegs.
A squeeze moves the pegs apart. The rubber pulls them together as the grips reopen.
The groove diameter is 9.2 mm. Each peg center is 8.5 mm from the axle center.

The released body measures **38.2 × 41.8 × 13.6 mm** without the keyring.
Use one #6-32 × 3/8 in round-head screw and one matching plain hex nut.

## Choose a print

| For your build | A1 project | Individual STLs | Estimated time | PETG |
| --- | --- | --- | ---: | ---: |
| First build | [All seven parts](Alpine-oring-B-A1.3mf) | [Full set](Alpine-oring-B-A1.zip) | 43 min 32 s | 4.62 g |
| Spare parts | [Parts 01, 04 and 05](Alpine-oring-B-parts-01-04-05.3mf) | [Spare set](Alpine-oring-B-parts-01-04-05.zip) | 26 min 44 s | 2.22 g |

The spare set contains the grooved rear sleeve and both inner lobes. The full plate already includes these parts.

1. Use the saved orientation, a 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. Check the groove and the peg lips for rough edges. Replace any worn or cut O-ring.
3. Follow the [assembly guide](Alpine-oring-B-assembly.pdf). Use smooth thread to clear the second peg. Remove the thread before use.
4. Test each grip separately, then both together. Check that each pair of lobes opens fully.
5. If the rubber rolls out of the groove, slips off a peg or catches on an edge, stop.

## Inspect the mechanism

Select **Compare** to see the rubber loop and [Single’s printed spiral](../single/README.md) at the same scale.
Select **Inside** to inspect the red O-ring. Select **3D view** for the complete assembly.

| Grip position | Mean O-ring stretch |
| --- | ---: |
| Both released | 9.9% |
| One fully pressed | 15.6% |
| Both fully pressed | 20.1% |

The model assumes uniform stretch and constant rubber volume. Actual return force, friction and wear still need physical tests.

## Checks and rebuild

The CAD checks cover 841 grip combinations, the assembly sequence, the peg lips and axial play.
The groove wall measures 1.10 mm at the pilot bore. The minimum straight bearing contact on the rear inner lobe is 1.00 mm.
The centered 20 mm split ring clears the grips throughout the modeled axial travel. A tilted ring can obstruct a grip.

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt). Run these commands from the repository root.
The viewer builds both mechanisms from their CAD files. The print check compares each spare with its counterpart on the full plate.

```sh
python -m design.products.keychains.alpine.oring_b.check
python -m design.products.keychains.alpine.oring_b.insertion
python -m design.products.keychains.alpine.oring_b.retention
python -m design.products.keychains.alpine.oring_b.make
python -m design.products.keychains.alpine.oring_b.guide
python -m design.products.keychains.alpine.oring_b.viewer
```
