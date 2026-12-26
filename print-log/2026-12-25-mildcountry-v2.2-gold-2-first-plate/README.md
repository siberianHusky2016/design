# MildCountry V2.2 Gold #2, first PETG plate

**Partly failed.** The stem, trigger and two spacers were usable. Five parts needed a reprint.

| | |
|---|---|
| Job | 25 Dec 2026, about 03:00. Nine parts on the [Mac PETG plate](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-25-mildcountry-v2.2-gold-2-first-plate/plates/MildCountry%20V2.2%20-%20Orange%202%20-%20A1%20Ready.3mf). |
| Version | `6324de9`, [original one-plate kit](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/cams/MildcountryV2/docs/metal-study/MildCountry%20V2.2%20Gold%202%20A1.3mf) |
| Printer | Bambu Lab A1, black and white PETG. 41.47 g, 2 h 34 min, six filament changes estimated. |
| Changed from the plan | Orange PLA lobes on a separate plate. Solid black stem and loop. Black trigger with white lettering. |
| Feedback | 25 Dec 2026, 11:34 |
| Source chat | Mac · `01a2ac83-8faf-7d21-8a8f-d2a27a4f0935` "Prepare MildCountry cam for printing" |
| Next print | [Five-part retry](../2026-12-25-mildcountry-v2.2-gold-2-canceled/README.md) |

## What I said

Before the print

> can we print the PLA lobes last to avoid PETG heating issues
>
> Okay I see. Let's just prepare the first of 2 plate, fo just PETG parts

> make the stem black

Selected trigger option

> Black trigger with white lettering · 2h 34m · 41.47 g · 6 changes

After the print

> the stem, trigger, and spacer succeeded. Everything else failed. Can you prepare another try?

<a href="photos/IMG_2821.jpg"><img src="photos/IMG_2821.jpg" width="350" alt="The stem, trigger and two spacers survived. Loose strands cover the other white parts."></a>

*IMG_2821 · The stem, trigger and two spacers survived. Loose strands cover the other white parts.*

On the first proposal for heavier supports

> I think your fall back is too aggressive. Cab you find a less aggressive retry?

## Findings and plan

| # | Observation | Likely cause | Change | Result |
|---|---|---|---|---|
| 1 | The bridge, two axles and both end caps needed replacement. | A part or support likely came loose. The photo cannot establish which failed first. | Increase support base density from 35% to 50% and expansion from 0 to 1.2 mm. Keep the 0.25 mm top gap. | **Works.** The [restart](../2026-12-25-mildcountry-v2.2-gold-2-retry/README.md) produced the five parts. |
| 2 | The trigger has white letters. The black stem lost both marks. | The stem relied on a color change for the logo and number. | Recess both marks for paint. | **Not printed yet.** [See the assembled cam](../2026-12-25-mildcountry-v2.2-gold-2/README.md) |

The 90% support base was a proposal only. The printer used the lighter retry.
