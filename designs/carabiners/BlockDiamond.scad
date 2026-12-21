// BlockDiamond accessory clips. For non-load-bearing use only.
// Frames adapted from Daniel Nilsson (Nleinad), Thingiverse 5334642, CC BY-NC-SA.
// Each source mesh has a clean, flat upper face at Z = 7 mm.

/* [Model] */
frame = "Standard D"; // [Standard D, Rotation Stop, Tactical Strap]
output = "Engraved frame"; // [Engraved frame, Inlay, Blank frame]

/* [Side marking] */
label = "BlockDiamond";
show_diamond = true;
depth = 0.6; // [0.2:0.2:1.0]
// In F5, show the black infill. F6 exports the selected solid alone.
preview_black = true;

/* [Hidden] */
face_z = 7;
font_name = "Liberation Sans:style=Bold";
$fn = 36;

// A solid diamond with a separate chevron. Keep a clear gap at 0.4 mm nozzle size.
module diamond() {
    polygon([[-2.2,0],[-0.15,2.95],[0.52,2.0],[-0.86,0],
             [0.52,-2.0],[-0.15,-2.95]]);
    polygon([[0,0],[1.08,1.55],[2.16,0],[1.08,-1.55]]);
}

// Follow the slight bow of the spine. The strap slot narrows the lower section.
function spine_x(y) = -23.55 + 0.0019 * pow(y-28, 2)
    - (frame == "Tactical Strap" ? 0.55 * max(0, min(1, (22-y)/7)) : 0);

module on_spine(y) {
    translate([spine_x(y), y])
        rotate(90 - atan(0.0038 * (y-28)))
            children();
}

module marking(compact=false) {
    // Keep the entire word on the flat before the rounded Cam D shoulder.
    shift = compact ? -3.5 : 0;
    if (show_diamond)
        translate([frame == "Tactical Strap" ? 0.10 : 0.20, 0])
            on_spine(0.8 + shift)
                scale(compact ? [1,0.84] : (frame == "Tactical Strap" ? 0.92 : 1)) diamond();
    if (label == "BlockDiamond") {
        // Optical centres for this word in Liberation Sans Bold, in mm.
        stations = [6.50, 9.87, 12.79, 16.74, 20.39, 24.81,
                    28.15, 31.01, 35.93, 40.82, 44.75, 48.70];
        for (i = [0:len(label)-1])
            on_spine(stations[i] + shift)
                translate([0, compact ? -2.17 : -2.25])
                    scale([1, compact ? 0.94 : 1])
                        text(label[i], size=4.7, font=font_name, halign="center");
    } else if (len(label) > 0) {
        // A custom word uses normal font spacing. Check the margins in F5.
        translate([-23.25,26]) rotate(90)
            text(label, size=4.5, font=font_name, spacing=1.05,
                 halign="center", valign="center");
    }
}

module insert(extra=0) {
    translate([0,0,face_z-depth]) linear_extrude(depth+extra) marking();
}

module blank(name=frame) {
    import(str("source/",name,".stl"), convexity=12);
}

if (output == "Blank frame")
    blank();
else if (output == "Inlay")
    color("black") insert();
else {
    color("teal") difference() {
        blank();
        insert(0.05);
    }
    if ($preview && preview_black)
        color("black") insert(0.01);
}
