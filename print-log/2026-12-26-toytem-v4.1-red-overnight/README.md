# Toytem Red 1.50 V4.1, overnight plate

**Partly failed.** The clip and both springs came off the plate. The rest of the kit was usable.

| | |
|---|---|
| Job | 25 Dec 2026, about 23:03. [Combined Mac plate](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-26-toytem-v4.1-red-overnight/plates/Toytem%20Red%201.50%20V4.1%20%2B%20Cam%20D%20-%202%20red%20springs%20-%20A1.3mf) with two red springs and a red Cam D frame with black inlays. |
| Version | [Red springs project](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/cams/Toytem/prints/Red-V4.1/Toytem%20Red%201.50%20V4.1%20Red%20springs%20A1.3mf) from `4c02fda`. The Mac omitted spare springs 12 and 13 to fit the frame. |
| Printer | Bambu Lab A1, PETG. 16 parts, 53.89 g, 16 filament changes, 3 h 27 min estimated. |
| Changed from the plan | The two springs were moved **inside the clip with a 1.6 mm gap**. The design calls for 4 mm. |
| Feedback | 26 Dec 2026, about 01:58, while the job was still running |
| Source chats | Dev VM · `01a2b192-91a1-7081-8611-cd9788eff2fe` "Thin carabiner text and prep reprint"<br>Mac · `01a2b0db-0074-7b80-b3c2-f17244e28e86` "Prepare Toytem Red V4.1 for printing" |
| Next print | [Two springs and clip](../2026-12-26-toytem-v4.1-red-springs/README.md) · [Trigger pins](../2026-12-26-toytem-v4.1-red-pins/README.md) · [Full assembly](../2026-12-26-toytem-v4.1-red/README.md) |

## What I said

> Printing the totem partially failed: "Prepare Toytem Red V4.1 for printing"
>
> Can you do two things for me
>
> 1. The text on the bottom of carabiner feels too thick and bold (compared to the MildCountry on the front). Can we make them thinner?
> 2. Try to reason about why this failed through the images. I found the failed piece lying on the ground. How can we fix it
> 3. Can you prepare for another print operation, to redo these two springs and the carabiner, ready to go once the current job finishes?

On the retry plate:

> I think the brim on the carabiner is an over kill, as we have printed the carabiner numerous times before without. Everything else looks fine

<table><tr>
<td width="300" valign="top"><a href="photos/IMG_2835.jpg"><img src="photos/IMG_2835.jpg" width="300" alt="The loose clip and spring, held in front of the printer."></a><br><sub><b>IMG_2835</b> The loose clip and spring, held in front of the printer.</sub></td>
<td width="300" valign="top"><a href="photos/IMG_2836.jpg"><img src="photos/IMG_2836.jpg" width="300" alt="Blurred, but shows the loose strands."></a><br><sub><b>IMG_2836</b> Blurred, but shows the loose strands.</sub></td>
<td width="300" valign="top"><a href="photos/IMG_2837.jpg"><img src="photos/IMG_2837.jpg" width="300" alt="Infill is exposed and one spring is fused to the clip."></a><br><sub><b>IMG_2837</b> Infill is exposed and one spring is fused to the clip.</sub></td>
</tr></table>

## Findings and plan

| # | Problem | Likely cause | Change | Result |
|---|---|---|---|---|
| 1 | Clip and springs came loose | A part lost its grip on the plate or was hit by the nozzle. The photos cannot show which part moved first. The 1.6 mm gap let one failure reach all three parts. | About 91 mm between the clip and each spring. Print by object, first-layer walls at 20 mm/s, gyroid infill, no brim. | **Works.** Both springs returned fully in the assembled cam. No separate clip inspection recorded. |
| 2 | Clip lettering underneath is too thick | The [orange clip](../2026-12-25-cam-d-orange-white/README.md) used 0.64 mm strokes locally. This plate still used the older stock artwork. | Strokes 0.84 → 0.64 mm in every clip file (`9f11149`) | No comparison of the two faces after the retry. |

The slicer estimated a saving of six minutes for the combined plate. It estimated about 50 minutes and 8.72 g for the reprint.
