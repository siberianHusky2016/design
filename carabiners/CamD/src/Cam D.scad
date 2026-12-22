// Stand-alone accessory for toy cams #1, #2 and #3. Never for climbing.
// Adapted from Daniel Nilsson (Nleinad), Thingiverse 5334642, CC BY-NC-SA 4.0.
use <../../BlockDiamond/src/BlockDiamond.scad>
use <cam-roundover.scad>
use <cam-channels.scad>
use <cam-markings.scad>
use <../../../shared/artwork.scad>

/* [Model] */
output = "Frame and gate"; // [Frame and gate, Engraved frame, Inlay, Blank frame, Gate, Marking test]
length_mm = 77.5; // [70:0.5:106]
rounded = true;
recessed_shoulders = true;
cam_size = 1; // [1:Red, 2:Yellow, 3:Blue]

/* [Markings] */
front = "Mildcountry"; // [Mildcountry, BlockDiamond]
show_emblem = true;
back_mark = true;
depth = 0.6; // [0.2:0.2:0.8]
back_depth = 0.8; // [0.4:0.2:1.0]
preview_black = true;

/* [Hidden] */
// Match the old hook length. The fork fits across the frame, so scale all
// three axes of both parts together. Keep the engraving depth in print mm.
ratio = length_mm / 106.25665;
face = 7 * ratio;
mark_scale = length_mm / 77.5;

frame_color = ["#CB3038", "#FABD15", "#1769BA"][cam_size-1];

module cam_blank() {
    difference() {
        scale(ratio)
            if (rounded)
                round_shoulders() blank("Standard D");
            else
                blank("Standard D");
        if (recessed_shoulders)
            scale([mark_scale,mark_scale,1]) cam_channels(face);
    }
}

// The stem ring at 3.8 mm diameter, with 0.45 mm bars for a 0.4 mm nozzle.
module cam_emblem() {
    scale(3.8/11.02216) translate([-5.51108,-5.46627]) friend_glyph_emblem_ring();
    translate([-1.55,-0.39]) square([3.10,0.45]);
    translate([-1.43,0.52]) square([2.86,0.45]);
}

// Follow the curved flat with the cam's original glyphs. Cut the word at
// spaces between letters, then rotate each slice about its own centre.
module cam_wordmark() {
    if (show_emblem)
        translate([-15.04,-7.49]) rotate(97.4) cam_emblem();

    cuts = [-20.2, -15.64, -14.19, -10.85, -6.66, -2.41, 1.79,
            5.44, 9.07, 12.70, 16.27, 20.2];
    // Centre X, centre Y and tangent angle at the nominal 77.5 mm size.
    spine = [
        [-15.681,-2.368,96.26], [-15.953,0.249,95.61], [-16.150,2.345,95.15],
        [-16.419,5.520,94.53], [-16.704,9.454,93.76], [-16.915,13.031,92.98],
        [-17.068,16.465,92.08], [-17.158,19.648,91.12], [-17.190,22.824,90.02],
        [-17.154,26.020,88.61], [-17.025,29.201,86.65]
    ];
    for (i=[0:len(spine)-1]) {
        p = spine[i];
        cx = (p.y-13.3)/0.875;
        translate([p.x,p.y]) rotate(p.z) scale([0.875,0.855])
            translate([-cx,0]) intersection() {
                friend_left_wordmark();
                translate([cuts[i],-3]) square([cuts[i+1]-cuts[i],6]);
            }
    }
}

module cam_inlay(extra=0) {
    translate([0,0,face-depth])
        linear_extrude(depth+extra)
            if (front == "BlockDiamond")
                scale(ratio) marking(compact=true);
            else
                scale(mark_scale) cam_wordmark();

    if (back_mark)
        translate([0,0,-extra]) linear_extrude(back_depth+extra)
            scale(mark_scale) cam_back_marks();
}

module cam_frame() {
    color(frame_color) difference() {
        cam_blank();
        cam_inlay(0.05);
    }
    if ($preview && preview_black && output != "Marking test")
        color("black") cam_inlay(0.01);
}

module cam_gate() {
    color("#B9C1C5") scale(ratio)
        import("../../BlockDiamond/prints/Universal Gate.stl", convexity=12);
}

if (output == "Frame and gate") {
    cam_frame();
    translate([50,6.768,0]*ratio) cam_gate();
} else if (output == "Engraved frame")
    cam_frame();
else if (output == "Inlay")
    cam_inlay();
else if (output == "Blank frame")
    cam_blank();
else if (output == "Gate")
    cam_gate();
else if (output == "Marking test")
    // Print just the underside of the spine in its normal bed orientation.
    intersection() {
        cam_frame();
        scale([mark_scale,mark_scale,1])
            translate([-23,-14.75,-0.1]) cube([13,49.65,back_depth+1.1]);
    }
