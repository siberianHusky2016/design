# Toytem Orange 1.80 V5.3, print and assembly

**Works, with one broken trigger tab.** The spring and axle fit smoothly. The painted cam looks good and works as expected.
The logo is clearer than on [Red V4.1](../2026-12-26-toytem-v4.1-red/README.md). The lobe pairs still need hand alignment before crimping.

**Before more pull tests, inspect the wire ends and replace the damaged trigger part.** This is a tabletop toy. Never use it for climbing or load support.

[Blue 1.25 improvement plan](BLUE-PLAN.md) · [Trigger drawings and full-size alignment sheet](blue-review.pdf) · [Photos](#photos) · [Print history](#print-history)

<table><tr>
<td width="230" valign="top"><a href="photos/IMG_2865.jpg"><img src="photos/IMG_2865.jpg" width="230" alt="Logo side of the finished cam."></a><br><sub><b>IMG_2865</b> Logo side of the finished cam.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2868.jpg"><img src="photos/IMG_2868.jpg" width="230" alt="Screw side with the black plug in place."></a><br><sub><b>IMG_2868</b> Screw side with the black plug in place.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2867.jpg"><img src="photos/IMG_2867.jpg" width="230" alt="Axle screw and outer lobe from the side."></a><br><sub><b>IMG_2867</b> Axle screw and outer lobe from the side.</sub></td>
</tr></table>

## Findings and plan

| # | Observation | Likely cause | Next change | Result on Orange |
|---|---|---|---|---|
| 1 | The spring and axle fit smoothly. The cam works. | No binding was reported. Pull force and clearance were not measured. | Keep the spring seats, sleeve and bores. Repeat the fit check on Blue. | **Works** for initial fit. Return after rest remains open. |
| 2 | One of four internal tabs broke during assembly. | The two split keys on body 03 match the description. An off-center push or a tight pocket can bend one thin tab first. The fracture is hidden. | Try one solid locating key per shoulder. Check that the center screw holds both ends closed. | **Failed** during assembly. |
| 3 | The white logo is clearer, but it lacks a border. | Both arcs and the dot sit flush on the textured rear face. | Try a shallow circular recess around the white mark. | **Better** than Red. |
| 4 | With the cam flat, one trigger face curves inward. The other looks square. | Keeper 02 tapers near the wings. Body 03 has a flat back for printing. | Curve both broad faces toward the tips. Keep a flat area under the logo. | **Not enough** curvature on the logo side. |
| 5 | Both unwired lobe pairs need manual alignment. | Each spring connects two lobes. Both lobes can rotate together relative to the frame. | Use the full-size outline for Blue. The proposed cradle is deferred. | **Came back** despite the smoother spring fit. |

The [Blue plan](BLUE-PLAN.md) gives the proposed dimensions and pass criteria. V5.4 includes the trigger changes. The [Blue print](../2026-12-28-toytem-blue-1.25/README.md) worked at the trigger but sometimes stalled near the open stop.

### Additional observations from the photos

These are Codex observations. The photos do not establish wear, a loose joint or a slipping wire.

- **Wire ends.** Short tails extend past the tubes in [2869](photos/IMG_2869.jpg) and [2870](photos/IMG_2870.jpg). One end near the trigger looks splayed. Check for sharp strands, slip and contact with the painted rails through the full stroke. Replace a damaged lead and its crimps.
- **Grip finish.** [2872](photos/IMG_2872.jpg) and [2874](photos/IMG_2874.jpg) show a loose strand and a rough lip along the logo face. Brim residue is one possible cause. Compare a trigger-only print before changing the frame supports.
- **Paint boundary.** The orange paint ends unevenly at the black guide in [2869](photos/IMG_2869.jpg). Mask the ends before painting Blue. Keep paint off the sliding surfaces and wire holes.

## Print history

The Bambu Lab A1 used a 0.4 mm nozzle and textured PEI for both jobs. Times use Mountain time. Estimates cover the full plates. The first job combined 16 Toytem parts with a Cam D gate and a MildCountry axle.

| 26 Dec 2026 | Exact A1 project | Slicer estimate | What happened |
|---|---|---|---|
| About 18:04 | [Orange, Cam D gate and MildCountry axle B](https://github.com/siberianHusky2016/design/blob/756410b0029ff81796433e90275f32c620637820/print-log/2026-12-27-toytem-v5.3-orange/plates/Orange53-Gate-AxleB.3mf) | 3 h 43 min 53 s · 58.34 g | The first plate partly failed. Sleeve 04 appeared damaged. The builder found lobe 10, spring 06 and the gate. |
| 22:32 | [Two replacement axles](https://github.com/siberianHusky2016/design/blob/756410b0029ff81796433e90275f32c620637820/print-log/2026-12-27-toytem-v5.3-orange/plates/Axle-recovery-3mm-A1.3mf) | 57 min 13 s · 3.88 g | The recovery job put a 3 mm brim on axle B and a 10 mm brim on sleeve 04. The finished cam has a working axle. |

| | |
|---|---|
| Version | Custom V5.3 job. Git commit `756410b` preserves both projects. The V5.3 design had no release commit at print time. |
| Materials | Black PETG for the frame, trigger, plug and pins. White PETG for the lobes, axle, inlay and one spring pair. Orange PLA for the second pair. |
| Finish | The frame printed in black. The finished rails have orange paint. The visible orange springs match the PLA pair. The builder did not specify the installed material or which sleeve went into the cam. |
| Inspection | Photos on 27 Dec 2026 at 14:50–14:51. Feedback at 14:59. |
| Source chat | Dev VM · `01a2b984-165c-7e13-9322-9afd281118b2` “Plan orange totem cam iteration” |
| Next print | [Blue 1.25 print and assembly](../2026-12-28-toytem-blue-1.25/README.md) · [Original plan](BLUE-PLAN.md) |

<details>
<summary>Job records and local copies of the two projects</summary>

- Plate preparation · Dev VM · `01a2b415-bfbe-70c1-95ca-0a8207f7d8a2` and `01a2b486-7a55-7921-8b95-38c90c4d3e98`
- Recovery and part inventory · Dev VM · `01a2b5e8-fe01-7c00-ac41-fa68399ed9b9`
- Both launches · Mac · `01a2b4ff-f934-7d80-993a-b78580deb6f7`

To extract both editable projects from local Git history, run this command at the repository root.

```sh
git archive --format=zip -o toytem-orange-v5.3-projects.zip 756410b print-log/2026-12-27-toytem-v5.3-orange/plates
```

</details>

## What I said

> I have successfully printed, assembled, painted the orange totem cams. Lets do a reflection:
>
> Pros:
>
> 1. The spring and axel fit smoothly.&#x20;
> 2. Cam looks nice and works as expected
>
> Cons:
>
> 1. Look at the trigger:
>    1. The tabs on the inside that holds the two parts together (not shown in image because its on the inside), there are two pairs. One of them on one pair broke during assembly because it is too fragile
>    2. The logo looked better than previous iteration, but still can improve. For example, can we make it sit inside a small circular indent?
>    3. Look on the two sides of the trigger (when placing the cam flat on a table, the top and bottom side of the trigger): there is a small inward curve on one side, but it is flat and blocky on the other side. I want to improve to make both sides curvey
> 2. The lobes assembly. This is a minor and open-ended concern. Unlike the cams, which has a set netural (un squeezed) position statically, before assembling the wires the lobes are free floating on the axel. I need to manually balance the two cams so it does not look asymmetrical. Is there something we can do about the design to make assembly easier?
>
> Those are my reflections and concerns.&#x20;
>
> Can you&#x20;
>
> 1. Identify any other concerns and/or improvement ideas you have
> 2. File a print and assemble report in the report directory, like we have for the previous experiments
> 3. Come up with an improvement plan for the next iteration, which we will implement the changes and then print the blue cam next.

## Photos

The photos below show the assembly details. The internal tabs are hidden. [Page 1 of the drawings](blue-review.pdf) shows their positions in the V5.3 design.

<table><tr>
<td width="230" valign="top"><a href="photos/IMG_2870.jpg"><img src="photos/IMG_2870.jpg" width="230" alt="Keeper 02 and the wire loops at both shoulders."></a><br><sub><b>IMG_2870</b> Keeper 02 and the wire loops at both shoulders.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2871.jpg"><img src="photos/IMG_2871.jpg" width="230" alt="The two white arcs and dot on body 03."></a><br><sub><b>IMG_2871</b> The two white arcs and dot on body 03.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2872.jpg"><img src="photos/IMG_2872.jpg" width="230" alt="A loose black strand above the logo."></a><br><sub><b>IMG_2872</b> A loose black strand above the logo.</sub></td>
</tr></table>

<table><tr>
<td width="230" valign="top"><a href="photos/IMG_2873.jpg"><img src="photos/IMG_2873.jpg" width="230" alt="The logo face and the seam across the grip."></a><br><sub><b>IMG_2873</b> The logo face and the seam across the grip.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2874.jpg"><img src="photos/IMG_2874.jpg" width="230" alt="End view across both faces and the finger pad."></a><br><sub><b>IMG_2874</b> End view across both faces and the finger pad.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2876.jpg"><img src="photos/IMG_2876.jpg" width="230" alt="Plug notch, rail openings and both ends of the keeper."></a><br><sub><b>IMG_2876</b> Plug notch, rail openings and both ends of the keeper.</sub></td>
</tr></table>

<table><tr>
<td width="230" valign="top"><a href="photos/IMG_2866.jpg"><img src="photos/IMG_2866.jpg" width="230" alt="White lobe treads and both orange springs."></a><br><sub><b>IMG_2866</b> White lobe treads and both orange springs.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2869.jpg"><img src="photos/IMG_2869.jpg" width="230" alt="Wire tails at the crimps and paint edges at the guide."></a><br><sub><b>IMG_2869</b> Wire tails at the crimps and paint edges at the guide.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2875.jpg"><img src="photos/IMG_2875.jpg" width="230" alt="Surface finish near the thumb rest and rail slots."></a><br><sub><b>IMG_2875</b> Surface finish near the thumb rest and rail slots.</sub></td>
</tr></table>
