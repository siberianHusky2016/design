# Toytem Red #2, first print

**Difficult to assemble.** The loose pivots fell out. The glued parts did not stay together.

| | |
|---|---|
| Printed | 43 parts for the original Red #2 with two lobe sizes |
| Version | [Original kit](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/cams/Toytem/prints/%232%20Red/Toytem%202.3mf), with the rear TOY text removed. This change landed in `420c2cb`. |
| Printer | Bambu Lab A1. The three Mac projects below replace the stock P1S setup. |
| [Black PETG](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-22-toytem-red-first/plates/Toytem%202%20-%2001%20Black%20-%20A1%20PETG.3mf) | 33 parts, 43.16 g, 2 h 39 min estimated. The axle had a 2.5 mm brim. |
| [White PLA](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-22-toytem-red-first/plates/Toytem%202%20-%2002%20White%20-%20A1%20PLA.3mf) | Four lobes and two axle caps, 10.78 g, 42 min estimated |
| [Red PETG](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/print-log/2026-12-22-toytem-red-first/plates/Toytem%202%20-%2003%20Red%20-%20A1%20PETG.3mf) | Four links, 8.55 g, 26 min 35 s estimated |
| Feedback | 22 Dec 2026, 11:01 and 11:37 |
| Source chats | Mac · `01a29c9c-4664-7f80-b341-c9fac8b7a1b7` "Remove TOY text and plan printing"<br>Mac · `01a29f0b-67f1-74c0-9e22-2c7082c8b20a` "I printed a red totem. There are some improvements I think…" |
| Next print | [Black Oxide, first plate](../2026-12-22-toytem-red-oxide/README.md) |

## What I said

During assembly

> there are too many pins. include in each step how to identyfy the right pin

After the first attempt

> I printed a red totem. There are some improvements I think we must make.
>
> 1. The thumb loop piece: it can be printed as one piece, rather than the current 3 glued together
> 2. Where the thumb loop connect to the stem, I guess this must be glued. But can you make some pin and holes to make it easier aligned (and possibly stay together without glue)
> 3. The rubber band pins are so thin, and difficult to glue together, and I feel like it will break after loading with rubber band. Can you make it beefier, and possibly one piece with the stem/trigger? In general, keep things as one piece and make assemble parts only when necessary. Avoid gluing (but still acceptable when absolutely necessary)
> 4. The Totem logo is too small on the pin, the dot in the middle is not visible at all. Make it more pronounced
> 5. Pins on the lob do not stay on. And I cannot glue them since they have to pivot. What can we do?
>
> The general is that it is difficult to assemble, pins look easy to break, and parts do not stay on due to weak glue and pins falling out.
>
> Propose fixing for next iteration. Do not be afraid to aggresively modify the design

<a href="photos/IMG_2797.jpg"><img src="photos/IMG_2797.jpg" width="350" alt="First Red #2 assembly with separate pins and links."></a>

*IMG_2797 · First Red #2 assembly with separate pins and links.*

<details>
<summary>Follow-up requests for the redesign, 11:50–13:30</summary>

> If we also accept using common and cheap of the shelf standard metal parts (such as screws and bolts, from the local homedepot) would that make any of these parts much easier?

> The thumb loop attachment, I do not think nuts is necessary there. Can you make that another type of pin-glue connection?
> How much do you recon the parts (non printed) cost
> I feel the metal parts looks minorly ugly. Any way make it look cooler? (Just a thought, not necessarily true)

> It was originally a demonstration to have 2 different size of lobes. But for the initial design, can you make them same-sized?

> The cam stem still comes in 3 pieces. Would it be better and cleaner to have them as 1 piece?

> for this design, I fear the thumb loop just fall out if it is turned upside down

> Since this is not a pivoting part, how about lets not use a metal part. We can 3d printing part, and glue it in.
>
> So in general, redesign the thumb loop connecting mechanism with a clip-snap based design that can be glued, given the current one piece stem and thumb loop

> I like the design concept but the extruding box on either side is ugly. Can we optimize that away?

</details>

## Findings and plan

[Black Oxide](https://github.com/siberianHusky2016/design/blob/429abb1144e8164fc39dfe5565591af727318cd4/cams/Toytem/prints/Red-2-Oxide/README.md) reduced the kit from 43 printed parts to 15 in `01ff5c2`.
The [next set of white and red parts](../2026-12-23-toytem-red-imperial/README.md) used different screws. The prototype was built. The original chats do not report how the joints performed.

| # | Observation | Change | Result |
|---|---|---|---|
| 1 | Too many similar pins | The assembly guide added a pin chart. The redesign replaced eight loose pivots with screws. | Not raised again |
| 2 | Three thumb pieces needed glue. Alignment was difficult. | One loop, two T-shaped feet and a recessed cross clip. Glue became optional. | Not raised again |
| 3 | Small glued anchors looked fragile. | Integrate the band anchors into the stem and triggers. | Not raised again |
| 4 | The logo dot disappeared. | Use a raised logo on the front trigger. | Not raised again on Oxide. A different [V4.1 cover](../2026-12-26-toytem-v4.1-red/README.md) also lost detail. |
| 5 | Lobe pins fell out but needed to pivot. | Retain the links with screws and nuts. Check that each link turns freely. | Not raised again |
