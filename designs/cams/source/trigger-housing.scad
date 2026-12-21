use <linkage.scad>

// The housing slides along Y. Both pivot pins and the orange guide run
// along Z. The two fins straddle each link, centered on the stem.
function housing_depth() = 16.4;
function pivot_diameter() = 6;
link_gap = 6.8;
stem_window = [16.4, 10.4];
wall_x = 11.2;
half_height = 10;
bevel = 0.6;

// Nominal hole extrema lie on layer midplanes at 0.20 mm. An extra
// 0.05 mm above and below avoids rounding the opening down a layer.
module cross_bore(d) {
    scale([1, (d + 0.1)/d, 1])
        cylinder(d = d, h = housing_depth() + 2, center = true);
}

// Hull the two round pivot bosses down to a flat, self-supporting foot.
// Set back the outside rim only, leaving the inner bearing faces flat.
module trigger_fin() {
    joint = sleeve_joint(0);
    half = housing_depth()/2;
    hull()
        for (inset = [0, bevel]) {
            height = half - bevel + inset - link_gap/2;
            translate([0, 0, link_gap/2]) {
                for (side = [-1, 1])
                    translate([side*joint.x, joint.y, 0])
                        cylinder(r = half_height - joint.y - inset, h = height);
                translate([-wall_x, -half_height + inset, 0])
                    cube([2*wall_x, 1, height]);
            }
        }
}

module trigger_housing() {
    $fn = 96;
    joint = sleeve_joint(0);
    assert(housing_depth() > link_gap && link_gap > 6);
    difference() {
        union() {
            trigger_fin();
            mirror([0, 0, 1]) trigger_fin();
            // Retain the taper above the eyes so the links can swing inward.
            hull() {
                translate([-wall_x, -half_height, -link_gap/2])
                    cube([2*wall_x, half_height + joint.y, link_gap]);
                translate([1 - wall_x, half_height - 1, -link_gap/2])
                    cube([2*wall_x - 2, 1, link_gap]);
            }
        }
        cube([stem_window.x, 2*half_height + 2, stem_window.y], center = true);
        cross_bore(8.2);
        for (side = [-1, 1])
            translate([side*joint.x, joint.y, 0])
                cross_bore(pivot_diameter() + 0.2);
    }
}

module housing_for_print(kit_positions = false) {
    translate(kit_positions ? [247.8, 36.99425, half_height] : [0, 0, half_height])
        rotate([90, 0, 90]) trigger_housing();
}

housing_for_print();
