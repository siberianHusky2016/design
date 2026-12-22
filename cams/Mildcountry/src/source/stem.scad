// Cross section of the straight stem, in X/Z. Keep the 16 x 10 envelope
// for the sleeve and stop at a 45 degree tangent on the bed side.
function stem_section(rx, rz) =
    let(steps = 16,
        tangent = atan(rz / rx),
        center = [8 - rx, 5 - rz],
        crown = [for (i = [0:steps])
            let(a = 90 * i / steps) center + [rx * cos(a), rz * sin(a)]],
        lower = [for (i = [steps:-1:0])
            let(a = tangent * i / steps) center + [rx * cos(a), rz * sin(a)]],
        foot = lower[0].x - (5 - lower[0].y),
        side = concat([[foot, -5]], [for (p = lower) [p.x, -p.y]], crown))
    concat(side, [for (i = [len(side)-1:-1:0]) [-side[i].x, side[i].y]]);

module stem_slice(station) {
    translate([0, station.x, 0])
        rotate([90, 0, 0])
            linear_extrude(0.05, center = true)
                if (station.y == 0)
                    square([16, 10], center = true);
                else
                    polygon(stem_section(station.y, station.z));
}

module rounded_stem() {
    // [Y, horizontal radius, vertical radius]. The oval eases into flats
    // beneath the lettering and emblem. Above Y=46 both link stops bear
    // against the original full-height sides. The eye begins below Y=-51.
    sections = [
        [-51, 0, 0], [-46, 2.25, 2.6], [-33.5, 2.25, 2.6],
        [-23, 3.2, 2.6], [-9, 3.2, 2.6],
        [1, 3.2, 4.2], [39, 3.2, 4.2], [46, 0, 0]
    ];
    intersection() {
        import("stem.stl");
        union() {
            translate([-11, -70, -6]) cube([22, 19, 12]);
            for (i = [0:len(sections)-2])
                hull() {
                    stem_slice(sections[i]);
                    stem_slice(sections[i+1]);
                }
            translate([-11, 46, -6]) cube([22, 24, 12]);
        }
    }
}
