# Black Diamond Camalot Z4 .3

[3D model](Z4-0.3.glb) · [Offline comparison](../../../build/blockdiamond/z4/index.html) · [Dimensions and sources](dimensions.json) · [Product photo](../photos/Z4-0.3.jpg) · [Head photo](../photos/Z4-0.3-head.webp)

This reference shows the standard blue .3 with four lobes, two axles and a released trigger. The model uses the midpoint of the axles as its origin. The GLB stores distances in meters.

**Never climb on the souvenir.** This study describes the appearance of the cam. It cannot predict motion, fit or strength.

## Compare the shapes

1. Open the local comparison in a browser.
2. Select **Photos** and **Head**. Select **Overlay** to fade between the photo and the model.
3. Close the photos. Select **Stem** to compare the Z4 sleeve with the B4 spiral.
4. Use the menu above **BlockDiamond B4** to switch between [Study 09](../../../design/products/blockdiamond/square/) and [Study 08](../../../design/products/blockdiamond/bars/).
5. Select **Dimensions**. Select a row to see the same measurement on both models.

The main view keeps both models at the same scale. The axle midpoints stay aligned as the camera moves. The photo views use approximate camera angles.

| Released geometry | Z4 reference | B4 studies 08 and 09 |
| --- | ---: | ---: |
| Open span across lobes | 22.6 mm | 46.1 mm |
| Head width across axle ends | 30.7 mm | 54.4 mm |
| Trigger width | 48.0 mm | 67.4 mm |
| Axles to center of trigger envelope | 70.1 mm | 74.4 mm |
| Axles to bottom of thumb loop | 186.0 mm | 168.6 mm |
| Total height without sling | 195.6 mm | 188.9 mm |

Both columns use mesh dimensions. The B4 head extends farther above the axles, while its thumb loop ends closer to the axles. The two differences partly cancel in the total height.

## What sets the scale

[Black Diamond](https://s3-us-west-2.amazonaws.com/catsy.865/M13581_G_Camalot-Z4-IS-WEB.pdf) gives a full width range of 12.4–22.6 mm and a separate operational range of 13.4–20.1 mm. The released model uses the 22.6 mm maximum.

The [HowNOT2 chart](https://hownot2.com/pages/cam-chart) supplies the head width, lobe thickness, nominal cam angle and distances along the body. [Needle Sports](https://www.needlesports.com/Catalogue/Climbing/Rock-Trad-Climbing/Cams/Black-Diamond-Camalot-Z4) lists 29 mm for the head. The model uses the 30.7 mm value from HowNOT2 across the outer rivet faces. The sources do not specify identical measurement points.

The axle pitch, cable paths, sleeve section, trigger shape and sling folds come from photographs. No physical sample or factory CAD was available. The .3 mark reads upright with the sling at the top, as in the product photo.

## Check or rebuild

Use Python 3.12 from the repository root. The comparison uses the fixed reference and the existing B4 exports. If a B4 export is missing, run the corresponding assembly generator first.

```sh
python -m pip install -r shared/cams/requirements.txt mapbox-earcut==2.1.0 Pillow==13.0.0
python -m design.products.blockdiamond.bars.cam
python -m design.products.blockdiamond.square.cam
python references/cams/BlackDiamond/check.py
python references/cams/BlackDiamond/compare.py
```

The comparison also works with Study 08 alone. The viewer contains both photos, the available models and all browser code. The local output is `build/blockdiamond/z4/index.html`.

The [check](check.py) reads the GLB and compares five landmarks with the upright product photo. The axle row and sling end set a single scale. The pixel differences include perspective, cable flex and uncertainty about hidden edges.

For a deliberate reference revision, run `python -m references.cams.BlackDiamond.model`. Inspect the new GLB before you update the checksum in [the catalog](../commercial.json). The [generator](model.py) uses mesh utilities from the Friend study. It reads no souvenir geometry.
