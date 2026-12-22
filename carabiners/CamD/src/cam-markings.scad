// Decorative marks on the reverse of the Cam D. Dimensions in mm at 77.5 mm.
// The stroke and the space between letters both have to survive the first layer.
module mark_stroke(points, width=0.84) {
    for (i=[0:len(points)-2])
        hull() for (j=[i,i+1]) translate(points[j]) circle(d=width, $fn=28);
}

module axis_arrow(length, head, half_width) {
    tip = length/2 - 0.42;
    mark_stroke([[-tip,0], [tip,0]]);
    for (s=[-1,1])
        mark_stroke([[s*(tip-head),-half_width], [s*tip,0], [s*(tip-head),half_width]]);
}

// The gap between nose and gate must stay open after the wider stroke.
module open_gate_symbol() {
    mark_stroke([
        [-1.48,-1.70], [-1.88,-1.76], [-2.22,-1.61], [-2.49,-1.21],
        [-2.80,-0.44], [-3.00,0.43], [-2.97,0.96], [-2.78,1.37],
        [-2.43,1.64], [-1.80,1.76], [0.40,1.72], [1.81,1.56],
        [2.49,1.41], [2.86,1.19], [3.00,0.76], [2.96,0.30],
        [2.66,-0.29], [2.13,-0.82], [1.76,-0.96], [1.45,-0.91],
        [-0.51,0.09]
    ]);
}

module cam_letter(glyph, width) {
    // Expand each outline separately. Spacing is independent of the font side bearings.
    r = glyph == "1" ? 0.16 : 0.10;
    offset(r=r, $fn=24)
        resize([width-2*r,4.20-2*r])
            text(glyph, size=4, font="Liberation Sans:style=Bold",
                 halign="center", valign="center", $fn=32);
}

// Rounded ends keep the middle of the zero open on a 0.4 mm nozzle.
module cam_zero() {
    difference() {
        hull() for (y=[-0.61,0.61]) translate([0,y]) circle(d=2.98, $fn=40);
        hull() for (y=[-0.61,0.61]) translate([0,y]) circle(d=1.22, $fn=40);
    }
}

module cam_back_marks() {
    translate([3.637595,9.99107]) rotate(90) mirror([1,0]) {
        translate([-22.05,20.43]) rotate(6.0) cam_letter("2",2.74);
        translate([-18.55,20.70]) rotate(2.9) cam_letter("2",2.74);
        translate([-14.86,20.81]) rotate(0.9) cam_letter("N",3.14);
        translate([-9.90,20.80]) rotate(-1.1) axis_arrow(5.20,1.15,1.18);

        translate([-4.56,20.63]) rotate(-2.6) cam_letter("7",2.72);
        translate([-0.95,20.44]) rotate(-3.5) cam_letter("N",3.14);
        translate([3.12,20.16]) rotate(85.7) axis_arrow(4.66,1.10,1.19);

        translate([7.15,19.82]) rotate(-5.1) cam_letter("1",2.12);
        translate([10.41,19.52]) rotate(-5.8) cam_zero();
        translate([14.17,19.11]) rotate(-6.8) cam_letter("N",3.14);
        translate([19.94,18.32]) rotate(-9.0) open_gate_symbol();
    }
}
