// Made by tools/make_mockup.py from boomlet32-main.kicad_pcb. Do not edit: run the script again.
$fn = 32;
W = 88.0; H = 67.0; T = 1.6; EXTRA = 0.3; GW = 0.5; GD = 0.4;
module hole(x, y, dx, dy, a) { translate([x, H - y, -1]) rotate([0, 0, -a]) hull() {
  o = max(dx - dy, 0) / 2; p = max(dy - dx, 0) / 2; d = min(dx, dy) + EXTRA;
  translate([-o, -p, 0]) cylinder(d = d, h = T + 2); translate([o, p, 0]) cylinder(d = d, h = T + 2); } }
module frame(a, b, c, d) { translate([0, 0, T - GD]) linear_extrude(GD + 1) difference() {
  translate([a - GW / 2, H - d - GW / 2]) square([c - a + GW, d - b + GW]);
  translate([a + GW / 2, H - d + GW / 2]) square([c - a - GW, d - b - GW]); } }
translate([W, 0, 0]) mirror([1, 0, 0])
difference() {
  cube([W, H, T]);
  hole(3.000, 8.000, 3.200, 3.200, 0.0);  // H1
  hole(85.000, 8.000, 3.200, 3.200, 0.0);  // H2
  hole(3.000, 41.000, 3.200, 3.200, 0.0);  // H3
  hole(85.000, 41.000, 3.200, 3.200, 0.0);  // H4
  hole(32.380, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(32.380, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(34.920, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(34.920, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(37.460, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(37.460, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(40.000, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(40.000, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(42.540, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(42.540, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(45.080, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(45.080, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(47.620, 33.730, 1.000, 1.000, 90.0);  // J1
  hole(47.620, 36.270, 1.000, 1.000, 90.0);  // J1
  hole(4.500, 18.730, 1.300, 1.300, 270.0);  // J10
  hole(4.500, 21.270, 1.300, 1.300, 270.0);  // J10
  hole(54.000, 39.570, 1.400, 0.500, 0.0);  // J2
  hole(54.000, 43.430, 1.400, 0.500, 0.0);  // J2
  hole(56.000, 40.800, 6.900, 0.400, 0.0);  // J2
  hole(56.000, 42.200, 6.900, 0.400, 0.0);  // J2
  hole(58.000, 39.570, 1.400, 0.500, 0.0);  // J2
  hole(58.000, 43.430, 1.400, 0.500, 0.0);  // J2
  hole(83.500, 28.730, 1.300, 1.300, 90.0);  // J3
  hole(83.500, 31.270, 1.300, 1.300, 90.0);  // J3
  hole(64.190, 41.500, 1.000, 1.000, 90.0);  // J4
  hole(66.730, 41.500, 1.000, 1.000, 90.0);  // J4
  hole(69.270, 41.500, 1.000, 1.000, 90.0);  // J4
  hole(71.810, 41.500, 1.000, 1.000, 90.0);  // J4
  hole(75.735, 41.500, 1.000, 1.000, 90.0);  // J5
  hole(78.275, 41.500, 1.000, 1.000, 90.0);  // J5
  hole(33.650, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(36.190, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(38.730, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(41.270, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(43.810, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(46.350, 64.600, 1.000, 1.000, 90.0);  // J6
  hole(9.730, 41.600, 1.300, 1.300, 0.0);  // J7
  hole(12.270, 41.600, 1.300, 1.300, 0.0);  // J7
  hole(16.730, 41.600, 1.300, 1.300, 0.0);  // J8
  hole(19.270, 41.600, 1.300, 1.300, 0.0);  // J8
  hole(27.850, 42.000, 0.700, 1.500, 0.0);  // SW4
  hole(30.000, 42.000, 0.900, 0.900, 0.0);  // SW4
  hole(32.000, 42.000, 0.900, 0.900, 0.0);  // SW4
  hole(34.000, 42.000, 0.900, 0.900, 0.0);  // SW4
  hole(36.150, 42.000, 0.700, 1.500, 0.0);  // SW4
  hull() for (p = [[15.260, 44.800], [20.740, 44.800]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[20.740, 44.800], [20.740, 38.400]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[20.740, 38.400], [15.260, 38.400]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[15.260, 38.400], [15.260, 44.800]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[15.260, 39.000], [20.740, 39.000]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[1.300, 17.260], [1.300, 22.740]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[1.300, 22.740], [7.700, 22.740]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[7.700, 22.740], [7.700, 17.260]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[7.700, 17.260], [1.300, 17.260]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[7.100, 17.260], [7.100, 22.740]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[8.260, 44.800], [13.740, 44.800]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[13.740, 44.800], [13.740, 38.400]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[13.740, 38.400], [8.260, 38.400]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[8.260, 38.400], [8.260, 44.800]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[8.260, 39.000], [13.740, 39.000]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[86.700, 32.740], [86.700, 27.260]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[86.700, 27.260], [80.300, 27.260]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[80.300, 27.260], [80.300, 32.740]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[80.300, 32.740], [86.700, 32.740]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  hull() for (p = [[80.900, 32.740], [80.900, 27.260]]) translate([p[0], H - p[1], T - GD]) cylinder(d = GW, h = GD + 1);
  translate([11, H - 53, T - GD]) mirror([1, 0, 0]) linear_extrude(GD + 1) text("1", size = 5, halign = "center");
  translate([18, H - 53, T - GD]) mirror([1, 0, 0]) linear_extrude(GD + 1) text("2", size = 5, halign = "center");
  translate([76, H - 30, T - GD]) mirror([1, 0, 0]) linear_extrude(GD + 1) text("L", size = 5, halign = "center");
  translate([12, H - 20, T - GD]) mirror([1, 0, 0]) linear_extrude(GD + 1) text("R", size = 5, halign = "center");
  translate([44, H - 60, T - GD]) mirror([1, 0, 0]) linear_extrude(GD + 1) text("WIRES GO IN AT THE DOUBLE LINE", size = 3, halign = "center");
}
