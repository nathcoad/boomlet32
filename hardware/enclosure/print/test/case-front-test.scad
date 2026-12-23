// Test piece: the middle of the case front, cut from the body, to try the screen, knob and control
// board (or control-board-mockup.stl) before printing the whole case. Print it with the outside
// face down, 0.2 mm layers, no supports. Screw the board to the six posts with M3 screws.
//
// It carries three changes that are not in body.stl yet, from measuring real parts (23 December 2026):
//   - screen pocket 41.4 mm tall instead of 40.4: the glass is 39.86 mm
//   - knob pocket 16 mm wide instead of 14: the encoder body is about 14.3 mm wide
//   - a recess for the encoder's locating tab, which stands about 7 mm off the board

// Case coordinates: x across from the middle, y into the case from the front face, z up.
module part() {
    difference() {
        intersection() {
            import("../body.stl", convexity = 10);
            translate([-44, -1, 4.5]) cube([88, 10.25, 98]);
        }
        // leftovers of the case's side, top and bottom walls
        for (x = [-50, 42.2]) translate([x, 3.001, 0]) cube([7.8, 10, 110]);
        for (z = [0, 99.3]) translate([-50, 3.001, z]) cube([100, 10, 7]);
        translate([-31.95, 1.2, 55.17]) cube([63.9, 1.81, 41.4]);   // screen pocket
        translate([-8, 2, 22.6]) cube([16, 1.01, 14.8]);            // knob pocket
        translate([-8.5, 1, 28]) cube([3.5, 2.01, 4]);              // tab recess, left of the knob from the front
    }
}

rotate([90, 0, 0]) part();
