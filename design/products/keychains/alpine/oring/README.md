# Alpine O-ring

**Experimental keychain only. Never use it for climbing or load support.**

[Interactive model](Alpine-oring.html) · [Assembly guide](Alpine-oring-assembly.pdf) · [A1 print project](Alpine-oring-A1.3mf) · [Seven STLs](Alpine-oring-A1.zip) · [3D model](Alpine-oring.glb)

One rubber O-ring replaces the printed spiral in [Alpine Single](../single/README.md).
The ring runs around the groove on the rear axle half and one short peg on each inner lobe.
A squeeze moves the two pegs apart. Tension in the ring pulls the pegs together and opens the lobes.
If you press only one grip, the other pair rests against its stop.

The body measures **38.2 × 41.8 × 13.6 mm** with both grips open, without the keyring.
The A1 trial slice estimated **43 minutes and 4.62 g of PETG** for the seven printed parts.

## Hardware

| Quantity | Part | Dimensions in the model |
| --- | --- | --- |
| 1 | Rubber O-ring | 11 mm inside diameter, 1 mm round cross section, 13 mm outside diameter |
| 1 | #6-32 × 3/8 in round-head screw | 9.525 mm under the head, 7 mm head diameter, 2.65 mm head height |
| 1 | Plain #6-32 hex nut | 7.94 mm across the flats, 2.90 mm thick |

The O-ring has the same nominal dimensions as the rings in the [MildCountry kit](../../../mildcountry/build.py).
A short length of smooth thread helps with assembly. Remove the thread before use.
The new axle halves and inner lobes have different contact surfaces from Alpine Single. Keep the two sets of parts separate.

## Inspect the mechanism

Select **Inside** to see the rubber loop in red. Hold **Left**, **Right** or **Squeeze both**.
Select **Compare** to see the rubber loop and the printed spiral at the same scale.
Select **3D view** for the complete keychain. The comparison requires a browser with built-in stream decompression.

## First print

1. Keep the saved orientations, 0.4 mm nozzle and 0.20 mm layers. Leave supports off.
2. After the plate cools, remove the brims. Check the axle groove and both short pegs for burrs.
3. Follow the [assembly guide](Alpine-oring-assembly.pdf). Fit the screw and nut in the two axle halves before the full assembly.
4. Use the thread to hold the loop open while you lower the right grip into place. Remove the thread.
5. Check that the O-ring sits below both peg lips and in the axle groove, without a twist.
6. Press each grip separately, then both together. Check that the lobes return fully and the screw stays seated.
7. If the rubber rubs, rolls out of the groove or slips off a peg, stop. Replace worn or cut rings.

## Model checks

The CAD checks cover 841 grip combinations. The calculated mean stretch increases with either grip throughout its 28° travel.

| Grip position | Mean O-ring stretch |
| --- | ---: |
| Both released | 9.5% |
| One fully pressed | 13.7% |
| Both fully pressed | 17.0% |

The calculation assumes uniform stretch and constant rubber volume. It does not predict local strain or return force.
Rubber hardness, surface friction, creep and print tolerances can affect the return.

The modeled gap between a peg tip and the opposite lobe reaches 0.80 mm at maximum axial play.
The modeled cord diameter stays above 0.92 mm. Rubber can compress, so retention still needs a physical test.
The centered 20 mm keyring clears the grips in the model. A tilted ring can obstruct a grip.
Physical fit, wear and return remain untested.

## Rebuild

Use Python 3.12 with the [cam dependencies](../../../../../shared/cams/requirements.txt).
The comparison uses the [Single model](../single/Alpine-single.glb). Run these commands from the repository root.

```sh
python -m design.products.keychains.alpine.oring.check
python -m design.products.keychains.alpine.oring.insertion
python -m design.products.keychains.alpine.oring.retention
python -m design.products.keychains.alpine.oring.make
python -m design.products.keychains.alpine.oring.viewer
python -m design.products.keychains.alpine.oring.guide
```
