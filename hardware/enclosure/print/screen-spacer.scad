// Spacer: a one-piece 2.5 mm frame that the screen module sits on, between it and the control board.
// It takes the push when someone presses on the screen, so the header's solder joints don't have to.
// Open at the top for the pin header. At the bottom a wide, thin strap joins the two sides and leaves
// 1.5 mm above it for the screen's flex cable. The height was checked with a real screen.
// Print flat, no supports, and let it cool before taking it off the bed. The strap goes against the
// control board.
T = 2.5; W = 70; H = 48; RIM = 3.5; STRAP = 1.0; STRAP_W = 12;
difference() {
    translate([-W/2, -H/2, 0]) cube([W, H, T]);
    translate([-W/2 + RIM, -H/2 + RIM, STRAP]) cube([W - 2*RIM, H - 2*RIM, T]);          // inside, above the strap
    translate([-W/2 + RIM, -H/2 + STRAP_W, -1]) cube([W - 2*RIM, H - STRAP_W - RIM, T + 2]); // inside, right through
    translate([-8, H/2 - RIM - 1, -1]) cube([16, RIM + 2, T + 2]);                       // header
    translate([-14, -H/2 - 1, STRAP]) cube([28, RIM + 2, T]);                            // flex cable
}
