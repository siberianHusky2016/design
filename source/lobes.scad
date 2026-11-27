use <lobe-profile.scad>
use <linkage.scad>

// Sweep the opposite trigger pin near the open stop. The extra 0.45 mm of
// radial room on #1 clears the opposing lobe even with a little joint play.
module opposite_pin_relief(cam_number) {
    hull()
        for (delta = [-1.5, 1.5]) {
            angle = stock_open_angle() + delta;
            pin = follower_at_angle(cam_number, angle);
            rotate(-angle)
                translate([-pin.x, pin.y]) circle(r = 3.45);
        }
}

module toy_lobe(cam_number) {
    factor = lobe_scale(cam_number);
    follower = follower_center(cam_number);
    collar_radius = 8.723125;
    cut_overlap = 0.02;
    $fn = 120;

    difference() {
        union() {
            linear_extrude(height = 6)
                difference() {
                    union() {
                        scale([factor, factor]) original_lobe_profile();
                        translate(follower) circle(r = 4.5);
                    }
                    if (cam_number == 1)
                        opposite_pin_relief(cam_number);
                }
            cylinder(r = collar_radius, h = 6.5);
        }

        // Through axle bore. The extra half millimetre on the collar is the
        // original axial spacing between neighboring lobes.
        translate([0, 0, -cut_overlap])
            cylinder(d = 8.2, h = 6.5 + 2 * cut_overlap);

        // The pin enters the inner face. Its blind Ø6.2 mm socket has
        // 4 mm engagement depth and a 2 mm floor on the opposite face.
        translate([follower.x, follower.y, 2])
            cylinder(d = 6.2, h = 4 + cut_overlap);
    }
}

module cam_lobes(cam_number) {
    // Positions are the four original axle centers in the laid-out STL.
    // Both hands lie with their broad face on the print bed.
    for (pose = [[126.803625, 11.007771, 1], [13.641398, 160.053292, 1],
                 [137.023916, 139.227397, -1], [204.648859, 244.992202, -1]])
        translate([pose.x, pose.y, 0])
            scale([1, pose.z, 1])
                toy_lobe(cam_number);
}
