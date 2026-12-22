// Recess both faces of the Cam D shoulders, leaving the spine and gate seats solid.
use <cam-roundover.scad>

// Cubic Bezier chains along the middle of each shoulder at 77.5 mm length.
small_bend = [
    [-13.38,-16.22], [-12.63,-19.01], [-11.75,-21.44], [-9.09,-23.16],
    [-6.98,-24.53], [-4.21,-24.58], [-1.40,-23.71]
];
large_bend = [
    [-16.19,35.93], [-15.52,39.18], [-14.14,42.03], [-10.87,43.55],
    [-8.39,44.70], [-5.86,44.56], [-1.96,43.86],
    [3.32,42.91], [7.24,41.08], [12.48,38.41],
    [14.94,37.16], [16.86,35.77], [18.34,34.45]
];

// Each station is a centre and an outward unit normal. Sweep a semicircle
// around each end so the two rims meet without a corner.
function end_arc(p,n) = [for (a=[10:10:170])
    [p, n*cos(a) + [n.y,-n.x]*sin(a)]];

function channel_rim(curve) =
    let(path=stations(curve), last=len(curve)-1, end=curve[last],
        v=end-curve[last-1], left=[-v.y,v.x]/norm(v))
    concat([for (s=path) [s[0],-s[1]]], [[end,left]],
           end_arc(end,left), [[end,-left]],
           [for (i=[len(path)-1:-1:0]) path[i]], end_arc(path[0][0],path[0][1]));

// The wider bed-side opening narrows on a 45 degree bevel. At the roof
// the slicer bridges just 2.4 mm across. The opposite face has a softer lip.
module channel_cut(rim, bed) {
    section = bed ? [[2.05,-0.05],[1.2,0.8]]
                  : [[1.64,-0.05],[1.42,0.06],[1.32,0.17],
                     [1.05,0.64],[0.92,0.76],[0.76,0.8]];
    n = len(rim);
    k = len(section)-1;
    points = [for (q=section, s=rim)
        let(p=s[0]+s[1]*q.x) [p.x,p.y,q.y]];
    faces = concat(
        [[for (i=[n-1:-1:0]) i]], [[for (i=[0:n-1]) k*n+i]],
        [for (j=[0:k-1], i=[0:n-1])
            let(a=j*n+i, b=j*n+(i+1)%n)
            each [[a,b,b+n],[a,b+n,a+n]]]);
    polyhedron(points,faces,convexity=8);
}

module cam_channels(height) {
    for (curve=[small_bend,large_bend]) {
        rim = channel_rim(curve);
        channel_cut(rim, true);
        translate([0,0,height]) mirror([0,0,1]) channel_cut(rim, false);
    }
}
