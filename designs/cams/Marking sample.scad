// Optional paint test. Use the same filament, layer height and orientation as the stem.
use <source/artwork.scad>

// Keep the word on a vertical wall and the emblem on the horizontal face.
// The 2 mm reduction on either side of the midplane preserves layer alignment
// at 0.20 mm. The marks themselves are full size.
height = 6;
overlap = 0.02;
difference() {
    union() {
        translate([-7,-22,0]) cube([14,44,height]);
        translate([0,-10.48073,height-overlap])
            linear_extrude(0.4 + overlap) friend_top_emblem();
    }
    translate([-7-overlap,0,height/2 + 0.19822])
        rotate([90,0,-90])
            translate([0,0,-0.5-overlap])
                linear_extrude(0.5 + overlap) friend_left_wordmark();
}
