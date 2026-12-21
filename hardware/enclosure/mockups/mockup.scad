// boomlet32: look-and-feel mock-ups only. Nothing here is printable.
// concept: "tall" | "wide" | "wide2" | "compact" | "boombox" | "capsule";  ghost = true shows the insides through a clear shell.
// X = width, Y = depth (front face at y = 0), Z = height. mm.
concept = "tall";
buttons = "column";   // wide2: "column" = a button above and below the knob, "row" = two buttons under the screen. boombox: "row" = three buttons and the knob in a line, anything else = buttons around the knob
ghost = false;
$fn = 72;

body_c = [0.96, 0.94, 0.88]; knob_c = [0.95, 0.45, 0.15]; btn_c = [0.10, 0.62, 0.62];
card_w = 86; card_h = 54; card_out = 16;

module rbox(w, d, h, r = 10) {            // box with rounded vertical edges and softened top/bottom
  hull() for (x = [r, w - r], y = [r, d - r]) translate([x, y, 0]) {
    translate([0, 0, 3]) cylinder(r = r, h = h - 6);
    cylinder(r = r - 3, h = h);
  }
}
module shell(w, d, h) { color(body_c, ghost ? 0.18 : 1) rbox(w, d, h); }

// front-face parts, drawn at the given centre on the y = 0 face
module screen(cx, cz) {
  translate([cx, 0, cz]) {
    color([0.05, 0.05, 0.06]) translate([-31, -0.6, -17]) cube([62, 0.8, 34]);         // window glass
    color([0.2, 0.2, 0.22]) translate([-33, -0.3, -19]) cube([66, 0.4, 38]);           // recess edge
    color([0.75, 0.95, 1]) translate([0, -0.8, 0]) rotate([90, 0, 0]) {                // sample picture
      translate([-20, -2]) polygon([[-6, -8], [-6, 8], [7, 0]]);                       // play arrow
      for (i = [0:5]) translate([-4 + i * 5, -8]) square([3, 5 + 11 * abs(sin(i * 57 + 20))]);
      translate([-27, -13.5]) square([54, 1.2]);
    }
  }
}
module knob(cx, cz, d = 30) {
  translate([cx, 0, cz]) rotate([90, 0, 0]) {
    color(knob_c) cylinder(d = d, h = 13);
    color(knob_c * 0.8) translate([0, 0, 13]) cylinder(d1 = d, d2 = d - 3, h = 2);
    color("white") translate([0, d / 2 - 5.5, 15]) cylinder(d = 3.5, h = 0.4);
  }
}
module button(cx, cz, kind = "next", c = btn_c) {
  translate([cx, 0, cz]) rotate([90, 0, 0]) {
    color(c) cylinder(d = 17, h = 4);
    color("white") translate([0, 0, 4]) linear_extrude(0.4) {
      if (kind == "next") { polygon([[-4, -3.5], [-4, 3.5], [1, 0]]); translate([1.5, -3.5]) square([1.6, 7]); }
      else { polygon([[-5, -3.5], [-5, 3.5], [-0.5, 0]]); translate([1, -3.5]) square([1.5, 7]); translate([3.6, -3.5]) square([1.5, 7]); }   // play/pause
    }
  }
}
module cells_upright(x0, y, z0) {          // two 18650s standing side by side
  for (i = [0:1]) color([0.2, 0.35, 0.85]) translate([x0 + i * 21.5, y, z0]) cylinder(d = 18.5, h = 65);
  for (i = [0:1]) color([0.12, 0.12, 0.12]) translate([x0 + i * 21.5 - 10.4, y, z0 - 6]) cube([20.8, 11, 77]);   // plain holders with leads
}
module grille(cx, cz, d = 46) {
  color([0.25, 0.25, 0.27]) translate([cx, 0, cz]) rotate([90, 0, 0])
    for (i = [-6:6], j = [-6:6]) let (x = i * 5 + (j % 2) * 2.5, y = j * 4.33)
      if (norm([x, y]) < d / 2) translate([x, y, -0.3]) cylinder(d = 3.2, h = 0.6, $fn = 16);
}
module card(cx, y, top_z) {              // card standing in its slot, with a printed label
  translate([cx - card_w / 2, y, top_z - (card_h - card_out)]) {
    color("white") cube([card_w, 0.9, card_h]);
    color([0.25, 0.55, 0.95]) translate([1.5, -0.2, 16]) cube([card_w - 3, 0.3, card_h - 17.5]);
    color([1, 0.85, 0.2]) translate([1.5, -0.2, 1.5]) cube([card_w - 3, 0.3, 13.5]);
  }
  color([0.15, 0.15, 0.15]) translate([cx - 45, y - 1.6, top_z - 0.3]) cube([90, 4, 0.5]);   // slot mouth
}
module side_ports(x, y, z) {             // USB-C and power slider on the right-hand side
  color([0.15, 0.15, 0.15]) translate([x, y, z]) cube([0.6, 3.4, 9.2], center = true);
  color([0.15, 0.15, 0.15]) translate([x, y, z - 22]) cube([0.6, 3, 8], center = true);
  color("red") translate([x + 0.3, y, z - 20]) cube([0.8, 2, 3], center = true);
}
// insides (ghost view)
module main_board(x0, z0, w, h, y = 12) { color([0.05, 0.4, 0.2]) translate([x0, y, z0]) cube([w, 1.6, h]); }
module cells(x0, y, z0, n = 2, vertical = false) {
  for (i = [0:n - 1]) color([0.2, 0.35, 0.85]) translate([x0, y, z0 + i * 21.5])
    rotate([0, 90, 0]) cylinder(d = 18.5, h = 65);
}
module speaker_body(cx, cz) { color([0.3, 0.3, 0.3]) translate([cx, 2.4, cz]) rotate([-90, 0, 0]) { cylinder(d = 50, h = 4); cylinder(d1 = 46, d2 = 28, h = 22); } }
module reader(cx, y, top_z) { color([0.8, 0.1, 0.1]) translate([cx - 21.5, y, top_z - 46]) cube([43, 1.6, 41]); }

turn = 0;
rotate([0, 0, turn]) {
if (concept == "tall") {            // screen row on top, speaker below; batteries on the board behind a plain band
  W = 112; D = 48; H = 176;
  screen(41, H - 32); knob(W - 20.5, H - 16); button(W - 20.5, H - 51);
  grille(W / 2, 36, 54);
  card(W / 2, 30, H);
  side_ports(W, 20, 102);
  if (ghost) { main_board(6, H - 106, 100, 100); cells(23.5, 25, H - 96.5); speaker_body(W / 2, 36); reader(W / 2, 34, H); }
  shell(W, D, H);
}
if (concept == "wide") {            // speaker bottom-left, screen right of it, button above the knob
  W = 182; D = 48; H = 112;
  kx = W - 25;                                           // knob and button centre, 25 mm in from the right edge
  bw = 110; bx = W - 6 - bw;                             // 110 x 100 mm board, 6 mm inside the right wall
  sx = kx - 49;                                          // screen centre: window ends 3 mm short of the knob
  grille(36, 36, 54);
  screen(sx, H - 32); button(kx, H - 16, "play"); knob(kx, H - 51, 30);
  card(sx + 10, 30, H);
  side_ports(W, 20, 38);
  if (ghost) { main_board(bx, 6, bw, 100); cells(bx + 7, 25, 15.5); speaker_body(36, 36); reader(sx + 10, 34, H); }
  shell(W, D, H);
}
if (concept == "wide2") {           // as "wide", but two buttons and the cells upright behind the speaker
  W = 182; D = 52; H = 112;
  kx = W - 25; sx = kx - 49;
  col = buttons == "column";
  bh = col ? 100 : 84;                                   // main board: 100 mm wide, no batteries on it
  grille(36, 36, 54);
  screen(sx, H - 32);
  if (col) { button(kx, H - 16, "play"); knob(kx, H / 2, 30); button(kx, 16, "next", [0.25, 0.45, 0.85]); }
  else { knob(kx, 38, 30); button(sx - 16, 38, "play"); button(sx + 16, 38, "next", [0.25, 0.45, 0.85]); }   // all three on one line
  card(sx + 10, 30, H);
  side_ports(W, 20, 52);
  if (ghost) { main_board(W - 106, H - 6 - bh, 100, bh); speaker_body(36, 36); cells_upright(25.5, 37, 20); reader(sx + 10, 34, H); }
  shell(W, D, H);
}
if (concept == "compact") {         // short board (screen + controls only); batteries on the floor behind the speaker
  W = 112; D = 66; H = 128;
  screen(41, H - 32); knob(W - 20.5, H - 18); button(W - 20.5, H - 50);
  grille(W / 2 - 12, 36, 50);
  card(W / 2, 32, H);
  side_ports(W, 20, 60);
  if (ghost) { main_board(6, H - 62, 100, 56); cells(23.5, 40, 12, 1); cells(23.5, 53, 22, 1); speaker_body(W / 2 - 12, 36); reader(W / 2, 36, H); }
  shell(W, D, H);
}
}

// ---- boombox: two 2 inch drivers in sealed chambers either side of a centre bay ----
ring_c = [0.25, 0.78, 0.66]; handle_c = [0.72, 0.55, 0.85];
module speaker_front(cx, cz) {            // coloured ring and honeycomb grille over a 53 mm cut-out
  translate([cx, 0, cz]) rotate([90, 0, 0]) {
    color(ring_c) difference() { cylinder(d = 64, h = 2.4); translate([0, 0, -1]) cylinder(d = 54, h = 5); }
    color([0.12, 0.12, 0.13]) translate([0, 0, -0.4]) cylinder(d = 54, h = 0.5);
    color([0.3, 0.3, 0.32]) for (i = [-7:7], j = [-7:7]) let (x = i * 5 + (abs(j) % 2) * 2.5, y = j * 4.33)
      if (norm([x, y]) < 25) translate([x, y, 0]) cylinder(d = 3.6, h = 0.5, $fn = 6);
  }
}
module driver(cx, cz) {                   // 57 mm square frame, 40 mm deep, big magnet
  color([0.25, 0.25, 0.27]) translate([cx, 3, cz]) rotate([-90, 0, 0]) {
    translate([-28.5, -28.5, 0]) cube([57, 57, 2]);
    cylinder(d1 = 52, d2 = 34, h = 22); translate([0, 0, 22]) cylinder(d = 38, h = 18);
  }
}
module small_button(cx, cz, kind, c) {
  translate([cx, 0, cz]) rotate([90, 0, 0]) {
    color(c) cylinder(d = 15, h = 4);
    color("white") translate([0, 0, 4]) linear_extrude(0.4) {
      if (kind == "next") { polygon([[-3.5, -3], [-3.5, 3], [1, 0]]); translate([1.4, -3]) square([1.4, 6]); }
      if (kind == "prev") mirror([1, 0]) { polygon([[-3.5, -3], [-3.5, 3], [1, 0]]); translate([1.4, -3]) square([1.4, 6]); }
      if (kind == "play") { polygon([[-4.5, -3], [-4.5, 3], [-0.5, 0]]); translate([0.8, -3]) square([1.3, 6]); translate([3, -3]) square([1.3, 6]); }
      if (kind == "stop") translate([-3, -3]) square([6, 6]);
      if (kind == "shuffle") for (a = [25, -25]) rotate(a) translate([-4, -0.6]) square([8, 1.2]);
    }
  }
}
module handle(W, D, H) {                  // carry handle along the back of the top, behind the card
  color(handle_c) translate([W / 2, D - 11, H - 2]) rotate([90, 0, 0]) translate([0, 0, -5]) linear_extrude(10)
    difference() { hull() for (x = [-62, 62]) translate([x, 26]) circle(r = 10); hull() for (x = [-50, 50]) translate([x, 14]) circle(r = 8); translate([-80, -20]) square([160, 20]); }
  for (x = [-62, 62]) color(handle_c) translate([W / 2 + x - 10, D - 16, H - 4]) cube([20, 10, 30]);
}
module back_ports(W, D) {                 // USB-C and power slider on the back of the centre bay
  color([0.15, 0.15, 0.15]) translate([W / 2 - 12, D + 0.2, 22]) cube([9.2, 0.6, 3.4], center = true);
  color([0.15, 0.15, 0.15]) translate([W / 2 + 12, D + 0.2, 22]) cube([8, 0.6, 3], center = true);
  color("red") translate([W / 2 + 14, D + 0.5, 22]) cube([3, 0.8, 2], center = true);
}
if (concept == "boombox") rotate([0, 0, turn]) {
  pod = 72; bay = 92; W = 2 * pod + bay; D = 80; H = 106;     // 236 x 80 x 106 mm
  cx = W / 2; sz = 46;
  speaker_front(pod / 2, sz); speaker_front(W - pod / 2, sz);
  screen(cx, H - 27);
  if (buttons == "row") {
    // three buttons and the knob on one line, with equal gaps between them: 15 + 15 + 15 + 26 mm across 84 mm
    gap = (84 - 3 * 15 - 26) / 3; x0 = cx - 42; rz = 30;
    small_button(x0 + 7.5, rz, "prev", btn_c);
    small_button(x0 + 22.5 + gap, rz, "play", [0.25, 0.45, 0.85]);
    small_button(x0 + 37.5 + 2 * gap, rz, "next", btn_c);
    knob(x0 + 45 + 3 * gap + 13, rz, 26);
  } else {
    // the chosen layout: knob in the middle, a pair of buttons either side of it
    knob(cx, 30, 28);
    small_button(cx - 31, 40, "prev", btn_c); small_button(cx + 31, 40, "next", btn_c);
    small_button(cx - 31, 19, "play", [0.25, 0.45, 0.85]); small_button(cx + 31, 19, "shuffle", [0.9, 0.7, 0.15]);
  }
  card(cx, 34, H);
  handle(W, D, H);
  back_ports(W, D);
  color(body_c * 0.9) for (x = [pod, W - pod]) translate([x - 0.2, -0.15, 5]) cube([0.4, 0.3, H - 10]);   // panel seams
  if (ghost) {
    driver(pod / 2, sz); driver(W - pod / 2, sz);
    for (x = [pod, W - pod]) color([0.6, 0.6, 0.6], 0.5) translate([x - 1.5, 2, 2]) cube([3, D - 4, H - 4]);   // chamber walls
    color([0.1, 0.3, 0.55]) translate([cx - 42, 9, 6]) cube([84, 1.6, 94]);                 // control board (screen, knob, buttons)
    color([0.05, 0.4, 0.2]) translate([cx - 40, 24, 6]) cube([80, 1.6, 58]);                // main board
    color([0.7, 0.7, 0.7]) translate([cx - 9, 10.6, 12]) cube([18, 13.4, 2.5]);             // ribbon cable between them
    reader(cx, 38, H);
    for (i = [0:1]) color([0.2, 0.35, 0.85]) translate([cx - 32.5, 66, 16 + i * 22]) rotate([0, 90, 0]) cylinder(d = 18.5, h = 65);
  }
  shell(W, D, H);
}

// ---- capsule: our own take on the two-speaker player. A pill-shaped body with a speaker centred in
// each rounded end, the cream / orange / teal colours and dot grilles of the first player,
// one plain front with no panel seams, and a carry loop on the end instead of a handle over the top.
module pill_solid(W, D, H) {
  R = H / 2;
  hull() for (x = [R, W - R]) translate([x, 0, R]) rotate([-90, 0, 0]) {
    cylinder(r = R - 3, h = D); translate([0, 0, 3]) cylinder(r = R, h = D - 6);
  }
}
// finger scoop in the back, under the top edge: 84 mm wide, 26 mm tall, 16 mm deep
module scoop(W, D, grow = 0) {
  hull() for (x = [-34, 34], z = [76, 86]) translate([W / 2 + x, D + 2, z]) scale([1, 2.25, 1]) sphere(r = 8 + grow, $fn = 32);
}
module pill(W, D, H, alpha = 1) { color(body_c, alpha) difference() { pill_solid(W, D, H); scoop(W, D); } }
module pill_inside(W, D, H, t = 3) {      // the hollow, open to the back
  R = H / 2;
  hull() for (x = [R, W - R]) translate([x, t, R]) rotate([-90, 0, 0]) cylinder(r = R - t, h = D);
}
back_t = 3;
screw_pts = function(W, H, wall) [[9, H / 2], [W - 9, H / 2], [wall + 1.5, 10], [wall + 1.5, H - 10], [W - wall - 1.5, 10], [W - wall - 1.5, H - 10]];
// the body: front face, rim and chamber walls in one piece, printed front face down with no supports
module tub(W, D, H, wall, dx) {
  R = H / 2; cx = W / 2;
  color(body_c) difference() {
    union() {
      difference() {
        intersection() { pill_solid(W, D, H); cube([W, D - back_t, H]); }
        pill_inside(W, D, H);
      }
      intersection() {
        pill_solid(W, D, H);
        union() {
          for (x = [wall, W - wall - 3]) translate([x, 1, 0]) cube([3, D - back_t - 1, H]);                 // chamber walls
          // 8 mm fillets where each chamber wall meets the top and bottom of the rim, both sides
          for (x = [wall, W - wall - 3], side = [0, 1], top = [0, 1])
            translate([x + (side ? 3 : 0), D - back_t, top ? H - 3 : 3]) mirror([side ? 0 : 1, 0, 0]) mirror([0, 0, top])
              rotate([90, 0, 0]) linear_extrude(D - back_t - 1) difference() { square(8); translate([8, 8]) circle(r = 8); }
          // screw posts. The four on the chamber walls run the full depth against the wall. The two at the ends are
          // short bosses at the back rim that grow out of the end wall on a 45 degree chamfer, as on the first
          // player, so they print without supports when the body is front face down.
          for (i = [2:5]) let (p = screw_pts(W, H, wall)[i]) translate([p[0], 1, p[1]]) rotate([-90, 0, 0]) cylinder(d = 9, h = D - back_t - 1);
          for (i = [0:1]) let (p = screw_pts(W, H, wall)[i], e = i == 0 ? 0 : W) hull() {
            translate([p[0], D - back_t - 10, p[1]]) rotate([-90, 0, 0]) cylinder(d = 9, h = 10);
            translate([e, D - back_t - 10, p[1]]) rotate([-90, 0, 0]) cylinder(d = 14, h = 10);
            translate([e, D - back_t - 24, p[1]]) rotate([-90, 0, 0]) cylinder(d = 5, h = 1);
          }
          for (x = [dx, W - dx], a = [45:90:315]) translate([x + 32.5 * cos(a), 1, R + 32.5 * sin(a)]) rotate([-90, 0, 0]) cylinder(d = 8, h = 6);   // driver bosses, 46 mm square
        }
      }
    }
    for (p = screw_pts(W, H, wall)) translate([p[0], 12, p[1]]) rotate([-90, 0, 0]) cylinder(d = 4, h = D);
    for (x = [dx, W - dx]) translate([x, -1, R]) rotate([-90, 0, 0])                                        // grille holes, printed into the front
      for (i = [-6:6], j = [-6:6]) let (u = i * 5 + (abs(j) % 2) * 2.5, v = j * 4.33)
        if (norm([u, v]) < 27) translate([u, v, 0]) cylinder(d = 3.2, h = 6, $fn = 16);
    translate([cx, -1, 30]) rotate([-90, 0, 0]) cylinder(d = 8, h = 6);                                      // knob shaft
    for (x = [-31, 31], z = [40, 19]) translate([cx + x, -1, z]) rotate([-90, 0, 0]) cylinder(d = 15.6, h = 6);   // button caps
    for (x = [R, W - R], y = [14, D - 14]) translate([x, y, -1]) cylinder(d = 12.4, h = 2);                  // recesses for stick-on feet
    translate([cx - 31, -1, H - 44]) cube([62, 6, 34]);                                                      // screen window
    translate([cx - 46, 29, H - 6]) cube([92, 14, 10]);                                                      // opening for the card cartridge
  }
}
// the back: a flat plate with the finger scoop, printed outside face down
module back_panel(W, D, H, wall) {
  color(body_c * 0.93) difference() {
    union() {
      intersection() { pill_solid(W, D, H); translate([0, D - back_t, 0]) cube([W, back_t, H]); }
      intersection() { scoop(W, D, 2.5); pill_inside(W, D - back_t, H); }
    }
    scoop(W, D);
    for (p = screw_pts(W, H, wall)) translate([p[0], D - 5, p[1]]) rotate([-90, 0, 0]) cylinder(d = 3.4, h = 10);
    translate([W / 2 - 12, D, 22]) cube([10, 10, 4.2], center = true);
    translate([W / 2 + 12, D, 22]) cube([9, 10, 4], center = true);
  }
  color([0.1, 0.1, 0.1]) difference() {                                                                      // foam seal
    intersection() { pill_inside(W, D, H, 0.5); translate([0, D - back_t - 1, 0]) cube([W, 1, H]); }
    intersection() { pill_inside(W, D, H, 3.5); translate([0, D - back_t - 2, 0]) cube([W, 3, H]); }
  }
}
// the card cartridge, as on the first player: slot guide, card switch and the reader module on its back
module cartridge(cx, H) {
  color([0.55, 0.4, 0.8]) difference() {
    union() { translate([cx - 47.5, 31, H - 44]) cube([95, 6.5, 44]); translate([cx - 50, 27, H - 3]) cube([100, 18, 3]); }
    translate([cx - 44, 33, H - 40]) cube([88, 1.8, 50]);
    translate([cx - 22, 35, H - 43]) cube([44, 4, 34]);
  }
  color([0.8, 0.1, 0.1]) translate([cx - 21.5, 37.5, H - 46]) cube([43, 1.6, 41]);
}
view = "whole";       // capsule: "parts" = the printed pieces pulled apart, seen from behind; "body" = the body alone
if (concept == "capsule" && view == "whole") rotate([0, 0, turn]) {
  // Widths, left to right: 3 wall | 57 driver frame at 14.5..71.5 | 1 gap | 3 chamber wall | 93 centre bay | mirror.
  // The drivers sit 10 mm outboard of the centre of the rounded ends: centred, their frames reached
  // 6 mm into the centre bay, behind the outer buttons.
  W = 244; D = 80; H = 106; R = H / 2; cx = W / 2;
  dx = R - 10;                 // driver centre from each end
  wall = 72.5;                 // outer face of each chamber wall; the bay is wall + 3 .. W - wall - 3
  grille(dx, R, 54); grille(W - dx, R, 54);
  screen(cx, H - 27);
  knob(cx, 30, 28);
  small_button(cx - 31, 40, "prev", btn_c); small_button(cx + 31, 40, "next", btn_c);
  small_button(cx - 31, 19, "play", btn_c); small_button(cx + 31, 19, "stop", btn_c);
  card(cx, 34, H);
  back_ports(W, D);
  if (ghost) {
    driver(dx, R); driver(W - dx, R);
    for (x = [wall, W - wall - 3]) color([0.85, 0.2, 0.2], 0.6) translate([x, 2, 2]) cube([3, D - 4, H - 4]);   // chamber walls
    color([0.1, 0.3, 0.55]) translate([cx - 42, 9, 6]) cube([84, 1.6, 94]);
    for (x = [-31, 31], z = [40, 19]) color([0.15, 0.15, 0.15]) translate([cx + x - 6, 4, z - 6]) cube([12, 5, 12]);   // 12 mm switch bodies
    color([0.05, 0.4, 0.2]) translate([cx - 40, 24, 6]) cube([80, 1.6, 58]);
    color([0.7, 0.7, 0.7]) translate([cx - 9, 10.6, 12]) cube([18, 13.4, 2.5]);
    reader(cx, 38, H);
    for (i = [0:1]) color([0.2, 0.35, 0.85]) translate([cx - 32.5, 66, 16 + i * 22]) rotate([0, 90, 0]) cylinder(d = 18.5, h = 65);
  }
  if (view != "parts") pill(W, D, H, ghost ? 0.18 : 1);
}
if (concept == "capsule" && view == "body") tub(244, 80, 106, 72.5, 43);
if (concept == "capsule" && view == "parts") {
  W = 244; D = 80; H = 106; R = H / 2; cx = W / 2; dx = R - 10; wall = 72.5;
  tub(W, D, H, wall, dx);
  driver(dx, R); driver(W - dx, R);
  color([0.1, 0.3, 0.55]) translate([cx - 42, 9, 6]) cube([84, 1.6, 94]);                                  // control board
  color([0.05, 0.4, 0.2]) translate([cx - 40, 24, 6]) cube([80, 1.6, 58]);                                 // main board
  color([0.7, 0.7, 0.7]) translate([cx - 9, 10.6, 12]) cube([18, 13.4, 2.5]);
  for (i = [0:1]) color([0.2, 0.35, 0.85]) translate([cx - 32.5, 66, 16 + i * 22]) rotate([0, 90, 0]) cylinder(d = 18.5, h = 65);
  translate([0, 0, 55]) { cartridge(cx, H); card(cx, 33.5, H + 30); }
  translate([0, 75, 0]) back_panel(W, D, H, wall);
}
