// Test piece: the part of the back panel with the USB-C slot, the power switch slot and the two
// charge light windows. Print it in the filament meant for the case, outside face down, 0.2 mm
// layers, no supports. Hold a red and a green light, or later the real main board, behind the two
// small tubes to see how well the 0.8 mm windows glow and whether the colours mix.

// Case coordinates: x across from the middle, y into the case from the front face, z up.
rotate([-90, 0, 0]) translate([7, -80, -35.5]) intersection() {
    import("../back-panel.stl", convexity = 10);
    translate([-36, 60, 24]) cube([57, 21, 23]);
}
