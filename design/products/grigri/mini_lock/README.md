# GRIGRI Mini · Orange sliding lock

[One A1 plate](../../../../releases/grigri/v3/Orange-lock/One-plate-A1.3mf) · [Plate preview](../../../../releases/grigri/v3/Orange-lock/One-plate.png) · [Play the assembly](../../../../releases/grigri/v3/Orange-lock/One-plate.html)

The two halves make one 44.29 × 25.80 × 18.92 mm decorative keychain. The joint needs no glue or screws. Three wide heads fit under the lips of the white slots. A flexible white catch resists reverse travel. The split ring passes through both halves and limits travel if the catch wears.

**Never use this keychain for climbing or load support.** The CAD and sliced paths passed the fit checks. Physical fit, wear and retention remain untested.

## One plate with orange rivets

[![One A1 bed with the PLA front at the rear right and the PETG back at the front left](../../../../releases/grigri/v3/Orange-lock/One-plate.png)](../../../../releases/grigri/v3/Orange-lock/One-plate-A1.3mf)

The A1 prints the front first. At 6.0 mm it changes from white PLA to orange PLA. Both raised rivets and the small heel detail print in orange. The last change loads black PETG for the back, studs and removable supports. The shape and lock stay the same.

| A1 slice | Filament changes | Estimated purge | Total filament | Time |
|---|---:|---:|---:|---:|
| One plate, orange rivets | 2 | 1.24 g | 11.14 g | 1 h 04 min |
| One plate, white rivets, comparison only | 10 | 5.06 g | 14.95 g | 1 h 19 min |

1. Use a 0.4 mm nozzle and textured PEI. Keep the saved bed temperature of 65 °C.
2. Match project slots 1, 2 and 3 to white PLA Basic, orange PLA Basic and black PETG Basic, respectively.
3. Keep **By object**, the saved positions and supports under the black back. Leave timelapse and the prime tower off.
4. After the bed cools, remove the parts and [join the halves](#join-the-halves).

The slicer leaves about 159 mm between the parts, including the supports. The A1 profile requires 73 mm of horizontal clearance. The purge goes to the chute. Neither the lock nor the supports use mixed purge material.

## Optional fit test

[White PLA socket](../../../../releases/grigri/v3/Orange-lock/Fit-01-White-PLA-A1.3mf) · [Black PETG stud](../../../../releases/grigri/v3/Orange-lock/Fit-02-Black-PETG-A1.3mf)

The two samples take about 29 minutes and 2.76 g in total. They reproduce the upper stud and catch. They cannot check alignment across all three studs.

1. Print each sample separately. Keep the arrow and stud up on their respective plates.
2. Point both rounded ends in the same direction.
3. Lower the large opening of the white sample onto the black stud.
4. Slide the white sample along the arrow until the ends align.
5. Check that the catch returns behind the stud. Pull the faces apart gently to check retention.
6. If the parts bind, rock, crack or release easily, stop. Do not force them.

## Separate plates with white rivets

[Two-plate preview](../../../../releases/grigri/v3/Orange-lock/Plates.png) · [White-rivet assembly](../../../../releases/grigri/v3/Orange-lock/Assembly.html)

Use the A1 with a 0.4 mm nozzle and textured PEI. Turn off timelapse. Match each project slot to the actual spool. Use white **PLA** for the front, even if a white PETG spool is already in the AMS.

| Project | Slots | Orientation | Time | Material |
|---|---|---|---:|---:|
| [01 · Front](../../../../releases/grigri/v3/Orange-lock/01-Orange-White-PLA-A1.3mf) | 1 white PLA Basic, 2 orange PLA Basic | Engraving up, sockets down. Keep the prime tower. No supports. | 60 min | 11.0 g |
| [02 · Back](../../../../releases/grigri/v3/Orange-lock/02-Black-PETG-A1.3mf) | 1 black PETG Basic | Grip down, studs up. Keep the bed supports. | 32 min | 4.4 g |

The estimates include startup, supports and purge. Allow extra time for the plate change and assembly. The back uses black PETG for the rear pivot heads. The spine beside the cam is white.

## Join the halves

The white-rivet illustration shows the same joint as the orange-rivet version.

![Match the three studs, slide the front up and fit the split ring.](../../../../releases/grigri/v3/Orange-lock/How-it-locks.png)

1. Let the parts cool. Remove supports from the back and the grip channel.
2. Clear the eyes and slots of loose strands. Leave the narrow tongue beside the upper slot intact.
3. Hold the back with the studs up and the eye at the bottom.
4. Keep the orange face up. Start with the front eye 7.8 mm below the back eye.
5. Lower all three round openings over the studs. Hold the halves flat.
6. Slide the front 7.8 mm toward the nose until the eyes align.
7. Check for a flush seam, resistance to reverse travel and no separation under a gentle pull.
8. Fit a 20 mm split ring through both eyes. The CAD uses 1.25 mm wire.

In the offline viewer, select **Mating faces** to identify the slots. Select **Catch** and **Replay slide** to see the tongue flex. Teal identifies the catch in the viewer and removable supports in the plate image.

## Rebuild

The first build command writes the single plate and its viewer to `build/grigri/mini-lock-one/`. The separate plates and their viewer go to `build/grigri/mini-lock/`.

```sh
python -m design.products.grigri.mini_lock.check
python -m design.products.grigri.mini_lock.one_plate
python -m design.products.grigri.mini_lock.printing
python -m design.products.grigri.mini_lock.coupon
python -m design.products.grigri.mini_lock.viewer
```

The studs have 6.2 mm heads and 3.8 mm stems. The slot openings measure 6.9 mm across. The 4.2 mm tracks leave 0.20 mm of nominal clearance on each side. The straight section of each lip overlaps the head by 1.0 mm per side. The contact check models the catch as a cantilever. It does not predict holding force or fatigue life.
