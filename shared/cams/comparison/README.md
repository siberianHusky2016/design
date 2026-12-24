# Compare cam shapes

**Never use a printed cam for climbing or load support.** These static models show appearance only.

Open the [comparison viewer](../docs/comparison.html) in a browser with WebGL. The file includes the models and product photos. It works offline.

| Reference | Print designs | Geometry and sources |
| --- | --- | --- |
| [Wild Country Friend #2](../../../references/cams/WildCountry/Friend-2.glb) | [MildCountry V2 silver wire](../docs/comparison.html#friend-2) · [V2 cord kit](../docs/comparison.html#friend-2-cord) | [Friend notes](../../../references/cams/WildCountry/dimensions.json) |
| [Totem Cam 1.50 Red](../../../references/cams/Totem/Totem-1.50.glb) | [Toytem #1–3](../docs/comparison.html#totem-2) | [Totem notes](../../../references/cams/Totem/dimensions.json) |

Each family has one fixed reference. The viewer opens with the **MildCountry V2 Gold #2 silver-wire prototype**. Select **Cord kit** for the original twin-axle V2 design. Both versions have three sizes. The [single-axle Legacy kits](../../../cams/MildcountryLegacy/README.md) stay separate.

The size selector changes only the print design. A matching color or number does not imply equal dimensions.

| Reference beside the print | Product photo beside the reference |
| --- | --- |
| [![Friend and MildCountry V2](../renders/friend-comparison.jpg)](../docs/comparison.html#friend-2) | [![Wild Country photo and reconstruction](../renders/friend-reference.jpg)](../renders/friend-reference.jpg) |
| [![Totem and Toytem](../renders/totem-comparison.jpg)](../docs/comparison.html#totem-2) | [![Totem MT photo and reconstruction](../renders/totem-reference.jpg)](../renders/totem-reference.jpg) |

## Friend #2 and MildCountry V2 Gold #2

![Friend and V2 Gold at true scale from the side](../renders/friend-v2-true-scale.png)

The gold outer lobes, black inner lobes, four leads and thumb loop give V2 a similar outline. The largest differences appear in the side view. The V2 trigger and the head extend farther along the axles. The V2 thumb loop has a thicker, smooth rim. The Friend has a twisted cable loop.

| Open models in millimeters | Friend #2 reference | V2 silver wire | V2 cord kit |
| --- | ---: | ---: | ---: |
| Span across opposing lobes | 62.3 | 65.2 | 65.2 |
| Head width along the axles | 56.0 | 80.0 | 69.2 |
| Trigger width | 53.0 | 72.7 | 72.7 |
| Body height without sling | 193.4 | 230.5 | 230.5 |

Select **Details** to see the dimensions for the current V2 size. These values describe the model geometry. The reference uses the [published head width and upper range](https://www.wildcountry.com/en-us/friend-40-0000003005?sku=40-0000003005_0000000006). The reference trigger width and body height are estimates from photos.

## Inspect the differences

1. Choose **Friend** or **Totem**. Select the print size on the right.
2. Start with **Match height**. The viewer excludes cord and fabric from the body height.
3. Drag either model to rotate both. Use the wheel or pinch to zoom. Hold Shift and drag to move both models.
4. Select **Overlay**. Move the slider between the reference and the print.
5. Select **Front** and **Head** to compare the lobe outlines. Select **Gray** to remove color differences.
6. For the thumb loops, select **Grip** and **Side**. The V2 and Friend grips already align. For Toytem, select **Align grips**.
7. Select **True scale** for the same millimeters per pixel on both sides. The scale bars show model dimensions.
8. Select **Product photo**. Use the menu on the right to compare the photo with the reference or any print size.

The photos have no calibrated scale. The reference geometry uses published dimensions and estimates from photos. The manufacturer photos show one view of each product. Hidden surfaces, some lengths and the sling folds are approximate.

Photo credits go to [Wild Country](https://www.wildcountry.com/en-us/friend-40-0000003005?sku=40-0000003005_0000000006) and [Totem MT](https://www.totemmt.com/product/totem-cam/). Wild Country identifies its photos as early prototypes. The [catalog](../../../references/cams/commercial.json) lists the original photo URLs.

## Refresh the print designs

Run the commands from the repository root in a Python 3.12 virtual environment.

```sh
python3 -m pip install -r shared/cams/requirements.txt
python3 -m shared.cams.comparison.build
python3 -m shared.cams.comparison.verify
```

The [V2 adapter](mildcountry_v2.py) reads the [silver-wire study](../../../cams/MildcountryV2/docs/metal-study/mechanism.py) and the [cord model](../../../cams/MildcountryV2/src/model.py) directly. It turns both V2 assemblies 180° around the stem to align the outer lobes and lettering with the Friend. The adapter uses the [V2 paint rules](../../../cams/MildcountryV2/src/appearance.py). Toytem uses the [shared CAD model](../model.py) directly.

The [builder](build.py) writes only `shared/cams/docs/comparison.html`. It reads the licensed Three.js runtime and the decorative ribbon from the [workshop viewer](../docs/assembly.html). Edit [viewer.html](viewer.html) and [viewer.js](viewer.js) for interface changes.

## Reference revisions

The two GLB files use meters. The viewer converts them to millimeters and aligns their head centers. The Friend origin sits midway between its axles. The Totem origin sits at the axle center.

The builder checks each GLB against the SHA-256 digest in the catalog. Print exports and viewer builds never run the reference scripts. The checks stop a changed reference from entering a comparison without review.

For an intentional reference revision, use the corresponding authoring script and dependencies in the model notes. Compare the new asset with the product photo. Update the estimates, sources and digest in the same revision. Then rebuild and verify the viewer.
