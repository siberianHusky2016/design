# PRETZL GRIGRI desk model, Contour Face-Up print

**Failed.** The builder could not assemble the model. The orange cover and white cam had the finish the builder wanted. Support removal damaged the black chassis and handle. The orange fitting pin would not stay in place. It broke under elastic tension. Both returns remain untested on a complete model.

[V4.1 design and assembly](../../design/products/grigri/v4/README.md) · [Findings and plan](#findings-and-plan) · [Print history](#print-history) · [Original feedback](#what-i-said)

| [![Orange cover above the white cam, with the black handle and loose hardware in the box](photos/IMG_2929.jpg)](photos/IMG_2929.jpg) | [![Inside of the black chassis with the broken orange pin above the central recess](photos/IMG_2930.jpg)](photos/IMG_2930.jpg) |
|:---:|:---:|
| 2929 · Cover and cam finish | 2930 · Chassis, pin head and loose tip |

## Findings and plan

The part numbers refer to the [original Contour design](../../design/products/grigri/contour.py). Dimensions come from CAD. **V4.1 · Not printed yet.** Each change still needs a physical check.

| # | What happened | What the original design tells us | Change and check on the next print |
|---|---|---|---|
| Keep | The builder liked the orange and white surfaces. | The orange cover 08 and the logo on the white cam 06 faced up. The slicer used six top layers at a top surface speed of 25 mm/s. | Keep both faces up. Compare the cover edges and the cam lettering with photo 2929. |
| 1 | Support removal damaged the posts on the black chassis 01 and handle 02. | Both parts printed with the posts down. Support reached 17.4 mm on the chassis and 10.4 mm on the handle. | Put the broad faces on the bed and the posts up. Check the sliced paths for zero support on both parts. Inspect each post before assembly. |
| 2 | The loose orange pin broke as the builder fitted the elastic. | The 2.4 mm fitting pin 10 had 0.45 mm of diametral clearance in a straight hole. It had no catch. The exact cause of the break is unknown. | Fit the elastic over larger permanent posts with both ends in view. Check that the band stays seated through the full cam stroke. |
| 3 | The builder requested a simpler handle return. The builder could not test the complete mechanism. | The printed spiral 05 needed a tab, a key and preload during assembly. The black spring also appeared to fail on the first plate. | Use a separate elastic and limit handle travel to keep tension. Check that the handle folds back from short and full pulls without help. |
| 4 | The builder had trouble sourcing small metric fasteners in Vancouver. | This kit called for three M3 × 25 mm button heads and three M3 nuts. The builder has #6-32 screws in 3/8 in and 2 in lengths. | Use three #6-32 × 1 in round head screws and plain nuts. Measure each screw from under the head. Check nut engagement and free movement at each pivot. |

### V4.1 redesign · Not printed yet

The builder spotted a problem with V4 before the next print. Its straight posts left the loop free to slide off during assembly. V4.1 adds a 0.6 mm lip to both posts on the cam, handle and test. Each moving head goes through a round opening in the slot. Return the post to rest before fitting the elastic.

[![The widened heads hold the elastic below the rim on the cam, handle and test.](../../releases/grigri/v4/Stoppers.png)](../../releases/grigri/v4/Desk.html#test)

**Next check.** Hold the test stack together and tilt it before you fit lid D. Check that the loop stays under both lips. Fit the lid and check both short and full returns. CAD verified the entry paths and the slicer produced four layers per lip. Physical retention remains untested.

[![V4.1 CAD render with the cover closed and open. The white cam and black handle appear under the orange cover.](../../releases/grigri/v4/Desk.png)](../../releases/grigri/v4/Desk.html)

The [cam](../../releases/grigri/v4/Desk.html#cam) and [handle](../../releases/grigri/v4/Desk.html#handle) each use two permanent 4.4 mm posts and one elastic. The slot gives the moving post 0.45 mm of radial clearance. The cam pocket leaves 2.0 mm outside the stem. The handle stops at 120° to keep the loop under tension. The cam and cover retain their 40° and 135° travel.

The A1 slices show no supports on any black part. The white cam still needs supports beneath the body. Its new post starts on the bed. The [26-minute test](../../releases/grigri/v4/Elastic-test-A1.3mf) uses one #6-32 × ⅜ in screw. The [desk model](../../design/products/grigri/v4/README.md#hardware-for-one-v4-model) uses three #6-32 × 1 in screws.

If cover 08 and saddle 12 are intact, use the [nine-part reprint](../../releases/grigri/v4/Desk-Reprint-A1.3mf). If only the cover is intact, use plates 1 and 2 of the [full kit](../../releases/grigri/v4/Desk-A1.3mf). See the [bench guide](../../releases/grigri/v4/Bench.pdf) for both elastic paths. The return tests remain open.

### Larger PRETZL inlay · Not printed yet

The letters in [photo 2929](photos/IMG_2929.jpg) look crowded. The photo alone cannot establish the cause. In the original top layer, the spaces between the end letters and the oval measured about 0.25 and 0.34 mm across. The [revised artwork](../../design/products/grigri/v4/large_logo.py) enlarges the badge by 8% and opens the P, R and both ends of the oval. The revised top layer leaves about 0.61 and 0.65 mm across those end spaces.

[![Original and larger PRETZL badges through the same opening, with top layer toolpaths below](Cam-logo.png)](Cam-logo.png)

Both [V4.1 desk projects](../../releases/grigri/v4/) now include the larger inlay and the 1.25 mm support gap. The next print reuses only cover 08 and includes a new saddle 12. The badge clears the original window by 0.60 mm in the front view at rest. Check the two small white openings in P and R on the next print. Then close the cover and check that the entire oval is visible.

### Fitting pin and handle

| [![Black handle recess with a strand across the central hole and two pieces of the orange fitting pin below](photos/IMG_2931.jpg)](photos/IMG_2931.jpg) | [![Underside of the white cam, black fragments, loose handle, orange cover and separate orange spiral](photos/IMG_2932.jpg)](photos/IMG_2932.jpg) |
|:---:|:---:|
| 2931 · Handle recess and broken pin | 2932 · Cam underside and loose parts |

**What the pin did.** The original assembly used part 10 to hold the O-ring during assembly. The white cam peg then pushed the tool out through the back of the chassis. Two permanent 2.2 mm pegs held the ring in the assembled design. The photos show the broken tool. They do not establish the condition of both permanent pegs.

**Band clearance.** The original design specified an O-ring with an 11 mm inside diameter and a 1 mm cord. At each peg, the nominal gap to the cavity wall was 1.45 mm (11.05 − 8.50 − 1.10). The fitting pin reduced that gap to 1.35 mm on one side. A thicker band can bind here. The photos cannot establish the size of the elastic used.

**Additional observations from Codex.** The cover stop beside the pivot in 2930 and the drive pin on the handle rim in 2931 appear broken. A fine strand crosses the handle bore. Loose black fragments sit beside the cam in 2932. The photos do not identify each fragment. Inspect both pivots for debris and damaged posts before a dry fit.

<details>
<summary>Where to look on the original parts · Five posts in teal</summary>

[![Old chassis with cover stop, cover pivot, ring peg and cam axle beside the handle and its drive pin](Original-posts.png)](Original-posts.png)

This diagram shows the original parts on the replacement plate. The posts face up. These parts still take M3 hardware. Keep them separate from V4.

</details>

**Return test.** With both bands off, check each pivot for binding. Fit one band at a time. Check the last 2 mm of travel with the model flat. Repeat with both bands after 100 cycles and an overnight rest. If a band slips, rubs a sharp edge or lifts a post, stop.

**Display only. Never use the model for climbing, belaying or load support.**

## Print history

Times use Mountain time (UTC−7). The A1 projects used a 0.4 mm nozzle and textured PEI. The times and weights below are slicer estimates for each full plate.

| Local date and time | A1 project on the dev VM | Estimate | Last known result |
|---|---|---|---|
| 30 Dec 2026, 22:51 | Contour Face-Up, 14 pieces | 6 h 56 min · 101.03 g | The builder reported a finished print and failed assembly. Earlier photos suggested a tangle at black spring 05 and an incomplete rear housing 11. |
| 31 Dec, 10:52 | Recovery, 04, 05, 11 and 12 | 1 h 22 min · 13.32 g | The A1 started the job. The earlier photos did not show hub plate 04 or upper saddle 12. The recovery outcome remains unknown. |
| 31 Dec, 11:11 | Posts up, 01 and 02 | 3 h 07 min · 35.23 g | Prepared only. The same parts had all five posts up and no support. Both parts still used the original pin and M3 dimensions. |

The Face-Up project used the local Contour design based on `ef786e4`. It added a rear housing, a grooved cam, a full grip and an upper saddle to the [V3 desk model](../../releases/grigri/v3/). The stock V3 project differs. [Checksums and local filenames](SHA256SUMS) identify the three historical print jobs. They remain in the local build folder.

- **Original plate** · A2 white PETG Basic for the cam and fittings. A4 black PETG Basic for the chassis, handle, housing, inlay and spare spiral. A1 orange PLA Basic for the cover, spiral and fitting pin. The kit needed only one spiral.
- **Print and recovery** · Dev VM · `01a2ca67-6b5a-7af3-8ed3-6b9c31c62d31` “Design 3D-Printed GriGri (2)” · Mac · `01a2c90e-3e3d-7151-9024-86d18d5a8c59` “Check printer readiness”
- **Inspection** · Four photos on 31 Dec 2026 at 11:21 MST. Feedback at 11:37 MST. Dev VM · `01a2cd64-5e04-7980-a02e-6417e955489e` “Redesign grigri for reliable assembly”

## What I said

**30 Dec · Surface finish**

> Prepare the plate for printing
> For any exposed surfaces, try to keep them facing up when printing, as the side that is touching the plate usually comes out ugly.

**31 Dec · First inspection**

> seems like several pieces have failed printing.&#x20;
>
> Can you&#x20;
>
> 1. Identify for me which failed
> 2. Prepare a plate for a reprint for those pieces?

**31 Dec · Post damage**

> While tearing off support for the black pieces (black under plate and handle), I also damaged the rodes poking out of it.
> Can you prepare another print of those two pieces, but facing up (so no support) this time?

**31 Dec · Assembly feedback**

> I have finished printing a grigri model. I was unable to successfully assemble it. Here are my reflections:
>
> What went well:
>
> 1. I really like the texture and look for the orange and white piece. Those are great.&#x20;
>
> What went wrong:
>
> 1. The two main black pieces (Black main plate and black handle). I initially printed them inverted so they have a nice texture on the outward facing sides, but the down side is they need many support. I regret this decision, their texture is unimportant. Next iteration, I should want them to be printed right side up, so it needs no support. Tearing support off caused me to damage the pieces themselves
> 2. The springing mechanism on the central white cam piece. It does not work. The orange pin does not stay in, and it broke once I placed the elastics in. I want to redesign this mechanism. STill centered around and based on a elastic band, but the pins are stronger and have more clearance
> 3. Similar with the handle bar, Can we redesign it around an elastic band, so it is much simpler in terms of mechanical engineering
> 4. Metal hardwares. I ran into this problem with the Cams (look for the conversation). It is very difficult to find metric parts (less than M4) in Vancouver. Can you redsign it in parts that I can easily find in homedepot/rona around me? I currently have 6-32 in 3/8 and 2 inch screws, but I would be open to buy more.&#x20;
>
> Let me know if you have any additional concerns.&#x20;
>
> File a print report for this just like previous reports
>
> Come up with an improvement plan and fix the designs. SHow me a fixed 3d model and describe what action you took to address my concerns

### Stopper request · 31 Dec

> For the elastic parts, there is no stopper on it so the elastic band can slide right off. Do you see my concern?

> Can you redesign the pins on both the cam and handle to have a small stopper so the elastic stays on during assembly?  Update the elastic test too and show me a visual.

### Cam lettering request · 31 Dec

> Use this version.
>
> Also, check the pictures I uploaded. It seems the printed Pretzl logo is a bit fuzzy. Can we make it slightly larger to make it look nicer, while it still fit inside the opening?
