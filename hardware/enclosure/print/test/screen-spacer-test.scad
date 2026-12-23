// Test piece: a loose 3.4 mm frame that goes between the screen module and the control board, so the
// glass sits at the height the case expects. Gaps at the top for the header and at the bottom for the
// flex cable. No pegs yet: they need the module's corner hole positions.
T = 3.4; W = 70; H = 48; RIM = 3.5;
difference() {
    translate([-W/2, -H/2, 0]) cube([W, H, T]);
    translate([-W/2 + RIM, -H/2 + RIM, -1]) cube([W - 2*RIM, H - 2*RIM, T + 2]);
    translate([-8, H/2 - RIM - 1, -1]) cube([16, RIM + 2, T + 2]);
    translate([-14, -H/2 - 1, -1]) cube([28, RIM + 2, T + 2]);
}
