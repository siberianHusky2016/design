// Planar linkage of the toy, in millimetres. The axle is the origin. At zero
// rotation the follower socket is above and right of it. The guide slides
// down the stem; the sleeve joint is 16.2 mm right and 5 mm above the guide.
stock_follower = [17.4260773, 20.4341834];
sleeve_joint_offset = [16.2, 5];
stock_bracket_pitch = 65;
stock_guide_limits = [50, 85];
stock_open_width = 84.5102468; // Width across the original lobes at the open stop.
open_widths = [52.1, 64.9, stock_open_width];

function lobe_scale(cam_number) =
    assert(cam_number == 1 || cam_number == 2 || cam_number == 3,
           "Expected toy cam size 1, 2 or 3")
    open_widths[cam_number - 1] / stock_open_width;

function follower_center(cam_number) = lobe_scale(cam_number) * stock_follower;

function sleeve_joint(guide_distance) = sleeve_joint_offset - [0, guide_distance];

// Solve the axle–follower–sleeve triangle for the source geometry. The two end
// positions give rotations of approximately -1.483 and -84.189 degrees.
function stock_lobe_angle(guide_distance) =
    let(joint = sleeve_joint(guide_distance),
        a = norm(joint), b = norm(stock_follower), c = stock_bracket_pitch,
        included_angle = acos((a*a + b*b - c*c) / (2*a*b)))
    atan2(joint.y, joint.x) + included_angle - atan2(stock_follower.y, stock_follower.x);

function stock_open_angle() = stock_lobe_angle(stock_guide_limits[0]);

function follower_at_angle(cam_number, angle) =
    let(p = follower_center(cam_number))
    [p.x * cos(angle) - p.y * sin(angle), p.x * sin(angle) + p.y * cos(angle)];

// #1 returns to the axle end of the slot, exposing the whole wordmark.
// #2 and #3 retain the original full-squeeze stop at the thumb end.
function bracket_pitch(cam_number) =
    let(distance = stock_guide_limits[cam_number == 1 ? 0 : 1],
        socket = follower_at_angle(cam_number, stock_lobe_angle(distance)))
    norm(socket - sleeve_joint(distance));

function guide_distance(cam_number, angle) =
    let(socket = follower_at_angle(cam_number, angle),
        pitch = bracket_pitch(cam_number),
        dx = socket.x - sleeve_joint_offset.x)
    sleeve_joint_offset.y - socket.y + sqrt(pitch*pitch - dx*dx);

// #1 stops at full squeeze just below the follower. #2 stops at full open
// partway along the link. Both bear on the stem's straight side at X = 8.
// Return its two contact points in the flat link's coordinates: +X goes from
// sleeve eye to follower eye, and the elastic hook points toward negative Y.
function shoulder_contact_points(cam_number) =
    let(angle = cam_number == 1 ? stock_lobe_angle(stock_guide_limits[1]) : stock_open_angle(),
        joint = sleeve_joint(guide_distance(cam_number, angle)),
        socket = follower_at_angle(cam_number, angle),
        axis = (socket - joint) / bracket_pitch(cam_number),
        outward = [axis.y, -axis.x],
        station = 0.65 * bracket_pitch(cam_number),
        centerline = joint + station * axis,
        center = cam_number == 1 ? [8, socket.y - 2.5]
                 : centerline + ((8 - centerline.x) / outward.x) * outward)
    [for (dy = [-2, 2])
        let(from_joint = center + [0, dy] - joint)
        [from_joint * axis, from_joint * outward]];
