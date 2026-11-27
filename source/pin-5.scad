// Pin 5, the stepped pivot between a trigger link and a sleeve ear.
// Open this file directly to print replacement hardware for both sides.
pin_head_d = 8;
pin_head_t = 2;
link_journal_d = 6;
link_journal_l = 6.8;   // 6.0 mm link plus 0.8 mm running clearance
ear_journal_d = 5;
ear_journal_l = 5.5;    // 5.2 mm ear plus 0.3 mm running clearance

socket_d = 3.2;
socket_depth = 4.2;
socket_chamfer = 0.25;
peg_d = 3.0;
peg_length = 3.8;
peg_chamfer = 0.3;
cap_d = 8;
cap_t = 1.6;

module pin_5() {
    shoulder = pin_head_t + link_journal_l;
    end = shoulder + ear_journal_l;
    // Revolve one section around the pin axis. Each pair is [radius, height].
    rotate_extrude($fn = 96)
        polygon([
            [0, 0],
            [pin_head_d/2, 0], [pin_head_d/2, pin_head_t],
            [link_journal_d/2, pin_head_t], [link_journal_d/2, shoulder],
            [ear_journal_d/2, shoulder], [ear_journal_d/2, end],
            [socket_d/2 + socket_chamfer, end], [socket_d/2, end - socket_chamfer],
            [socket_d/2, end - socket_depth], [0, end - socket_depth]
        ]);
}

module pin_5_cap() {
    end = cap_t + peg_length;
    rotate_extrude($fn = 96)
        polygon([
            [0, 0],
            [cap_d/2, 0], [cap_d/2, cap_t],
            [peg_d/2, cap_t], [peg_d/2, end - peg_chamfer],
            [peg_d/2 - peg_chamfer, end], [0, end]
        ]);
}

module pin_5_set(kit_positions = false) {
    // The assembled toy uses one pin and one cap per link. Print all flanges down.
    centers = kit_positions ? [[477.829, 82.999], [556.923, 4.003]] : [[12, 0], [12, 12]];
    for (p = centers) {
        translate([p[0], p[1], 0]) pin_5();
        translate([p[0] - 12, p[1], 0]) pin_5_cap();
    }
}

pin_5_set();
