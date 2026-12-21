use <trigger-housing.scad>

// One full-width journal passes through both fins and the centered link.
// The two equal flanges seat on the shaft ends, leaving the fins free.
pin_head_d = 8;
pin_head_t = 2;
journal_length = housing_depth() + 0.4;
socket_d = 3.2;
socket_depth = 4.2;
socket_chamfer = 0.25;
peg_d = 3.0;
peg_length = 3.8;
peg_chamfer = 0.3;

module pin_5(cap = false) {
    end = pin_head_t + journal_length;
    tip = pin_head_t + peg_length;
    flange = [
        [0, 0], [pin_head_d/2 - 0.4, 0],
        [pin_head_d/2, 0.4], [pin_head_d/2, pin_head_t]
    ];
    shaft = [
        [pivot_diameter()/2, pin_head_t], [pivot_diameter()/2, end],
        [socket_d/2 + socket_chamfer, end],
        [socket_d/2, end - socket_chamfer],
        [socket_d/2, end - socket_depth], [0, end - socket_depth]
    ];
    button = [
        [peg_d/2, pin_head_t], [peg_d/2, tip - peg_chamfer],
        [peg_d/2 - peg_chamfer, tip], [0, tip]
    ];
    rotate_extrude($fn = 96)
        polygon(concat(flange, cap ? button : shaft));
}

module pin_5_set(kit_positions = false) {
    // Two pins and two caps, all flange down.
    centers = kit_positions ? [[477.829, 82.999], [556.923, 4.003]] : [[12, 0], [12, 12]];
    for (p = centers) {
        translate([p[0], p[1], 0]) pin_5();
        translate([p[0] - 12, p[1], 0]) pin_5(cap = true);
    }
}

pin_5_set();
