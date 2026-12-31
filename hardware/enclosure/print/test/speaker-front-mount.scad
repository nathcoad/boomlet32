// Test pieces for the front-mounted speaker: one speaker pocket from the front of the case, and its
// grille. The same dimensions as in the case model (boomlet32.sc).
//
//   speaker-pocket-test.stl  the pocket. Print it with the outside face down, WITH supports.
//   ../speaker-grille.stl    the grille, exported from the case model. Outside face down, no supports.
//
// The driver goes in from the front. Four M3 x 8 screws and washers, also from the front, pull it
// down on the foam that comes stuck to the back of its frame. Their M3 x 3 heat-set inserts are
// pressed in from the BACK of the pocket's floor, so that the screws pull them against 2 mm of
// plastic and not out of their holes. The grille then drops in over the driver and is held by four
// M3 x 8 screws from inside the case, which cut their own thread in its posts: it carries no load.
//
// Coordinates: x and y across the front, from the middle of the driver; z into the case from the
// front face. Both pieces are drawn as they are printed.

part = "both";          // "pocket", "grille", "both" or "section"
$fn = 96;

t          = 3;         // thickness of the grille, and of the front wall: the ledge is this deep
gap        = 0.2;       // between grille and case, each side. Both edges are square, for a thin seam
post_gap   = 0.3;       // round the grille's posts
open_w     = 59;        // opening: width, height, corner radius
open_h     = 77;
open_r     = 18;
frame_w    = 59;        // room for the driver's frame (57 mm square), up and down
front_room = 6;         // from the back of the grille to the front of the driver's frame
frame_t    = 1;         // metal of the driver's frame
foam_t     = 1.6;       // the driver's own foam, squeezed (about 2.5 mm before, from a photo)
floor_t    = 5;         // floor of the pocket, which holds the inserts
insert_h   = 3.2;       // depth of the insert holes, from the back of the floor
hole_d     = 54;        // for the driver's basket
drv_s      = 46 / 2;    // the driver's screw holes
insert_d   = 4;         // hole for an M3 x 3 insert
scr_x      = 14;        // the grille's screws
scr_y      = 33.2;
post_d     = 7.2;       // the grille's posts
post_h     = 5;
pilot_d    = 2.5;       // hole in the posts, for a screw straight into the plastic
pilot_h    = 6;         // its depth: leaves 2 mm at the front of the grille
head_d     = 7;         // recess for the grille screws' heads, from inside the case
wall       = 2.5;       // round the pocket
skin       = 0.2;       // one print layer left over holes that start in mid-air or on supports:
                        // push a screw through it. Heights are multiples of 0.2 mm for this

floor_z = t + front_room + frame_t + foam_t;     // front of the pocket's floor
back_z  = floor_z + floor_t;
roof_z  = t + post_h + 0.4;                      // top of the holes for the grille's posts

module rr(w, h, r) { offset(r) square([w - 2*r, h - 2*r], center = true); }
module four(x, y) { for (i = [-1, 1], j = [-1, 1]) translate([i*x, j*y, 0]) children(); }

module pocket() difference() {
    linear_extrude(back_z) rr(open_w + 2*wall, open_h + 2*wall, open_r + wall);
    // the grille's recess, down to the ledge
    translate([0, 0, -1]) linear_extrude(t + 1) rr(open_w, open_h, open_r);
    // the driver's pocket
    translate([0, 0, -1]) linear_extrude(floor_z + 1) intersection() {
        rr(open_w, open_h, open_r);
        square([open_w, frame_w], center = true);
    }
    cylinder(d = hole_d, h = 99);
    // the post holes just touch the driver's pocket: open that side
    for (i = [-1, 1], j = [-1, 1]) translate([i*scr_x - 3, j > 0 ? 29 : -scr_y, 0]) cube([6, scr_y - 29, roof_z]);
    // the driver's screws from the front, their inserts from the back
    four(drv_s, drv_s) {
        translate([0, 0, floor_z + skin]) cylinder(d = 3.4, h = 99, $fn = 48);
        translate([0, 0, back_z - insert_h]) cylinder(d = insert_d, h = 99, $fn = 48);
    }
    // the grille's posts, screws and screw heads
    four(scr_x, scr_y) {
        cylinder(d = post_d + 2*post_gap, h = roof_z, $fn = 48);
        translate([0, 0, roof_z + skin]) cylinder(d = 3.4, h = 99, $fn = 48);
        translate([0, 0, roof_z + 3]) cylinder(d = head_d, h = 99, $fn = 48);
    }
}

module grille() difference() {
    union() {
        linear_extrude(t) rr(open_w - 2*gap, open_h - 2*gap, open_r - gap);
        four(scr_x, scr_y) cylinder(d = post_d, h = t + post_h, $fn = 48);
    }
    four(scr_x, scr_y) translate([0, 0, t + post_h - pilot_h]) cylinder(d = pilot_d, h = 99, $fn = 48);
    // the same holes as the case had: 3.2 mm, 5 mm apart, inside a 54 mm circle
    for (r = [-6:6], c = [-6:6]) {
        x = 5*c + (r % 2 == 0 ? 0 : 2.5);
        y = 5*sin(60)*r;
        if (norm([x, y]) <= 27 - 1.6) translate([x, y, -1]) cylinder(d = 3.2, h = 9, $fn = 24);
    }
}

// a stand-in driver, only for the section view
module driver() {
    translate([0, 0, t + front_room]) {
        linear_extrude(frame_t) difference() { rr(57, 57, 6); circle(d = 50); four(drv_s, drv_s) circle(d = 3.2); }
        for (a = [0:90:270]) rotate(a) translate([-20, 27.5, -2]) cube([40, 1, 2]);
        difference() { translate([0, 0, -3]) cylinder(d = 54.5, h = 3); translate([0, 0, -4]) cylinder(d = 46, h = 5); }
        translate([0, 0, frame_t]) cylinder(d1 = 52, d2 = 38, h = 18);
    }
}

if (part == "pocket") pocket();
if (part == "grille") grille();
if (part == "both") { pocket(); translate([80, 0, 0]) grille(); }
if (part == "section") {
    // cut through the screws: the driver's on the left, the grille's on the right
    for (c = [[-50, drv_s], [50, scr_x]]) translate([0, c[0], 0]) intersection() {
        union() { color("silver") pocket(); color("purple") grille(); color("dimgray") driver(); }
        translate([-99, -99, -9]) cube([99 + c[1], 198, 99]);
    }
}
if (part == "clash") intersection() { union() { grille(); pocket(); } driver(); }
if (part == "clash2") intersection() { grille(); pocket(); }
