# Poppy square squeeze keychain

[Offline 3D viewer](Poppy-square.html) · [Open assembly](Poppy-square.glb) · [Motion checks](check_motion.py)

**CAD prototype only. Never use this keychain for climbing or load support.** Physical fit and spring return remain untested.

[![Original and square Poppy squeeze mechanisms at the same scale](comparison.png)](Poppy-square.html)

The released body measures 64 × 64 mm without the metal keyring. The screw heads span 26.5 mm.
Each ribbed button turns two lobes through 32°. The two buttons operate independently.
The lobes span 48 mm at rest and 39 mm with both buttons fully pressed.

Two #6-32 × 3/8 in round-head screws fit into separate captive hex nuts.
The lobes turn on smooth sleeves around the screws.
Each PETG leaf spring pushes a round follower on one pair of arms.
The model excludes friction, creep and fatigue. Friction can prevent a full return near the open stop.

## Inspect the mechanism

1. Download the [viewer](Poppy-square.html) and open it in a browser.
2. Hold **Squeeze both** to retract all four lobes. Release the control to open them.
3. Select **Compare** to see the original and square designs at the same scale.
4. Select **Dimensions** to measure the body at any point in the stroke.

The viewer includes both models. The [reference folder](reference/) holds the original squeeze geometry and spring positions for comparison.
The GLB shows the assembled mechanism at rest. It includes the hardware and the springs under preload.

## Rebuild and check the design

Use Python 3.12 in a virtual environment. Run these commands from the repository root.

```sh
python -m pip install -r shared/cams/requirements.txt
python -m design.products.keychains.poppy_square
python -m design.products.keychains.poppy_square.leaf
python -m design.products.keychains.poppy_square.check_motion
```

The build writes the GLB and viewer to `build/keychains/poppy_square/`.
The spring check covers 129 positions. The motion check covers 1,089 combinations of left and right button positions.

Edit the [rocker arms, buttons and frame](rocker.py), [pivot](pivot.py), or [leaf springs](leaf.py) to change the design.
