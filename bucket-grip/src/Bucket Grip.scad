// Bucket grip V2, mm. Lift the open saddle onto the attached handle from
// below. Wrap the two straps around the outside and close them on top.
// As exported, +Y points through the opening and +Z follows the hand span.

/* [Part] */
part = "Grip"; // [Grip, Fit sample]

/* [Fit] */
// Full thickness over both raised rims, perpendicular to the handle arc.
handle_thickness = 14; // [10:0.1:16]
side_clearance = 0.5; // [0.15:0.05:0.9]
// Radius of the concave edge. For chord C and rise A, R = C*C/(8*A)+A/2.
inner_radius = 150; // [135:1:210]

/* [Finger rests] */
// Four fingers lie between the bands. Pitch also adjusts the overall length.
finger_pitch = 20.5; // [18:0.5:22]
// Relief relative to the smooth underside. Zero gives a continuous oval.
finger_depth = 3.4; // [0:0.1:4]

/* [Hidden] */
slot = handle_thickness + 2*side_clearance;
span = 2*finger_pitch;
band = span + 10;
half = span + 22;
groove_depth = 2.6;
sample = part == "Fit sample";
start = -half;
finish = sample ? -span : half;
assert(handle_thickness>=10 && handle_thickness<=16 && side_clearance>=0.15 && side_clearance<=0.9);
assert(inner_radius>=135 && inner_radius<=210);
assert(finger_pitch>=18 && finger_pitch<=22 && finger_depth>=0 && finger_depth<=4);
assert(sample || part=="Grip");
echo(str("Slot ",slot," mm. Length ",finish-start," mm. Band spacing ",2*band," mm."));

function sq(x) = x*x;
function seat(s) = sqrt(sq(inner_radius)-sq(s)) - inner_radius;
// Each well blends smoothly into the next. Ease both the bottom
// and sides toward each finger, with a tangent join to each end shoulder.
function rest(x) =
    let (w=(1-cos(360*min(span,x)/finger_pitch))/2)
    finger_depth*w*(1+0.38*(1-w));
// Each strap has a 10 mm wide seat. The 5 mm transitions
// are rounded and print without horizontal shelves.
function ramp(x) = x<=0 ? 0 : x<1 ? sq(x)/8 :
                   x<=4 ? (x-0.5)/4 : x<5 ? 1-sq(5-x)/8 : 1;
function track(x) = ramp(10-abs(x-band));
// Flatten the outside near each strap while the seat keeps its true arc.
function approach(x) = let(t=min(1,x/(band-5))) sq(t)+2*(1-t)*pow(t,6);
function section(s) =
    let (x = abs(s),
         rel = rest(x),
         g = track(x),
         end_roll = sq(max(0,1-(half-x)/3)),
         floor_y = seat(s),
         a = slot/2 + 0.4*end_roll,
         b = max(19,slot/2+11.5) - 0.42*rel - groove_depth*g - 1.1*end_roll,
         low = -16 - 5.7*approach(x) + rel + groove_depth*g + 1.1*end_roll,
         mid = 2.5 - 8*approach(x),
         high = 21 - 23*sq(x/half) - 0.9*g - 0.08*end_roll,
         nose = 3.8,
         root = 0.35,
         side = concat(
             [for (i=[0:28]) let(t=i*90/28)
                 [b*sin(t), mid+(low-mid)*cos(t)]],
             [for (i=[1:20]) let(t=i*90/20)
                 [a+nose+(b-a-nose)*cos(t), mid+(high-mid)*sin(t)]],
             [for (i=[1:12]) let(t=i*90/12)
                 [a+nose*(1-sin(t)), high-nose*(1-cos(t))]],
             [for (i=[0:4]) let(t=i*90/4)
                 [a-root*(1-cos(t)), floor_y+root*(1-sin(t))]]
         ))
    concat(side, [for (i=[len(side)-1:-1:1]) [-side[i].x,side[i].y]]);

// Connect the transverse outlines with triangles. The entire centre
// stays closed under the handle. There are no through holes or tunnels.
module saddle() {
    stations = [for (s=[start:0.5:finish]) s];
    n = len(section(0));
    m = len(stations);
    points = [for (s=stations) for (p=section(s)) [p.x,p.y,s-start]];
    faces = concat(
        [[for (j=[0:n-1]) j]],
        [for (i=[0:m-2]) for (j=[0:n-1])
            let (a=i*n+j, b=i*n+(j+1)%n)
            each [[a,a+n,b+n],[a,b+n,b]]],
        [[for (j=[n-1:-1:0]) (m-1)*n+j]]
    );
    polyhedron(points,faces,convexity=16);
}
color("#ED762C") saddle();
