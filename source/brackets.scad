use <linkage.scad>

// The upper trigger pivot and lower sleeve joint both use the original Ø6 pins.
// Change only the uninterrupted straight shank between the eye and elastic hook.
module cam_brackets(cam_number) {
    shorten = bracket_pitch(3) - bracket_pitch(cam_number);
    if (shorten == 0) {
        import("original-brackets.stl");
    } else {
        // Both stock brackets lie parallel to X. Their straight sections extend
        // from X=357.87 to 387.51 mm. A small overlap joins the two cut ends.
        splice_x = 367;
        union() {
            intersection() {
                import("original-brackets.stl");
                translate([320, -1, -1])
                    cube([splice_x - 320 + 0.05, 95, 8]);
            }
            translate([-shorten, 0, 0])
                intersection() {
                    import("original-brackets.stl");
                    translate([splice_x + shorten, -1, -1])
                        cube([401 - splice_x - shorten, 95, 8]);
                }
        }
    }
}
