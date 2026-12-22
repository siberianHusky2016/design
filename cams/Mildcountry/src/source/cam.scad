use <../../../../shared/artwork.scad>
use <brackets.scad>
use <lobes.scad>
use <pin-3.scad>
use <pin-5.scad>
use <stem.scad>
use <trigger-housing.scad>

/* [Common markings] */
size_font_mm = 8;
brand_label = "MILDCOUNTRY";
side_label = "2.2N";

/* [Surface depths (mm)] */
size_recess = 1.2;
side_recess = 0.5;
emblem_height = 0.4;

/* [Hidden] */
overlap = 0.02;
stem_origin = [113.931175, -138.252686, 5];
label_font = "Liberation Sans:style=Bold";

// The local XY plane is the face. Positive Z points out of the material.
module engraving(depth) {
    translate([0, 0, -depth])
        linear_extrude(height = depth + overlap)
            children();
}

module brand() {
    if (brand_label == "MILDCOUNTRY")
        friend_left_wordmark();
    else
        text(brand_label, size = 4, font = label_font, halign = "center", valign = "center");
}

module side_mark() {
    if (side_label == "2.2N")
        friend_right_marking();
    else {
        // Right-align replacement text so it always ends before the arrow.
        translate([0.8, 0])
            text(side_label, size = 4, font = label_font, halign = "right", valign = "center");
        translate([1.76729, -1.69402]) friend_print_arrow();
    }
}

// The underside is printed on the bed. Leave six 0.20 mm layers for
// paint before bridging the numeral. The sample uses this same cutter.
module underside_number(label) {
    rotate([180, 0, 0])
        engraving(size_recess)
            text(label, size = size_font_mm, font = label_font,
                 halign = "center", valign = "center");
}

module marked_stem() {
    difference() {
        union() {
            rounded_stem();
            translate([0, -41.64745, 5 - overlap])
                linear_extrude(height = emblem_height + overlap)
                    friend_top_emblem();
        }

        translate([0, -41.64745, -5]) underside_number(size_label);

        translate([-8, -29.16672, 0.19822])
            rotate([90, 0, -90])
                engraving(side_recess) brand();

        translate([8, -33.93429, 0])
            rotate([90, 0, 90])
                engraving(side_recess) side_mark();
    }
}

show_common = output == "All parts" || output == "Common parts";
show_unique = output == "All parts" || output == "Unique parts";
show_head = show_unique || output == "Head kit only";

if (show_common)
    import("stock-pins.stl");

if (show_common || output == "Kit hardware") {
    housing_for_print(kit_positions = true);
    pin_3_set(kit_positions = true);
    pin_5_set(kit_positions = true);
}

if (output == "Trigger housing")
    housing_for_print();

if (output == "Pin 3 set")
    pin_3_set();

if (output == "Pin 5 set")
    pin_5_set();

if (show_head || output == "Lobes only")
    cam_lobes(cam_number);

if (show_head || output == "Trigger links only")
    cam_brackets(cam_number);

if (show_unique || output == "Stem only")
    translate(stem_origin) marked_stem();
