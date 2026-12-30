# GRIGRI keychain · V3

[![The orange keychain with a split ring](../../../releases/grigri/v3/mini.png)](../../../releases/grigri/v3/Mini.stl)

This one-piece miniature measures **44.3 × 25.8 × 9.8 mm** without the ring. Its raised lip and two domed rivets frame the hand, climber, rope and stacked GRI / GRI lettering. The graphics follow the [blue GRIGRI photograph](https://www.petzl.com/dw/image/v2/BLQG_PRD/on/demandware.static/-/Sites-petzl-master-catalog/default/dw1aeb22e4/media/product/D014BA02-GRIGRI_LowRes_068Tx00000I6N6TIAV.jpeg?sh=1100).

**Keychain only. Never use it for climbing or load support.**

## Choose a print

Use PETG, a 0.4 mm nozzle, 0.20 mm layers and textured PEI. Keep the saved orientations. Leave supports off.

| Print | A1 project | STL | Estimated time | PETG |
| --- | --- | --- | ---: | ---: |
| Keychain · 44.3 × 25.8 × 9.8 mm | [Three colors](../../../releases/grigri/v3/Mini-A1.3mf) | [One solid](../../../releases/grigri/v3/Mini.stl) | 1 h 05 min | 13.1 g |
| Same keychain | [One color](../../../releases/grigri/v3/Mini-single-A1.3mf) | [One solid](../../../releases/grigri/v3/Mini.stl) | 30 min | 4.6 g |

Bambu Studio sliced both projects. Estimates include startup and purge material. Physical fit remains untested.

Keep the three keychain volumes together for the multicolor print. Fit a 20 mm split ring through the 6.6 mm opening. Dimensions exclude the ring.

## Rebuild and check

Use Python 3.12 from the repository root.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design.products.grigri.check
python -m design.products.grigri.make
```

The build writes the STL and both A1 projects to `build/grigri/v3/`. The check confirms that the body is one solid and measures clearance to the split ring.

To regenerate the image, install `mitsuba==3.9.1` and run `python -m design.products.grigri.render`.
