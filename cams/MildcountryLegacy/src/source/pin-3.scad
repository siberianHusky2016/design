use <trigger-housing.scad>

// Pin 3 is the sliding trigger guide. Both buttons print flat end down.
// The smooth barrel spans both sleeve walls and the stem. The glue joint
// is entirely inside the removable button, beyond the far sleeve wall.
sleeve_width = housing_depth();
axial_play = 0.4;              // total between the two shoulders
barrel_d = 8;                  // stock sleeve and stem openings are 8.2 mm
grip_span = 40;                // original overall width across both buttons
waist_d = 9;
rim_d = 10.5;
rib_width = 1;
rib_height = 0.2;             // radial relief for painting the two rings
flange_d = 11;
flange_t = 1.6;

guide_peg_d = 4;
guide_peg_l = 5;
socket_clearance = 0.2;        // on diameter
socket_relief = 0.6;           // beyond the peg
lead_in = 0.4;

// Revolve the waist and its two raised rings as a single contour. The cosine
// blends each crest into the grip without a flat underside or a separate shell.
function spool_profile(length) =
    let(rim = rim_d/2, waist = waist_d/2, flange = flange_d/2,
        start = 1.6, end = length - flange_t - 1,
        half = (end - start)/2, inset = rib_width/2 + 0.1)
    assert(waist < rim - 0.15 && rim < flange && half > inset + rib_width/2)
    [
        // Flat foot and 45 degree lead into the rounded outer lip.
        [0, 0], [rim - 0.8, 0], [rim - 0.13, 0.67], [rim - 0.04, 0.79],
        [rim, 0.95], [rim, 1.10], [rim - 0.03, 1.29], [rim - 0.09, 1.45],
        for (i = [0:48])
            let(t = i/24 - 1,
                base = waist + (rim - 0.15 - waist) * t*t,
                d = abs(half * (1 - abs(t)) - inset),
                rib = d < rib_width/2 ? rib_height * (1 + cos(360*d/rib_width))/2 : 0)
            [base + rib, start + (1 + t)*half],
        [flange - 0.28, end + 0.26], [flange - 0.08, end + 0.53],
        [flange - 0.02, end + 0.70], [flange, end + 1], [flange, length]
    ];

module pin_3_part(button = false) {
    barrel_l = sleeve_width + axial_play;
    grip_l = (grip_span - barrel_l) / 2;
    shoulder = grip_l + barrel_l;
    tip = shoulder + guide_peg_l;
    peg_r = guide_peg_d / 2;
    bore_r = peg_r + socket_clearance / 2;
    floor_z = grip_l - guide_peg_l - socket_relief;
    assert(axial_play > 0 && floor_z > 1);
    assert(flange_d > 8.2 && bore_r + lead_in < barrel_d / 2);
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
        polygon(concat(spool_profile(grip_l), button ? socket : shaft));
}

module pin_3_set(kit_positions = false) {
    // Keep the two parts separate in both the complete and replacement STLs.
    translate(kit_positions ? [352.291, 250, 0] : [0, 0, 0]) pin_3_part();
    translate(kit_positions ? [559, 85.181, 0] : [flange_d + 5, 0, 0])
        pin_3_part(button = true);
}

pin_3_set();
