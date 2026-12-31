# Case

Work in progress. Only test pieces have been printed so far, and the model is not finished: the fixing of the cell holders inside the cradle is drawn from the listed holder size and not yet checked on a real holder. The control board posts and the screen opening are sized from the screen maker's drawing and are to be confirmed against a real module.

| File | What it is |
| --- | --- |
| `boomlet32.sc` | The model, made in SolidCraft. Parametric: width, depth, height and wall thickness are named parameters |
| `boomlet32-seethrough.sc` | The same model with the body and back panel see-through, as of 23 December 2026: without the reader mounts and with the earlier speaker mounts |
| `boomlet32-assembly.step` | STEP export of every body, for opening in any other CAD program. Includes stand-in shapes for the boards, drivers, cells and reader |
| `print/body.stl` | Front, rim and chamber walls in one piece. Print it front face down, 0.2 mm layers, with supports set to "on build plate only": they are needed only in the two speaker pockets. Has loops for cable ties on the inside walls. Includes two snap-out panels that hold up the card slot and the battery door opening, see the build guide |
| `print/speaker-grille.stl` | Cover over a driver, flush with the front. Print two, outside face down, no supports |
| `print/back-panel.stl` | Back plate with the finger scoop and the two stops that keep the cartridge keys in |
| `print/cartridge-key.stl` | Key that holds the cartridge in. Print two, lying flat |
| `print/test/key-fit-wall.stl`, `print/test/key-fit-cartridge-end.stl` | A small test of the key fit, cut from the real model: the piece of the body with both key sockets, and the end of the cartridge with its notch. Print them with one key before printing the body. Wall piece: the 3 mm thick face that is the front of the case goes on the bed. Cartridge end: the larger cut face (nearest the top of the case) goes on the bed |
| `print/test/speaker-pocket-test.stl`, `speaker-front-mount.scad` | One speaker pocket on its own, to try a real driver and `print/speaker-grille.stl` before printing the body. Outside face down, with supports |
| `print/test/card-opening-test.stl` | The top of the case around the card opening, with its snap-out panel, cut from the real model. For trying whether `print/card-cartridge.stl` with the real card reader screwed to it goes through, before printing the body. Already turned the way it prints, front edge on the bed, no supports |
| `print/test/nut-pocket-test.stl`, from `speaker-front-mount.scad` | A small strip with three nut pockets, 5.5, 5.6 and 5.7 mm wide (one, two and three notches), to find the width that holds an M3 nyloc nut. The case has 5.6 mm. Pockets up, no supports |
| `print/test/back-panel-test.stl`, `.scad` | The part of the back panel with the USB-C slot, switch slot and charge light windows, to see how the lights show in the chosen filament. Outside face down on the bed |
| `print/card-cartridge.stl` | Drops in through the top and carries the card slot and the card reader, which is screwed to it first. Print it upside down, standing on its top plate |
| `print/battery-door.stl` | Door in the bottom, held by two screws |
| `print/battery-cradle.stl` | Tray that closes the cell compartment inside the case. Print it upside down, top plate on the bed. Two screws from above |
| `print/screen-spacer.stl`, `.scad` | Frame between the screen and the control board. It takes the push when someone presses on the screen |
| `button-caps.sc`, `print/button-caps.3mf` | The four button caps, lying face down as they print, with the symbols as separate parts for a second colour |
| `knob.sc`, `print/knob.3mf` | The volume knob, face down as it prints, with a ring on the face as a separate part for a second colour |
| `soldering-jig.sc`, `print/soldering-jig.stl` | A flat block the control board lies on while it is soldered, with pockets that hold the knob, buttons and screen at the right heights. Not part of the case. Print it with the pockets facing up |
| `mockups/` | The earlier OpenSCAD concept mock-up and its pictures. Not printable; kept as a record of the idea |

Outside size 244 x 106 x 80 mm. The back panel is held by six M3 x 8 socket head cap screws and the battery door by two M3 x 6, into M3 x 3 heat-set inserts in 4 mm holes. The drivers' eight M3 x 12 screws go into nyloc nuts, in shallow hexagonal pockets behind the speaker pockets. The recesses of the back panel and door screws are 6.2 mm across, so the heads sit flush. Below each recess are two thin steps that let it print without supports, outside face down.

The STL files are exports of an unfinished model. Apart from the card opening test, each is in the position it has in the assembled case, so turn it in the slicer: the body goes front face down and the battery cradle top plate down. Expect them to change.
