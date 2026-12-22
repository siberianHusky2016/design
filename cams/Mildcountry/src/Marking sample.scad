// Optional paint test. Use the same filament, layer height and orientation as the stem.
output = "Marking sample";
include <source/cam.scad>

// Keep the word on a vertical wall and the emblem on the horizontal face.
// The 2 mm reduction on either side of the midplane preserves layer alignment
// at 0.20 mm. The marks themselves are full size.
height = 6;
difference() {
    union() {
        translate([-7,-22,0]) cube([14,44,height]);
        translate([0,-12.48073,height-overlap])
            linear_extrude(emblem_height + overlap) friend_top_emblem();
    }
    translate([0,-12.48073,0]) underside_number("1");
    translate([-7,0,height/2 + 0.19822])
        rotate([90,0,-90])
            engraving(side_recess) brand();
}
