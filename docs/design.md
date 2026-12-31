# boomlet32 design record

boomlet32 is a small battery boom box for young children. A card pushed into the top starts an album or a story; a knob and four big buttons do the rest. It is built around an ESP32-S3.

This page records the design decisions and the reasons for them. It is the second version of the player. The first is a single-speaker box that has been built and is in daily use; where this page says "the first player" it means that one, which is not in this repository.

**Status (21 December 2026):** design in progress. The case is modelled but not printed, the circuit is defined as a parts and connections list but the two boards are not laid out, and the firmware for playing from the microSD card is not written.

## The idea

A small boom box: a speaker at each end, with the screen, knob and buttons in the middle and the card going in the top. The Signalform open-source boombox on MakerWorld was the inspiration for the two-speaker layout, but this is our own shape and smaller.

![Front view](../hardware/enclosure/mockups/capsule-straight.png)

![Three-quarter view](../hardware/enclosure/mockups/capsule-front.png)

## Decisions

| Subject | Decision |
| --- | --- |
| Shape | Pill: 244 mm wide, 106 mm high, 80 mm deep. No carry loop on the side |
| Carrying | Finger scoop in the back, under the top edge (84 x 21 mm, 16 mm deep). It was made 5 mm shorter and moved up 7 mm to leave room for a taller main board |
| Main board | 88 x 67 mm, two layers, standing upright just inside the back panel on four screw pads. Resistors and small capacitors are 0402: with 0603 parts and the earlier 88 x 54 mm outline it needed four layers, which cost more |
| USB-C socket and power switch | Upright through-hole types soldered by hand: a 10 mm tall socket that ends 0.4 mm inside the panel's outer face, and a slide switch whose 6 mm lever stands 0.3 mm proud of it |
| Speakers | Two 2 inch drivers, one centred in each rounded end, each in its own sealed chamber |
| Ported enclosure | No. Sealed chambers; bass is adjusted in Music Assistant. A passive radiator can be tried later by reprinting the back panel |
| Controls | Knob in the middle with two buttons either side: previous and next on top, play/pause and stop below |
| Knob | Turn for volume, press to open the menu. Play/pause moves to its own button |
| Screen | 2.42" OLED above the controls |
| Card | Goes in the top, as on the first player |
| Card reader | Stays a separate PN532 module on a cable. Putting the reader on our board saved no money and added a tuning risk |
| Boards | Two: a control board behind the front (screen, knob, four buttons) and a main board behind it |
| Link between boards | 14-way ribbon cable, 2 x 7 IDC, 2.54 mm pitch, 10 cm, with a shrouded box header on each board |
| Music on the microSD card | Loaded on a computer before the player is assembled; a few songs at a time added later over Wi-Fi. The player does not appear as a USB drive |
| Settings and phone control | A web page served by the player, not a Bluetooth app. Away from home the player makes its own Wi-Fi network for it |
| Battery access | Requirement: the cells must not be reachable by a child without a tool. Whatever covers them is held by screws; no clips, sliding covers or thumb screws |
| Layout inside the centre bay (21 December 2026) | Main board at the back, just inside the back panel, so its upright USB-C socket and power switch reach the panel. Cells at the bottom of the bay. This replaces the mock-up, which had the board at the front and the cells behind it. A ribbon longer than 10 cm is acceptable if needed |
| Battery door | In the bottom of the case, held by screws, so the cells can be changed without opening the back. The microSD card is not reachable from outside |
| Battery cradle (21 December 2026) | A separate printed tray, open at the bottom, that closes the cell compartment on the top and all four sides. It replaces a shelf in the body that could only be printed as a 93 mm bridge. It is lowered into the centre bay and held by two screws driven from above through the card opening, before the cartridge goes in, so it stays put when the battery door is off. Inside it is 75.6 x 43.8 x 20.8 mm, sized for two single-cell holders of 74.5 x 21.5 mm that have not been measured yet |
| 3D model | `hardware/enclosure/boomlet32.sc` (SolidCraft). The OpenSCAD mock-up is now only a record of the concept |
| Printer | Bambu P2S. The body's footprint is 244 x 106 mm |

## How it goes together

Three printed pieces.

- **Body:** front face, rim and the two chamber walls in one piece. Printed front face down; the outline is the same all the way through its depth, so it needs no supports.
- **Back panel:** a flat plate with the finger scoop, the USB-C opening and the power switch. Six M3 socket head cap screws whose heads sit flush in flat recesses (3 mm pads on the inside of the panel give the depth), with a foam strip to seal the chambers.
- **Battery cover:** superseded on 21 December 2026 by a screwed door in the bottom (see the decisions table); the rule below still applies to it. Originally: the cells sit behind the back panel, so its six screws are what keeps them out of reach. This is a safety requirement, not a convenience: the panel must stay screwed down, and if a separate battery door is ever added it must be screwed too. The card cartridge opening and the USB-C and switch openings must not give a finger a way to the cells.
- **Card cartridge:** drops in through the top and carries the card slot and the reader, as on the first player. The reader sits behind the card, away from the screen.

![The pieces pulled apart, from behind](../hardware/enclosure/mockups/capsule-parts-back.png)

![The body alone, from the front](../hardware/enclosure/mockups/capsule-body-front.png)

![The body alone, from behind](../hardware/enclosure/mockups/capsule-body-inside.png)

Details of the body:

- Each driver sits in a pocket in the front of the case, behind a separate printed grille that is flush with the front (109 holes of 4 mm, 5 mm apart, in a 3 mm plate, 58.6 x 76.6 mm). Both edges are square and the gap is 0.2 mm all round (`grille_gap`), so that the seam shows as little as possible.
- The driver goes in from the front, so that the foam that comes on the back of its frame seals it against the floor of the pocket (`foam_c` is the squeezed thickness, `pocket_floor` the floor). Its four M3 screws, on a 46 mm square, also come from the front. They go through the floor into nyloc nuts, each in a shallow hexagonal pocket at the back (`nut_af` 5.6 mm across the flats, `nut_h` 1 mm deep). The front of the frame is 6 mm behind the grille (`seat_h`), room for the frame's folded edges and the moving rubber.
- The grille rests on a ledge above and below the driver, so a push on it goes into the case and not the driver. Four posts on its back pass into holes in the ledges and take screws from inside the case, so no screw shows. The screws go straight into the plastic because the grille carries no load. It is taller than it is wide because beside the driver there is no room for screws: the chamber wall is on one side and a back panel boss on the other.
- The dividing walls have 8 mm fillets where they meet the top and bottom of the rim, on both sides. The joint with the front face is left square: the wall is also the inner side of the speaker pocket.
- Back panel screws: six short bosses at the back rim, each growing out of a wall on a 45 degree chamfer so it prints without supports. Two are on the end walls and four on the dividing walls, on the speaker side.
- Four recesses underneath for stick-on rubber feet.

![Slice through the body, showing the fillets](../hardware/enclosure/mockups/capsule-body-section.png)

![Back, with the finger scoop](../hardware/enclosure/mockups/capsule-back.png)

## What sits where

Left to right: 3 mm wall, driver frame (57 mm), 1 mm gap, 3 mm chamber wall, 93 mm centre bay, then the mirror image. The drivers sit 10 mm outboard of the centre of the rounded ends so their frames stay clear of the centre bay.

Front to back in the centre bay, as drawn in the mock-up. The layout decided on 21 December 2026 (see the decisions table) moves the main board to the back and the cells to the bottom; the 3D model shows the current positions:

| Depth from the front | Part |
| --- | --- |
| 0 to 3 mm | front wall |
| 4 to 11 mm | button switches and control board |
| 24 mm | main board |
| 33 to 46 mm | card and reader |
| 57 to 75 mm | the two cells |
| 77 to 80 mm | back panel |

Each chamber holds 0.365 litres, measured in the model, or about 0.31 litres once the driver is in it (the driver's own volume is estimated).

What that means for the sound, worked out and not measured: the driver's figures are not published, so three similar 2 inch drivers were used (Dayton DMA58-4, Peerless TA6FC00-04, Tymphany PLS-P830985). All three resonate at about 200 Hz in this chamber, and twice the volume would only lower that to 165 to 185 Hz. With 2 mm of cone travel one driver reaches about 84 dB at 150 Hz and 77 dB at 100 Hz, at 1 m, so boosting the bass below about 150 Hz mostly adds distortion.

The air between the driver and the grille resonates with the grille's holes, and the treble falls above that. The first grille had 91 holes of 3.2 mm, 21 % of the pocket open, which put it at roughly 3.5 to 5 kHz. The 109 holes of 4 mm open 39 % and move it to roughly 5 to 7 kHz (`grille_hole`).

![Insides, seen through the case](../hardware/enclosure/mockups/capsule-inside.png)

![Insides, straight on](../hardware/enclosure/mockups/capsule-clearance.png)

## Electronics

- **Main board:** ESP32-S3 module, two MAX98357A amplifiers (one per speaker), speaker terminals, the power circuit from the earlier v2 design, the microSD socket and a 4-pin header for the card reader.
- **Control board:** 2.42" OLED, EC11 encoder, four 12 mm tactile switches and the ribbon header. All through-hole, soldered by hand.
- **Power:** two 18650 cells in single-cell holders, as before.
- **Amplifier supply (decided 21 December 2026):** a 5 V boost converter (TPS61023) feeds the two amplifiers, so each 4 ohm speaker gets about 3 W instead of about 1.5 W from the bare cell, and the volume is the same on battery as on USB. The amplifiers stay MAX98357A. Going to the drivers' full 6 W would need about 8 V and a different amplifier (TAS5805M class), with roughly 4 A from the cells at full volume; not chosen, since doubling the power is only a just-noticeable step louder. The battery protection gets a second pair of switches so the higher peak current does not trip it. Both figures are estimates until measured on a board.

Signals on the ribbon cable. The pin-by-pin order, the processor pins and the full parts and connection lists for both boards are in [circuit-two-boards.md](../hardware/pcb/circuit-two-boards.md):

| Signal | Pins |
| --- | --- |
| 3.3 V and ground | 2 |
| Screen data and clock | 2 |
| Encoder A, B and push switch | 3 |
| Four buttons | 4 |
| Screen reset (some 2.42" modules need it) | 1 |
| Second ground and one spare | 2 |
| **Total** | **14** |

The red stripe on the cable marks pin 1. Pin 1 will be marked on both boards.

## Speakers

Chosen driver: "GHXAMP for Guoguang 2 inch" from AliExpress, about A$29 a pair. From the listing, not yet measured: 4 ohm, 6 W, 57 mm square frame, 53 mm cut-out, 3 mm holes on a 46 mm square, 40 mm deep, short leads.

Why no port: with 0.4 litres per chamber a port would need to be about 15 mm wide and 10 to 15 cm long, a thin port makes noise at volume, the driver's figures are not published so it could not be tuned properly, and an open hole in a toy collects things. If the bass is thin, the options in order are tone adjustment in Music Assistant, then a back panel with passive radiators.

## Music on the card and the settings page

Decided 20 December 2026. The speeds are estimates for the ESP32-S3, not measurements on our board.

- **First load:** most music and stories are copied to the microSD card on a computer before the player is assembled. The card then stays inside, so the case needs no opening for it.
- **Later additions:** uploaded from the web page over Wi-Fi. Expect about 0.5 to 1 MB a second: a song in 5 to 10 seconds, an album in about a minute. Filling a whole 8 GB card this way would take hours, which is why the first load is done on a computer.
- **No USB drive mode:** the ESP32-S3's USB is the slow "full speed" kind, so it would be no faster than Wi-Fi, and it needs much more firmware work. The player also could not use the card while a computer had it.
- **Web page in place of the Bluetooth app:** one page for settings, starting music with no card in, assigning cards to folders, and uploading. It works on any phone or computer and needs no App Store.
  - At home the player is on the house Wi-Fi and the page is at the player's address.
  - Away from home the player starts its own Wi-Fi network. The phone joins it and opens the page. The phone has no internet while joined.
- **Captive portal:** used only to point the phone at the page. On an iPhone the pop-up is a cut-down browser where file uploads are unreliable, so it should say "open Safari at this address" and the real page is used in Safari.
- **Password:** the player's own network needs one, or anyone nearby could change settings or upload files.
- **Firmware work:** ESPHome has a web server and a captive portal built in. Uploading to the card, the card-to-folder editor and playing files from the card all need a custom component. None of it is started.

## Firmware changes this design implies

- A dedicated play/pause button, so the knob press is free for the menu.
- Previous and next get their own buttons, so the hold-and-turn gestures can go.
- Stop is new. Suggested behaviour: stop ends the music and returns to the start of the card; pause keeps the place.

## Button caps

Four round caps, 15 mm across, standing 1.5 mm proud of the front. Drawn, not printed: `hardware/enclosure/button-caps.sc` and `print/button-caps.3mf`.

![Button caps](images/button-caps.png)

- Each cap has a flange behind the front wall, so it cannot be pulled out from the front. It goes in from inside before the control board is fitted. The inside edge of each button hole has a 1.4 mm lead-in so the flange's cone has somewhere to sit. The outside edge has a 0.5 mm bevel, like the rim of the caps.
- A 4 mm square socket in the back sits on the switch's square plunger. The socket also keeps the symbol upright.
- The symbols (previous, next, play/pause, stop) are separate 0.6 mm deep parts set flush into the face, so they can be printed in a second colour. The caps print face down, which puts the symbols in the first three layers: the face comes out as smooth as the plate, and the colour changes are over after layer three.
- In Bambu Studio, open the 3MF and answer yes when asked whether to load it as one object with several parts. Give the four "Cap" parts one filament and the ten "Symbol" parts another. No supports are needed.

The socket assumes a 3.8 mm square plunger whose top is 7.3 mm above the board, and has not been tried on a real switch. The socket size and depth are the two numbers to correct when the switches are measured.

## Knob

A 34 mm push-on knob, 13 mm tall, with twelve shallow finger scallops round the edge. Drawn, not printed: `hardware/enclosure/knob.sc` and `print/knob.3mf`.

![Knob](images/knob.png)

- It is wider than 32 mm on purpose: if it ever comes off, it does not fit through a small-parts test cylinder (31.7 mm).
- A plain 6.0 mm round bore, 9.3 mm deep, pushes onto the encoder's split, splined shaft; the shaft end stops against the bottom of the bore. A wider recess (8 mm across, 3.5 mm deep) clears the threaded collar, which stands about 4.3 mm out of the front of the case.
- Fitted, the back of the knob floats 1.5 mm off the front of the case, which leaves room for the 0.5 mm push.
- A white ring (20 to 24 mm across, 0.6 mm deep) is set flush into the face as a separate part, like the button symbols. Print it face down. In Bambu Studio load the 3MF as one object with several parts and give "Ring" the second filament.
- 8 mm of free space remains between the knob and each button cap.

The bore depth assumes the shaft end is 20 mm above the control board, and the board sits 9.2 mm behind the front face. Both change the number that matters, which is how far the shaft stands out of the case (10.8 mm in the model). Measure that on the assembled front before printing. The 6.0 mm bore is the size the first player's knob uses; if it is loose or too tight on this encoder, change `ShaftBore` by 0.1 mm.

## Keeping the cartridge in

The cartridge drops in through the top and nothing is screwed to it. Two loose printed keys hold it down, and the back panel keeps the keys in. Drawn, not printed.

![The body from behind with the back panel off: a key through the rear socket on the chamber wall and through the end of the cartridge](images/cartridge-retention.png)

![The back panel, keys and cartridge without the body: each key passes through the end of the cartridge and is backed by a stop on the panel](images/cartridge-keys-panel.png)

- Each end of the cartridge has a notch right through it from front to back, 2.7 mm wide and 12.6 mm tall, in the 3 mm between the edge of the card and the speaker chamber wall.
- The body has two sockets for each key on the inside of the chamber wall: a closed one 0.5 mm in front of the cartridge and an open one starting 4 mm behind it. The wall itself is the outer side of both.
- A key (2.6 x 12 x 39.2 mm, `print/cartridge-key.stl`, two needed) is pushed in from the back: through the rear socket, through the cartridge and 5.7 mm into the closed socket, which stops it. The key is held both sides of the cartridge, 11 mm apart, and a pull on the cartridge tries to shear it across its 12 mm height.
- The back panel has a stop behind each key (5.2 x 12 mm, joined to the end of the finger scoop). With the panel on, a key can move back 0.5 mm at most. Take the panel off, pull the two keys out by the 6 mm that stands out of each rear socket, and the cartridge lifts out. Since 31 December 2026 the reader comes out with it, still screwed on (see below).
- Clearances: 0.3 mm each side of the key and above and below it, in the sockets and in the notch. The key's front end is chamfered 0.6 mm. Printed lying flat at 0.2 mm layers the key is 13 layers thick.
- The card slot is 87 mm wide, not 88, to leave room for the keys: 0.7 mm either side of an 85.6 mm card. Over the height of a key the key itself is the end of the slot, so a card can touch it.
- The sockets stop 12.2 mm below the top of the case and 2.9 mm short of the screw line, so that a screwdriver reaches the top two control board screws, and the rear sockets start 41.5 mm from the front so that one reaches the cradle's two screws from above. Earlier versions of 21 December 2026 (blades on the back panel, then keys in line with a pocket on the back of the cartridge) had sockets in the way of the control board screws.
- A speaker wire hole comes through each chamber wall 0.2 mm below the rear socket, near its back end; the wires have to turn down or inwards there.
- Printing: the cartridge still stands on its flange, but the roof of each notch is then a 2.7 mm overhang held only at its inner edge, and it is the face that carries the load; it may need a support or a test print. The front of each socket slopes at 45 degrees so that the body prints front face down without supports. The inner wall of each rear socket would start as a 12.6 mm bridge in mid air, so it starts as a pointed arch instead: it grows in from the top and bottom of the socket at 45 degrees and closes 6.3 mm further up. The rear socket is 16.5 mm long to make room for the arch.

![Cut through the sockets at mid height, seen from above with the front of the case at the bottom: both sockets grow out of the chamber wall at 45 degrees](images/key-sockets-section.png)

![Cut through the inner wall of a rear socket, seen from the middle of the case: the wall closes over the key's tunnel as a pointed arch, and the wire hole is just below](images/key-socket-arch.png)

- The cartridge's top plate has 6 mm rounded corners, and its seat in the body is rounded to match (6.2 mm).

Tested on 22 December 2026 with the pieces in `print/test/` (0.2 mm layers, no supports): the sockets and the arch printed cleanly, the key slides in without being loose and goes fully home, and the cartridge end is held firmly up and down.

### Card reader (30 December 2026)

![The back of the cartridge: two mounts with screw holes and two plain ones for the reader](images/cartridge-mounts.png)

Copied from the first player, which uses the same PN532 V3 module. Drawn and checked in the model, not printed.

- **Reader:** four 6 mm mounts, 3 mm tall, on the back of the cartridge, 25.4 mm apart across and 27.7 mm up. Two on one diagonal take M3 x 6 screws (2.5 mm holes, 4.7 mm deep, 1 mm of plastic left before the card slot); the module has only those two holes, so the other two mounts are plain rests. Header edge down, parts facing backwards. The module's board is 5.7 mm behind the card slot; on the first player it is 5.2 mm. The parameters `reader_z` and `reader_gap` move it.
- **The reader is screwed on before the cartridge goes in (changed 31 December 2026).** With an allowance of 3.5 mm for its parts it reaches 45.6 mm from the front. The opening in the top used to end at 43 mm, so the reader had to go on from behind, and the main board had to come off to reach its lower screw. The opening is now 17.4 mm deep instead of 14 and ends at 46.4 mm, which leaves 0.8 mm. The top plate is 21.4 mm deep instead of 18, all of it added at the back, so the card slot has not moved. In the model the cartridge, the reader and the plug on right-angled header pins go down through the opening without touching anything. The cut does not reach the walls of the speaker chambers, so they stay sealed. `hardware/enclosure/print/test/card-opening-test.stl` is the top of the case around the opening, to try with the real reader before printing the body. Not printed yet.
- **No window any more.** The cartridge's back wall had a 44 x 34 mm recess for the reader. Plastic does not stop the reader's field, the first player reads through a solid wall, and the mounts need the wall.
- **No card switch.** The first player has a lever switch under the card, but a card is too light to hold it down. The reader tells whether a card is in, and the front buttons and the knob do the rest. The price: the reader is off in deep sleep, so a card put in then does nothing until a button or the knob is pressed; the player then starts that card. The main board still has the switch's pin header (J5, GPIO15); leave it empty.
- No part touches another in the model. The reader clears the inside of the case top by 1.15 mm.

Not tested: whether a card catches on a key, the fit across the whole width with a key at each end, and the strength of the 2.6 mm key and the 1.4 mm inner socket walls.

## Soldering jig for the control board

A printed block with a flat top that the control board lies on, front face down, while it is soldered from the back. Pockets of different depths hold the front-side parts at their final heights. Drawn, not printed: `hardware/enclosure/soldering-jig.sc` and `print/soldering-jig.stl`.

![Soldering jig](images/soldering-jig.png)

- The block is 88 x 98 mm and 22.2 mm thick. Six 2.9 mm pegs go through the board's mounting holes to locate it.
- **Screen:** a 6.96 mm deep pocket for the screen (4.36 mm, measured) with the 2.5 mm printed spacer on its back, and 0.1 mm to spare. It is extended at the bottom for the loop of the flex cable.
- **Encoder:** a 6.5 mm deep pocket, with a deeper hole for the shaft and a recess for the locating tab.
- **Switches:** four 3.5 mm deep pockets, with deeper holes for the plungers. 3.5 mm is a typical body height: measure a real switch before printing.
- Notches on both sides give a finger hold for lifting the board out.

The pocket depths are the parameters `screen_d`, `encoder_d` and `button_d` in the model. Each must match its part: the parts hang from the board while it is upside down, so a pocket that is too deep leaves a gap under the part, and one that is too shallow keeps the board off the flat top.

How to use it: put the encoder and the four switches into their pockets, then the screen, glass down, with its pin header fitted and the spacer on its back. Lower the board over the pegs so every part's pins come through, then solder from the back. The ribbon header and capacitors go on the other side afterwards.

Print it with the pockets facing up; no supports are needed. A low infill is enough.

## Parts

Ordered on 20 December 2026:

| Part | Source | Quantity | Notes |
| --- | --- | --- | --- |
| 14-way ribbon cable, 2 x 7 IDC, 2.54 mm pitch, 10 cm | [AliExpress](https://www.aliexpress.com/item/1005003161799870.html) | 5 | One per player |
| 2 x 7 shrouded box header, 2.54 mm | [AliExpress](https://www.aliexpress.com/item/1005006228735956.html) | 10 | Two per player |
| 2.42" OLED screens | [Core Electronics CE09964](https://core-electronics.com.au/large-oled-i2c-display-ssd1309.html) | not recorded | One per player |

Also ordered, dates not recorded:

| Part | Source | Pack | Notes |
| --- | --- | --- | --- |
| Single 18650 holders with leads, SparkFun PRT-12899 | [Core Electronics](https://core-electronics.com.au/battery-holder-1x18650-wire-leads.html) | not recorded | Two per player. Listed at 74.5 x 21.5 x 17.7 mm, the size the case assumes |
| Speaker drivers, "GHXAMP for Guoguang 2 inch" | [AliExpress](https://www.aliexpress.com/item/1005012921869286.html) | 2 | Two per player |
| PN532 card reader | [AliExpress](https://www.aliexpress.com/item/1005008129054574.html) | not recorded | One per player |
| EC11 encoders with push switch | [AliExpress](https://www.aliexpress.com/item/2006131451.html) | 20 | One per player: 20 mm shaft, 6 mm across, splined, to match the printed knob |
| 12 x 12 x 7.3 mm tactile switches | [AliExpress](https://www.aliexpress.com/item/1005008832469150.html) | 50 | Four per player |
| KF128-2.54 screw terminals | [AliExpress](https://www.aliexpress.com/item/1005012046249808.html) | 50 | Four 2-way ones per player |

The NFC cards are from an earlier purchase whose source is not known. Examples for the rest are in the [build guide](build-guide.md#bought-parts).

Ordered 30 December 2026:

- Main and control boards, from JLCPCB.
- 18650 cells, two per player ([Jaycar SB2630](https://www.jaycar.com.au/18650-samsung-3500mah-3-7v-flat-top-li-ion-rechargeable-battery/p/SB2630)): bare flat-top cells, 65 mm long, with no protection circuit of their own (the main board has one, and longer protected cells may not fit the holders). Whether flat-top cells make contact in the holders is still to be tried.
- Control board capacitors: two 100 nF ceramic ([Jaycar RC5490](https://www.jaycar.com.au/100nf-50vdc-monolithic-capacitor/p/RC5490); holes 2.5 mm apart, its legs are 5 mm apart and need bending in) and one 10 uF electrolytic ([Jaycar RE6075](https://www.jaycar.com.au/10uf-63vdc-electrolytic-rb-capacitor/p/RE6075); 5 mm wide, 2 mm lead spacing) per board.

On the shopping list, to tick off against the order:

- Pin header strip.
- **Soft foam strip, 2 mm thick, self-adhesive on one side: about 0.6 m per player.** Buy it 5 mm wide and cut it in half lengthways. Seals the back panel to the speaker chambers. The drivers seal with their own foam. Not bought yet (30 December 2026).
- Thin double-sided tape, 0.5 mm thick at most, for the cell holders. (M3 x 8 countersunk screws and nuts, two of each, only if the tape does not hold.)
- M3 x 3 heat-set inserts (CNC Kitchen), 8 per player. In stock.
- M3 nyloc nuts and M3 x 12 cap screws for the drivers, 8 of each per player.

## To measure when the parts arrive

- **Screen:** mounting-hole spacing and diameter, header position and pin order, glass size and position, overall thickness including the parts on the back. The maker's outline drawing of the 4-pin I2C module gives a 70.08 x 48.04 mm board, a 55.40 x 27.78 mm lit area, 5.29 mm thickness and pins in the order GND, VDD, SCL, SDA along the top; the control board is placed from that drawing for now and is not to be ordered until a module has been measured.
- **Screen supply:** done 30 December 2026: a real module on the 3.3 V pin of an ESP32-S3 board starts, shows the player's normal display cleanly, and is steady with the whole screen lit (`firmware/screen-test.yaml`). It also came on straight away each time the power was unplugged and replugged, tried a few times.
- **Tactile switch:** body height, plunger height, and whether the bumps underneath are locating pegs.
- **Encoder:** body height, shaft length above the body, and whether the shaft is split.
- **Driver:** frame size, hole spacing and depth.
- **Cell holder:** length, width and height.

## Next steps

1. Measure the parts and lock the board sizes.
2. Lay out the two boards from the circuit in `hardware/pcb/`.
3. Finish the case: cell holder fixing, drawn from the listed holder size (74.5 x 21.5 x 17.7 mm) and to be checked on a real holder. Each holder goes upside down under the cradle's top plate, open side towards the battery door. The cradle's four walls already frame the pair: 0.4 mm spare front and back, 0.55 mm at each end, so no extra ribs were added. The top plate has a 3.4 mm hole over the centre of each holder for an M3 screw through the holder's centre hole with a nut on top of the plate, fitted before the cradle goes into the case. A real holder (30 December 2026) has a plain hole in plastic 2 to 2.5 mm thick, so a screw would need it countersunk by hand. The holders are therefore stuck to the top plate with thin double-sided tape, 0.5 mm at most, and the screw holes stay as a fallback. The model had assumed 1.25 mm of plastic under the cell; with 2.5 mm (`holder_floor`) the cells would have touched the battery door, so the door now has two shallow troughs that give 1 mm of room. The height of a cell in a real holder has not been measured. The holders' leads leave through a notch at each end of the cradle (8 mm wide, through the end wall for 7 mm below the top plate and through the plate's edge, starting 10 mm behind the cradle's screw lug) and rise beside the chamber wall to the main board; printed upside down, the notch in the wall ends in an 8 mm bridge. A boss for a self-tapping screw was not used because it would stand proud of the top plate, which is the face the cradle prints on. The cartridge is held by two keys and the back panel (see above). The control board posts are in the model, at a depth to be confirmed against the real screen.
4. Correct the soldering jig to the measured parts and print it.
5. Test print one speaker pocket and its grille with a real driver, then the whole case.

## Not checked yet

- **Whether the screen runs from 3.3 V.** The I2C module's schematic shows a 5 V input feeding its own 3.3 V regulator and the panel's step-up converter. A real module ran from 3.3 V on 30 December 2026, so the boards stay as they are. If another module turns out to need 5 V: the amplifier's 5 V supply can feed it over the ribbon's spare wire, the firmware keeps that supply on whenever the screen is lit, and the control board connects the screen's supply pad to the spare wire. On the main board the spare wire runs straight to a processor pin (GPIO39), which must not see 5 V, so that track has to be cut and the wire joined to the 5 V supply by hand. A pair of link positions beside the ribbon header would avoid the cut; they were not added.
- **Depth behind the front wall.** The control board sits 6.2 mm behind the inside of the front wall (the `ctl_gap` parameter in the model), on six posts with 2.5 mm pilot holes for M3 screws: beside the screen at heights 96 and 54 mm (x +/-39) and at the bottom (x +/-15, height 10.5 mm). The real screen is 4.36 mm thick (glass plus board) and sits on a 2.5 mm printed spacer (`print/screen-spacer.stl`), which takes the push when someone presses on it. A 3.4 mm spacer was tried first and kept the board off its posts; the 2.5 mm one fits. By the numbers this leaves the glass about 1.1 mm behind the floor of the pocket described next, room for a thin foam strip round the edge of the glass. The encoder body (about 6.5 mm) is taller than the gap, so the wall has a 1 mm deep, 16 x 14.8 mm pocket round the knob hole, leaving 0.7 mm to spare. The screen, spacer and encoder were tried in a printed copy of the case front (23 December 2026); the buttons have not been.
- **Knob pocket.** A real encoder (23 December 2026) fits the control board, but its body is about 14.3 mm wide and 12.7 mm tall, wider than the 14 mm pocket. It also has a 2 mm wide locating tab, halfway along its left side seen from the front, that stands about 7 mm off the board. The pocket is now 16 mm wide, with a 1 mm deeper recess for the tab. `hardware/enclosure/print/test/case-front-test.stl` is the middle of the case front with these changes and the taller screen pocket, to try with the real parts before printing the whole case.
- **Case changes made on 23 December 2026, not printed yet.** From a check of the whole assembly in 3D; no parts collide.
  - *Battery door:* a raised area (71.4 x 41.4 mm) fills the opening behind the door, so it is 3 mm thick there instead of 1.5 mm, with a 2.5 mm wide rib between the two cells. The door is held by two M3 socket head cap screws, flush in flat recesses. For these it was made 2.8 mm longer and thickened to 5.2 mm at the screws, which go into heat-set inserts because the door is opened more often than the rest.
  - *Speaker seal:* the back panel used to meet the body with no gap, so there was no room for the foam strip. The inner 1.8 mm of the rim and the tops of the two chamber walls are now 1 mm lower. The outer 1.2 mm of the rim and the screw bosses still meet the panel, so the foam is squeezed to 1 mm: use soft foam about 2 mm thick.
  - *Charge lights:* both are on the main board behind the closed back panel. The panel is thinned to 0.8 mm over each, in a 4 mm circle with a short tube round it on the inside so that the two do not mix. How well they show depends on the plastic's colour.
  - *Screen and knob:* the pocket sizes and the tab recess described above and below.
  - A clear window over the screen was considered and left out for now.
- **Screen opening.** 58 x 31 mm, so the wall overlaps the screen's 62.64 x 39.18 mm glass all round and only the lit area (55.40 x 27.78 mm) and a 1.3 to 1.6 mm margin show. Behind the opening the wall is thinned from 3 mm to 1.2 mm by a 63.9 x 41.4 mm pocket that the glass sits in, so the glass is about 1.4 mm behind the front surface instead of 3.2 mm. The 1.2 mm rim is untested against small fingers. A real module (23 December 2026) has 62.12 x 39.86 mm glass, 0.7 mm taller than the drawing, so the pocket was made 1 mm taller. The module is also thicker than drawn, 5.74 to 5.87 mm from the glass to the top of the parts on its back.
- **Driver mount (changed 31 December 2026, not printed yet).** The drivers used to screw to the inside of the front, behind a grille printed into the case. A test print with a real driver did not fit, because the edges of its frame are folded forward by about 2 mm, and it needed a cut foam strip to seal. From the front the folded edges are out of the way and the driver's own foam does the sealing. The price is supports in the two pockets when the body is printed, and one more printed part per side. Still estimated: the foam (about 2.5 mm thick from a photograph, taken as 1.6 mm when squeezed), the thickness of the frame (1 mm), how far the rubber moves, and whether the solder tabs clear the 54 mm hole. The nuts are about 60 mm below the back rim, and the two inner ones of each driver are 6.5 mm from the chamber wall.
- **Loops for cable ties (1 January 2027, not printed yet).** The case had holes and notches to lead the wires through and nothing to hold them, and a loose wire near a driver buzzes. There are now six loops, part of the body: two on each side wall of the centre bay, 36 to 43.6 mm from the front and between the main board's pads, and one inside each speaker chamber below the wire hole. Each stands 3.6 mm out of the wall, with a slot of 3.4 x 1.8 mm for a tie up to 3 mm wide, and starts as a 45 degree slope so that it prints without supports. The slots do not go through the wall, so the chambers stay sealed; the two 4 mm wire holes are closed with hot glue or silicone. The main board's connectors face into the case, so it is wired and the cables are tied before it is screwed in.
- **Nuts instead of inserts behind the drivers (1 January 2027, not printed yet).** The screws only squeeze foam, so they are never very tight and vibration could loosen them; the nylon ring holds without tension. It also saves eight inserts pressed in 60 mm deep beside a wall, and with a nut an insert would have nothing left to do. The hexagonal pocket keeps the nut from turning while the screw is driven from the front. It is only 1 mm deep because the flats of an M3 nyloc nut are only about 1.7 to 2.4 mm tall, below the rounded part that holds the ring, and a nut driver has to reach them. Screw length by the model: washer 0.5, frame 1, foam 1.6, floor 4 and nut 4 mm make 11.1 mm, so M3 x 12. The pocket faces up while the body prints. `hardware/enclosure/print/test/nut-pocket-test.stl` has pockets of three widths to try.
- Wi-Fi upload speed to the card, and whether file upload works from the phone browsers we care about.
- **Printing the body front face down (31 December 2026, not printed yet).** The card slot in the top is a 93 mm bridge and the battery door opening one of 72 mm, and both start only 1.5 mm wide. Each opening now has a snap-out panel, 0.8 mm thick with ribs every 12 mm, that stops one 0.2 mm layer below the bridge and is joined to the body only at its foot. The panels are separate bodies in the model (`Snap-out panel top` and `bottom`, hidden) and are exported into `print/body.stl` with the body. Screw holes that would start in mid-air or on supports are closed by a skin of one layer (`skin`), and the heights that matter are multiples of 0.2 mm. A test slice for a Bambu Lab P2S (0.2 mm layers, PETG, supports on the build plate only) put supports in the speaker pockets and nowhere else, and took about 8 hours and 270 g.
- The grille is 3 mm thick with 4 mm holes and 1 mm of plastic between them; strength against small fingers is untested, and so is whether it buzzes. Its 0.2 mm gap all round has not been tried on a print; it relies on the slicer's elephant foot compensation (0.15 mm), because the first layer of both parts is the visible edge.
- The driver's resonance and how much the grille dulls the treble are estimates. Measure the first with test tones, and listen with the grille on and off.

## Files

- Concept mock-up (OpenSCAD, not printable): `hardware/enclosure/mockups/mockup.scad`, concept `"capsule"`. `view="parts"` shows the pieces pulled apart, `view="body"` the body alone, `ghost=true` the insides.
- The mock-up file also holds earlier directions (a larger boom box and single-speaker `tall`, `wide` and `compact` cases).
