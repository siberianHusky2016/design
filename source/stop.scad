use <linkage.scad>

// The stem slot is 8.2 mm wide, with its round lower end centered 85 mm
// from the axle. In this module +Y points toward the hook and Z spans the stem.
module stop_body(guide_end) {
    contact = guide_end + 4;  // surface touched by the original 8 mm guide pin
    $fn = 100;
    linear_extrude(height = 9.6, center = true)
        difference() {
            union() {
                intersection() {
                    hull() {
                        translate([0, contact]) circle(r = 3.9);
                        translate([0, 85.2]) circle(r = 3.9);
                    }
                    translate([-5, contact]) square([10, 90 - contact]);
                }

                // Slightly proud pads on flexible fingers retain the seated stop.
                for (side = [-1, 1])
                    translate([side * 3.65, 84.95]) circle(r = 0.50);
            }
            for (side = [-1, 1])
                translate([side * 2.65 - 0.35, contact + 1])
                    square([0.70, 90 - contact]);
        }
}

// Each lip hooks over the far end of the slot. The two flat inner faces are
// 10.30 mm apart around the 10 mm stem. They sit beyond the sliding sleeve.
module retaining_lip() {
    translate([-1.6, 0, 0])
        rotate([90, 0, 90])
            linear_extrude(height = 3.2)
                polygon([[87.60, 4.35], [88.60, 5.15], [91.60, 5.15],
                         [91.60, 6.05], [88.80, 6.05], [87.60, 4.85]]);
}

module cam_stop(cam_number) {
    guide_end = closed_guide_distance(cam_number);
    // Stand the flat pin-contact face on the bed; the two lips grow on ramps.
    translate([144, -177, 0])
        rotate([90, 0, 0])
            translate([0, -guide_end - 4, 0])
                union() {
                    stop_body(guide_end);
                    retaining_lip();
                    mirror([0, 0, 1]) retaining_lip();
                }
}
