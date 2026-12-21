// Pin 3 is the sliding trigger guide. Both buttons print flat end down.
// The smooth barrel spans both sleeve walls and the stem. The glue joint
// is entirely inside the removable button, beyond the far sleeve wall.
sleeve_width = 16.4;
axial_play = 0.4;              // total between the two shoulders
barrel_d = 8;                  // stock sleeve and stem openings are 8.2 mm
grip_span = 40;                // original overall width across both buttons
grip_d = 8.4;
flange_d = 11;
flange_t = 1.6;
end_bevel = 0.6;

guide_peg_d = 4;
guide_peg_l = 5;
socket_clearance = 0.2;        // on diameter
socket_relief = 0.6;           // beyond the peg
lead_in = 0.4;

module pin_3_part(button = false) {
    barrel_l = sleeve_width + axial_play;
    grip_l = (grip_span - barrel_l) / 2;
    shoulder = grip_l + barrel_l;
    tip = shoulder + guide_peg_l;
    peg_r = guide_peg_d / 2;
    bore_r = peg_r + socket_clearance / 2;
    floor_z = grip_l - guide_peg_l - socket_relief;
    ramp = (flange_d - grip_d) / 2;
    assert(axial_play > 0 && floor_z > 1 && grip_l > flange_t + ramp + end_bevel);
    assert(flange_d > grip_d && flange_d > 8.2 && bore_r + lead_in < barrel_d / 2);

    // Radius, height. A 45 degree ramp supports the flange on either piece.
    grip = [
        [0, 0], [grip_d/2 - end_bevel, 0], [grip_d/2, end_bevel],
        [grip_d/2, grip_l - flange_t - ramp],
        [flange_d/2, grip_l - flange_t], [flange_d/2, grip_l]
    ];
    shaft = [
        [barrel_d/2, grip_l], [barrel_d/2, shoulder],
        [peg_r, shoulder], [peg_r, tip - lead_in],
        [peg_r - lead_in, tip], [0, tip]
    ];
    socket = [
        [bore_r + lead_in, grip_l], [bore_r, grip_l - lead_in],
        [bore_r, floor_z], [0, floor_z]
    ];
    rotate_extrude($fn = 96)
        polygon(concat(grip, button ? socket : shaft));
}

module pin_3_set(kit_positions = false) {
    // Keep the two parts separate in both the complete and replacement STLs.
    translate(kit_positions ? [352.291, 250, 0] : [0, 0, 0]) pin_3_part();
    translate(kit_positions ? [559, 85.181, 0] : [flange_d + 5, 0, 0])
        pin_3_part(button = true);
}

pin_3_set();
