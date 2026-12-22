# Needle

**Tabletop souvenirs only. Never climb on them, load them, clip them to a climbing rack or judge a placement with them.** Keep the TOY and DEMO marks visible. Keep small parts away from children. Wear eye protection during the first return tests.

Needle has one broad lobe, two thin lobes, a single trigger and a 31 × 40 mm thumb loop. The head spans 42.8 to 62.0 mm over a 21 mm stroke.

[Print the 3MF](prints/Needle.3mf) · [Print the STL](prints/Needle.stl) · [Open the 3D viewer](../../shared/cams/docs/assembly.html#needle)

![Toytem on the left and Needle on the right](../../shared/cams/renders/lineup.png)

## Print the kit

1. Print the [fit gauge](../../shared/cams/README.md#fit-gauge-and-print-settings). Check the pins before you print a full plate.
2. Choose one kit file above. Both files contain all 32 parts. The print estimate is 60.6 g of PETG and 2 h 42 min.
3. Print at 100% in millimeters. Keep the supplied orientations. See [page 3 of the plate maps](../../shared/cams/docs/parts.pdf#page=3) for part numbers.
4. Get two [#16 rubber bands](../../shared/cams/README.md#bands). Each relaxed loop measures 63.5 mm flat and 1.6 mm wide.
5. Follow the [fit checks](../../shared/cams/README.md#before-you-glue-anything) and the [pivot instructions](../../shared/cams/README.md#shared-pivot-joints).

## Needle assembly

One broad lobe faces left. Two thin lobes face right. A single bar slides between two slotted cheeks.

1. Attach one left link to each face of broad lobe **3**. Use short pivots **18/31**. Point the recesses outward.
2. Attach a right link to each thin lobe **12/25**. Use short pivots **15/28**. Point the recesses inward.
3. Put the broad lobe between cheeks **7/20**. Put thumb spacer **1** between the lower ends. Face both DEMO marks outward.
4. Put trigger **4** between the slots with the finger lips toward the head. Insert runners **5/6** through both slots and the bar.
5. Slide axle **2** through the head. Keep the broad lobe and trigger free. Bond the cheeks only to the thumb spacer.
6. Slide the thin lobes onto the axle. Keep all links beside their respective cheek, between the thin and broad lobes.
7. Attach the four plain link eyes to the trigger with long pivots. Check the full stroke without a return.
8. Put thin seats **8/21** over the short pegs of axle buttons **9/22**. Bond the pegs inside the axle.
9. Put thick seats **10/23** over the long pegs of bar buttons **13/26**. Bond the pegs inside the upper runner.
10. Bond caps **11/24** inside the lower runner. Keep the runners, spacers and trigger free from the cheeks.
11. Let the adhesive cure. Fit one long band to each face.

Follow the [physical checks](../../shared/cams/README.md#first-physical-checks). Try a 52 mm slot on the table. Keep the toy unloaded.

## Edit and rebuild

The [Needle source](src/needle.py) defines the loop, trigger and lettering. The [shared model](../../shared/cams/model.py) defines the linkage, axles and assembly.

Run these commands from the repository root with Python 3.12 in a virtual environment.

```sh
python3 -m pip install -r shared/cams/requirements.txt
python3 cams/Needle/export.py
python3 cams/Needle/verify.py
```

The exporter also rebuilds the shared fit gauge. See the [workshop guide](../../shared/cams/README.md#rebuild-both-kits) to update the viewer and templates.
