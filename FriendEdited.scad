use <source/artwork.scad>

/* [Markings] */
// Underside size. Keep the quotes for decimal sizes such as "0.75".
size_label = "2";
size_font_mm = 4;
brand_label = "MILDCOUNTRY";
side_label = "2.2N";

/* [Surface depths (mm)] */
size_recess = 0.4;
side_recess = 0.5;
emblem_height = 0.4;

/* [View and export] */
output = "All parts"; // [All parts, Stem only]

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

module marked_stem() {
    difference() {
        union() {
            import("source/stem.stl");
            translate([0, -39.64745, 5 - overlap])
                linear_extrude(height = emblem_height + overlap)
                    friend_top_emblem();
        }

        translate([0, -40.60539, -5])
            rotate([180, 0, 0])
                engraving(size_recess)
                    text(size_label, size = size_font_mm, font = label_font,
                         halign = "center", valign = "center");

        translate([-8, -29.16672, 0.19822])
            rotate([90, 0, -90])
                engraving(side_recess) brand();

        translate([8, -33.93429, 0])
            rotate([90, 0, 90])
                engraving(side_recess) side_mark();
    }
}

if (output == "All parts")
    import("source/other-parts.stl");

translate(stem_origin) marked_stem();
