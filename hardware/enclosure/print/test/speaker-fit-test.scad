// Test piece: the front of one speaker chamber, cut from the body, to try a real driver before
// printing the whole case. Print it with the outside face (the grille) down, 0.2 mm layers, no
// supports. Press an M3 x 3 heat-set insert into each corner pad, then screw the driver on with
// M3 x 6 screws.
//
// What it shows: the driver's hole spacing, whether its folded edge drops into the step on all four
// sides, whether its frame clears the chamber wall (the tall wall along one side, 1 mm away in the
// drawing), the screw length (M3 x 6), whether the rubber stays clear of the grille when the driver
// plays loudly, and how stiff the grille is.

// Case coordinates: x across from the middle, y into the case from the front face, z up.
rotate([90, 0, 0]) translate([-79, 0, 0]) intersection() {
    import("../body.stl", convexity = 10);
    translate([46.5, -1, 21]) cube([64.5, 15, 64]);
}
