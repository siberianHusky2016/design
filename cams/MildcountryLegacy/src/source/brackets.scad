use <linkage.scad>

// The shoulder is 6 mm thick like the link. Its four-millimetre contact face
// sits on the same side as the elastic hook. The gussets extend into the shank.
module bracket_shoulder(cam_number) {
    land = shoulder_contact_points(cam_number);
    pitch = bracket_pitch(cam_number);
    linear_extrude(height = 6)
        if (cam_number == 1)
            // Tie the stop into the shank and the outside of the eye.
            // Return along the rim of the eye, clear of its 3.1 mm bore.
            polygon([[pitch - 8.5, 2.8], land[0], land[1],
                     [pitch + 2, -3.9], [pitch - 3, -3], [pitch - 4.5, 2.8]]);
        else
            polygon([[land[0].x - 4, 2.8], land[0], land[1], [land[1].x + 4, 2.8]]);
}

// Select a lengthwise section from both links in the original print layout.
module bracket_section(x_min, x_max) {
    intersection() {
        import("original-brackets.stl");
        translate([x_min, -1, -1]) cube([x_max - x_min, 95, 8]);
    }
}

module cam_brackets(cam_number) {
    if (cam_number == 3) {
        import("original-brackets.stl");
    } else {
        extension = bracket_pitch(cam_number) - bracket_pitch(3);
        sleeve_eye_x = 331.18668;

        // The stock shank has a constant section from X=357.87 to 387.51.
        // Shorten (#1) or extend (#2) only that run. The small overlap
        // joins the two sections without changing either hole or the hook.
        splice = sleeve_eye_x + 36;
        union() {
            bracket_section(320, splice + extension + 0.05);
            translate([extension, 0, 0]) bracket_section(splice, 401);
            for (sleeve_eye_y = [4.74976, 87.25052])
                translate([sleeve_eye_x, sleeve_eye_y, 0])
                    bracket_shoulder(cam_number);
        }
    }
}
