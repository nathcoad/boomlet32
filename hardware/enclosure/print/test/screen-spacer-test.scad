// Test piece: a one-piece 3.4 mm frame that the screen module sits on, between it and the control
// board, so the glass sits at the height the case expects. Open at the top for the header. At the
// bottom a thin bridge joins the two sides and leaves 2.2 mm above it for the flex cable.
// No pegs yet: they need the module's corner hole positions. Print flat, no supports; the bridge
// goes against the control board.
T = 3.4; W = 70; H = 48; RIM = 3.5; BRIDGE = 1.2;
difference() {
    translate([-W/2, -H/2, 0]) cube([W, H, T]);
    translate([-W/2 + RIM, -H/2 + RIM, -1]) cube([W - 2*RIM, H - 2*RIM, T + 2]);
    translate([-8, H/2 - RIM - 1, -1]) cube([16, RIM + 2, T + 2]);             // header
    translate([-14, -H/2 - 1, BRIDGE]) cube([28, RIM + 2, T]);                  // flex cable
}
