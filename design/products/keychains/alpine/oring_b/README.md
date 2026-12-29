# Alpine O-ring B

**Experimental keychain only. Never use it for climbing or load support.**

[Interactive comparison](Alpine-oring-B.html) · [3D model](Alpine-oring-B.glb) · [Assembly guide](Alpine-oring-B-assembly.pdf)

Version B moves each O-ring peg 0.75 mm farther from the axle and reduces the groove diameter from 10.0 to 9.2 mm.
The longer arms give the rubber more leverage. The smaller groove keeps the stretch at rest close to the [original design](../oring/README.md).

Both designs measure **38.2 × 41.8 × 13.6 mm** with the grips open, without a keyring.
Both use one 11 mm ID × 1 mm rubber O-ring, one #6-32 × 3/8 in round-head screw and one plain #6-32 nut.

## Choose a print

| For your build | A1 project | Individual STLs | Estimated time | PETG |
| --- | --- | --- | ---: | ---: |
| First build | [All seven parts](Alpine-oring-B-A1.3mf) | [Full set](Alpine-oring-B-A1.zip) | 43 min 32 s | 4.62 g |
| Upgrade from the original O-ring version | [Parts 01, 04 and 05](Alpine-oring-B-parts-01-04-05.3mf) | [Upgrade set](Alpine-oring-B-parts-01-04-05.zip) | 26 min 44 s | 2.22 g |

**Replace all three parts together.** Part 01 carries the revised groove. Parts 04 and 05 carry the pegs.
Parts 02, 03, 06 and 07 are identical to the original O-ring parts.

1. Use the saved orientation, a 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. Check the groove and the peg lips for rough edges. Replace any worn or cut O-ring.
3. Follow the [assembly guide](Alpine-oring-B-assembly.pdf). Use smooth thread to clear the second peg. Remove the thread before use.
4. Test each grip separately, then both together. Check that each pair of lobes opens fully.
5. If the rubber rolls out of the groove, slips off a peg or catches on an edge, stop.

## Inspect the change

Select **Compare** to see the two mechanisms at the same scale. Move the slider to change both grip angles.
Select **Inside** for a larger view of Version B. Select **3D view** for the complete assembly.
The red loop represents the rubber O-ring.

| Modeled result | Original | Version B |
| --- | ---: | ---: |
| Distance from axle center to peg center | 7.75 mm | 8.50 mm |
| Groove diameter | 10.0 mm | 9.2 mm |
| Mean stretch at rest | 9.5% | 9.9% |
| Mean stretch with one grip fully pressed | 13.7% | 15.6% |
| Mean stretch with both grips fully pressed | 17.0% | 20.1% |
| Added ring length over a full squeeze | 2.83 mm | 3.84 mm |
| Ideal energy added over a full squeeze | 1.30 mJ | 1.97 mJ |

The [energy estimate](check.py) assumes uniform stretch, constant volume and a 5 MPa Young’s modulus for both rings.
It excludes friction, rubber aging, bending around the pegs and energy loss on release.
The actual return force and wear still need physical tests.

## Checks and rebuild

The CAD checks cover 841 grip combinations, the assembly sequence, the peg lips and axial play.
The groove wall measures 1.10 mm at the pilot bore. The minimum straight bearing contact on the rear inner lobe is 1.00 mm.
The centered 20 mm split ring clears the grips throughout the modeled axial travel. A tilted ring can obstruct a grip.

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt). Run these commands from the repository root.
The build uses the [original assembly](../oring/Alpine-oring.glb) and its [STLs](../oring/Alpine-oring-A1.zip) for comparison.

```sh
python -m design.products.keychains.alpine.oring_b.check
python -m design.products.keychains.alpine.oring_b.insertion
python -m design.products.keychains.alpine.oring_b.retention
python -m design.products.keychains.alpine.oring_b.make
python -m design.products.keychains.alpine.oring_b.guide
python -m design.products.keychains.alpine.oring_b.viewer
```
