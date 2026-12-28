# BlockDiamond B4 · Concealed return

**Study 02 is a moving CAD concept. No parts from this revision have been printed. Never use a souvenir for climbing or support.** The [earlier seven print projects](README.md) build the exposed version. They cannot build this design.

[Interactive model](../../../build/blockdiamond/concealed/index.html) · [Motion](../../../build/blockdiamond/concealed/motion.mp4) · [Comparison](../../../build/blockdiamond/concealed/art/comparison.png) · [Close-up](../../../build/blockdiamond/concealed/art/detail.png)

## What changes

Only four short lead sections remain visible between the lobes and the blue shoulder. The long cable runs disappear inside the stem. The four blue posts and their projecting lobe pins are gone.

The [real Z4](https://blackdiamondequipment.com/products/camalot-z4) changes stiffness when the trigger is pulled. In [Black Diamond’s patent](https://patents.google.com/patent/US11083934B2/en#description), short retraction wires 162 connect the lobes to a coupler. Cables 174 run inside the slotted sleeve 178. Springs 144 reopen the lobes at the axles. The patent does not establish a particular amount of axial sleeve stretch on the retail cam.

The B4 keeps the helical sleeve as the working return spring. A rounded surface on the underside of each lobe bears on one roller. Closing the lobes rolls these surfaces over the wheels and drives their shared carriage down. The spring pushes the carriage up on release. Each cable stays in tension during an ideal return. No cable needs to push.

## Cable path

The outer lobe ports now face inward. The inner ports face outward. This puts the two leads on each side in the gap between the lobes. The leads enter the blue shoulder, converge in four separate curved passages and pass through a smooth liner inside the spring. They spread around the stem nut before reaching the finger bar. The black trigger skirt covers the lower guide. Its recessed underside covers the four stop barrels.

The concept needs four individual 6 mm rollers on short pins and a thin metal spacer over the center screw. It retains the three #6-32 × 2 in screws in the geometric model. The lower ends use provisional single-line stops. The earlier crimp template does not apply.

| Quantity | Concealed study |
|---|---:|
| Overall length, open | 208.64 mm, up 19.00 mm |
| Lobe rotation | 46° |
| Trigger travel | 16.19 mm |
| Spring length, open to closed | 27.00 to 23.09 mm |
| Spring compression | 3.91 mm |
| Cable / passage diameter | 0.61 / 1.10 mm |
| Liner OD / sleeve ID | 8.80 / 9.60 mm |
| End gap under liner at full pull | 0.59 mm |
| Trigger skirt overlap at full pull | 0.61 mm |

## What the checks establish

[The sweep](../../../build/blockdiamond/concealed/checks.json) covers 47 nominal assembly positions with all four modeled cable paths. The complete wire centerlines vary by about 0.05 mm. The four roller contacts also passed 564 individual probes across three lobe positions along each axle. The animation prescribes the motion and assumes rolling contact. It does not predict drag or return speed.

### Before a full print

1. Make a split, openable guide sample with one full cable path. The model currently shows the closed channel envelope. Choose the part seams, fasteners and nut access before generating print meshes.
2. Pass the actual wire through it before attaching the end stops. Check the two bends and the moving liner junction under tension. The nominal radial clearance is only 0.245 mm.
3. Test one lobe, one wheel and its axle under spring load. Check whether the roller spins, slides or jams. The roller pins need positive retention. The common carriage also needs a reliable anti-rotation feature.
4. Test a shoulder and liner with all four lines. Check unequal tension, skirt contact, roller lift and wire wear. Check that each stop stays secure. Do not reuse the previous cable marks.

The tapered guide and the lower shroud add length and diameter. Keep the black sleeve and blue collar for the .3. Orange PLA is the chosen visual substitute for yellow on a future single-axle .2. The orange viewer setting changes only the finish.

## Rebuild

Use the [B4 environment](README.md#rebuild) from the repository root. The comparison uses the exposed build’s open GLB. The final two commands require the optional render and browser dependencies.

```sh
python -m design.products.blockdiamond.concealed
python -m design.products.blockdiamond.concealed_checks
python -m design.products.blockdiamond.concealed_view
python -m design.products.blockdiamond.compare_shell --spp 81
python -m design.products.blockdiamond.concealed_demo
```
