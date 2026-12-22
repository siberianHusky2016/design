# Toytem #2 Red · Black Oxide

[Print and assemble one toy](../../../prints/Red-2-Oxide/README.md) · [Canadian shopping list](../../../prints/Red-2-Oxide/SHOPPING.md) · [Part map](../../../prints/Red-2-Oxide/Parts.svg)

[Open the interactive assembly](Toytem-Red.html) in a WebGL browser. Choose **Thumb** and move **Explode** to see the clip come out first, then the loop slide clear of the stem. The full exploded view illustrates the part layout. The [clip cutaway](Toytem-Red.html#clip) shows the two arms flex as you drag **Withdraw**. This is a geometric illustration. Choose **Head** to inspect the hardware. Both triggers have independent 18 mm controls.

![All four matching lobes shown open and fully pulled](pair.png)

The front and rear pairs both use the larger #2 profile. Each pair opens to 64.9 mm and closes to 45.2 mm. The pivot posts are mirrored front to back. The two inner lobes carry tall hubs so the four parts still need to be sorted by position.

## Printed thumb joint

![Two T feet and a split clip with a solid heel](thumb.png)

The two T feet take a pull along the stem. The cross clip blocks sliding towards the logo if you turn the toy face down. The two catches sit behind a recessed shoulder on the left. The [tapered head](heel.png) follows the curve on the right. The [left opening](hooks.png) gives access to both hooks with fine tweezers. Leave the joint dry until testing is complete. For a permanent bond, apply a dab of epoxy along the right seam. All three parts print in graphite. The cutaway highlights the loop in white and the clip in red.

## Finish

![Same toy with silver, black oxide and colour-matched hardware](finishes.png)

The middle finish is the production choice for this prototype. The main axle uses a black oxide DIN 912 socket cap in a 3.25 mm recess with a matching outer rim on each side. The other eight screws use low flanged heads. The render is illustrative. Actual sheen varies by supplier.

[Full assembly](full.png) · [Exploded assembly](explode.png) · [Four joints](details.png) · [Head](head.png) · [Thumb with ribbon](saddle.png) · [Earlier keyed-pivot concept](../README.md)

## Regenerate

The [source](../../../src/oxide) is separate from the original printed-pin kits. From the repository root, use Python 3.12 and the [cam dependencies](../../../../../shared/cams/requirements.txt). The export and local slicing steps use the macOS Bambu Studio installation. The check can run without it.

```sh
python3 -m cams.Toytem.src.oxide --check
python3 -m cams.Toytem.src.oxide --slice-dir /tmp/toytem-oxide-slices
```

For new studio renders install Mitsuba 3.9.1 and optionally add oidnDenoise to PATH.

```sh
python3 -m cams.Toytem.src.oxide.shots 1320 81 pair full explode
python3 -m cams.Toytem.src.oxide.shots 1000 100 head pivot anchor slider saddle
python3 -m cams.Toytem.src.oxide.shots 820 100 grip key heel hooks
python3 -m cams.Toytem.src.oxide.shots 850 100 black silver matched
```

Recapture [thumb](src/thumb.html), [finishes](src/finishes.html) and [details](src/details.html) as full-page PNGs with a 1200 px viewport width and 1.5× pixel density. Run the export again to refresh the packaged references. Tabletop toy only. Never use for climbing or supporting weight.
