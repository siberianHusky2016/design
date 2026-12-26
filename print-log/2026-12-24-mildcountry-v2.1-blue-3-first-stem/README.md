# MildCountry V2.1 Blue #3, first stem

| | |
|---|---|
| Printed | V2.1 Blue #3 parts and a blue Cam D |
| Version | [17-part Mac project](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-24-mildcountry-v2.1-blue-3-first-stem/plates/Complete%2017%20-%20verified%20sequence%20A1.3mf) based on `58f50b2`, [one-swap stem trial](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/cams/MildcountryV2/docs/metal-study/MildCountry%20V2.1%20Blue%203%20-%20One-swap%20stem%20trial%20A1.3mf). |
| Printer | Bambu Lab A1, blue, white and black PETG. 71.65 g and 6 h 21 min estimated, two filament changes. |
| Changed from the plan | One plate in three groups. The frame and all four lobes shared the blue group. The clip had no black inlays. |
| Feedback | 24 Dec 2026, 08:36–09:07 |
| Source chats | Dev VM · `01a2a8c4-8b67-7c70-857b-77906d433e97` "Loosen v2 cam stem fitting"<br>Dev VM · `01a2a6c1-3681-7130-a863-34198cf1d667` "Preview mild country cams"<br>Mac · `01a2a6da-57c0-7c43-8b54-43a4dd42a9bb` "Inspect and slice cam trial" |
| Next print | [V2.1 with a replacement stem](../2026-12-25-mildcountry-v2.1-blue-3-complete/README.md) |

## What I said

> The white parts all have an aura of filaments on the base that is hard to tear off. Why?

> The printed carabiner did not have the 2 filament design, it printed the one color version. Why?

> I printed the v2 cams. The stem fitting was too tight causing one of the splitted legs to fall off. can you fix the design?

After the proposed repair

> what changed? Which parts from the previous print can I use/need print new?

> no, no fit check, print full version right away

<table><tr>
<td width="230" valign="top"><a href="photos/IMG_2806.jpg"><img src="photos/IMG_2806.jpg" width="230" alt="The snapped leg beside the stem."></a><br><sub><b>IMG_2806</b> The snapped leg beside the stem.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2807.jpg"><img src="photos/IMG_2807.jpg" width="230" alt="Only one leg left in the socket."></a><br><sub><b>IMG_2807</b> Only one leg left in the socket.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2808.jpg"><img src="photos/IMG_2808.jpg" width="230" alt="The joint from the closed side."></a><br><sub><b>IMG_2808</b> The joint from the closed side.</sub></td>
<td width="230" valign="top"><a href="photos/IMG_2809.jpg"><img src="photos/IMG_2809.jpg" width="230" alt="The remaining leg in the latch window."></a><br><sub><b>IMG_2809</b> The remaining leg in the latch window.</sub></td>
</tr></table>
<table><tr>
<td width="230" valign="top"><a href="photos/slicer-preview.jpg"><img src="photos/slicer-preview.jpg" width="230" alt="The merged plate. The clip has no black lettering."></a><br><sub><b>slicer-preview</b> The merged plate. The clip has no black lettering.</sub></td>
</tr></table>

## Findings and plan

| # | Problem | Likely cause | Change | Result |
|---|---|---|---|---|
| 1 | One split leg snapped off during insertion | Each leg had to bend 1.2 mm to enter the socket. The stem was printed upright, so its layers crossed the root of the leg. | Bend 1.2 → 0.7 mm, side clearance 0.15 → 0.30 mm, longer ramp, printed flat (`208b4d8`) | **Not enough.** The next stem went in, but [the socket chipped and the joint was flimsy](../2026-12-25-mildcountry-v2.1-blue-3-complete/README.md). |
| 2 | Clip came out in one color | The Mac project groups the frame with the blue lobes. Only the stock project has a second filament for the letters. | Print the clip from its [own project](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/carabiners/CamD/prints/Cam%20D%20%233%20with%20Gate.3mf) | No blue reprint recorded. The [orange clip](../2026-12-25-cam-d-orange-white/README.md) used separate inlays. |
| 3 | A fringe on the white parts was hard to remove. | The small fittings shared the upright stem’s 6 mm brim and 0.10 mm gap. | Try a 0.20 mm gap on the small inlays. Keep the tall stem protected. | Not printed yet |

**Decision:** I skipped the 20-minute fit check and printed the full replacement stem.
