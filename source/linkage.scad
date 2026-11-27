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

// Match the original opening angle with the guide at the top end of its slot.
function bracket_pitch(cam_number) =
    let(distance = stock_guide_limits[0],
        socket = follower_at_angle(cam_number, stock_open_angle()))
    norm(socket - sleeve_joint(distance));

// At the original closing angle, project the new bracket onto the stem axis.
function closed_guide_distance(cam_number) =
    let(socket = follower_at_angle(cam_number, stock_lobe_angle(stock_guide_limits[1])),
        pitch = bracket_pitch(cam_number),
        dx = socket.x - sleeve_joint_offset.x)
    sleeve_joint_offset.y - socket.y + sqrt(pitch*pitch - dx*dx);
