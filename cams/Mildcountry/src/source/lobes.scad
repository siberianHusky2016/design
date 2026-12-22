use <lobe-profile.scad>
use <linkage.scad>

// Cut at actual size so the small cam gets the same depth and width as #3.
// Keep an uninterrupted row, including over the trigger-pin socket.
module rim_grooves(cam_number, crown) {
    groove_radius = 0.85;
    groove_depth = 0.70;
    stations = [16, 20, 26][cam_number - 1];
    factor = lobe_scale(cam_number);
    radius = factor * rim_radius();
    first = rim_start() + 2.5 / radius * 180 / PI;
    last = rim_end() - 4 / radius * 180 / PI;
    follower = follower_center(cam_number);

    for (i = [0:stations-1]) {
        angle = first + (last - first) * i / (stations - 1);
        pos = factor * rim_point(angle, crown)
            + (groove_radius - groove_depth) * [cos(angle), sin(angle)];
        // The link eye has radius 4.75. Keep it below the groove roots,
        // including on #1 where a scaled circular rim would expose the pin.
        assert(norm(pos - follower) - groove_radius > 4.85);
        translate(pos) circle(r = groove_radius, $fn = 48);
    }
}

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
    // Extra rim height in finished millimetres, converted to profile units.
    crown = [2.2, 1.35, 0][cam_number - 1] / factor;
    // On #3 the original window arcs share the collar circle. Rounding
    // down by 0.003125 mm avoids slivers between their different facets.
    collar_radius = cam_number == 3 ? 8.72 : 8.723125;
    cut_overlap = 0.02;
    $fn = 120;

    difference() {
        union() {
            linear_extrude(height = 6)
                difference() {
                    union() {
                        scale([factor, factor]) smooth_lobe_profile(crown);
                        // Reinforce the window side of the socket.
                        translate(follower) circle(r = 4.5);
                    }
                    rim_grooves(cam_number, crown);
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
