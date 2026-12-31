# Building a boomlet32

**Draft, 21 December 2026. Nobody has built a player from this guide yet.** The steps and their order are worked out from the 3D model and the circuit, not from a finished build. Where a step depends on something that is not settled, it says so. Expect it to change as the first player is put together.

Read the status table in the [README](../README.md) first: both boards were ordered on 30 December 2026 but none has been built, and the case has not been printed.

![The player with the case see-through, from behind](images/case-seethrough-back.png)

## What you need

### Printed pieces

All files are in `hardware/enclosure/print/`. Each STL is in the position it has in the assembled case, so turn it in the slicer as the table says. The case was drawn for 0.2 mm layers.

| File | How many | How to print |
| --- | --- | --- |
| `body.stl` | 1 | Front face down, 0.2 mm layers. Turn supports on with "on build plate only", so that they stand only in the two speaker pockets. The footprint is 244 x 106 mm |
| `speaker-grille.stl` | 2 | Outside face down, posts up. No supports |
| `back-panel.stl` | 1 | Flat on its outside face |
| `card-cartridge.stl` | 1 | Standing on its top plate. The roof of the key notch at each end is a 2.7 mm overhang and may need a support |
| `cartridge-key.stl` | 2 | Lying flat |
| `battery-cradle.stl` | 1 | Upside down, top plate on the bed |
| `battery-door.stl` | 1 | Flat |
| `screen-spacer.stl` | 1 | Flat, thin strap on the bed. Let it cool before taking it off: the strap is only 1 mm thick |
| `button-caps.3mf` | 1 (four caps) | Face down, two colours. Load as one object with several parts |
| `knob.3mf` | 1 | Face down, two colours. Load as one object with several parts |
| `soldering-jig.stl` | 1 | Pockets facing up. Measure a real switch first: its pockets are 3.5 mm deep. A tool, not part of the player |

The orientation of the back panel and the battery door is the obvious one and has not been tried. The others are described in [design.md](design.md).

### Boards

- **Main board:** ordered assembled from JLCPCB with the files in `hardware/pcb/manufacturing/`. See [hardware/pcb/README.md](../hardware/pcb/README.md) for what to upload and what to check in the preview.
- **Control board:** `hardware/pcb/boomlet32-control.kicad_pcb`. Test your screen from 3.3 V before ordering it, and check the fit first by printing `hardware/enclosure/print/test/control-board-mockup.stl`, a copy of the board with all its holes.

### Bought parts

| Part | How many | Notes |
| --- | --- | --- |
| 2.42 inch OLED module, 4-pin I2C | 1 | The board and the case opening are drawn from one maker's drawing (70.08 x 48.04 mm board) |
| EC11 rotary encoder with push switch, upright, 20 mm splined shaft | 1 | |
| 12 x 12 mm tactile switch, through-hole, square plunger | 4 | |
| 2 x 7 shrouded box header, 2.54 mm | 2 | One on each board |
| 14-way ribbon cable with 2 x 7 sockets, 10 cm | 1 | |
| PN532 NFC reader module | 1 | With a 4-wire cable to the main board |
| 2 inch, 4 ohm speaker driver, 57 mm square frame | 2 | With the foam ring that comes stuck to the back of its frame: leave it on, it is the seal. The frame's four edges are folded forward by about 2 mm |
| Single 18650 cell holder with leads, 74.5 x 21.5 x 17.7 mm | 2 | |
| 18650 cell | 2 | |
| microSD card, formatted FAT32 | 1 | |
| Upright USB-C socket, slide switch, screw terminals, pin headers | | Hand-soldered parts of the main board; part numbers are in `hardware/pcb/manufacturing/bom-main-full.csv` |
| M3 x 8 socket head cap screws | 26 | Eight for the drivers, eight for the grilles, six for the back panel, four for the main board |
| M3 x 6 socket head cap screws | 10 | Six for the control board, two for the battery door, two for the card reader |
| M3 x 10 socket head cap screws | 2 | Battery cradle |
| M3 heat-set inserts, 3 mm long, for a 4 mm hole (CNC Kitchen M3 x 3) | 16 | Eight for the drivers, six for the back panel's posts, two for the battery door. Not the 5 mm wide "Voron" size, which needs a 4.4 mm hole |
| Thin, strong double-sided tape, 0.5 mm thick at most | about 0.3 m | Cell holders to the cradle (see step 5). Not foam mounting tape, which is about 1 mm thick or more and would push the cells against the battery door |
| M3 washers | 8 | Under the drivers' screws |
| **Soft foam strip, 2 mm thick, self-adhesive on one side** | about 0.6 m | Easy to forget, and the sound suffers without it. Seals the back panel against the two speaker chambers. It is squeezed to 1 mm, so 3 mm foam is too thick. The steps it sits on are 1.8 and 3 mm wide, so buy it 5 mm wide and cut it down the middle into two 2.5 mm strips. Neoprene or EPDM sponge is softer than EVA |
| Stick-on rubber feet | 4 | |
| NFC cards | | One per album or story |

### Tools

Soldering iron, a 2.5 mm hex driver with a shaft at least 80 mm long (the control board's screws are reached from the back of the body), wire cutters and strippers, a multimeter, a computer with [ESPHome](https://esphome.io) 2026.8 or newer, and a USB-C cable.

For the heat-set inserts:

- **A soldering iron that reaches 61 mm down.** The drivers' inserts go in from the back, that far below the back rim, and the inner ones are only 6.5 mm from a chamber wall. The part of the iron that goes inside must be less than 13 mm thick.
- **A flush-press tool, made from an M10 x 150 mm bolt with its nut** (under $2 at a hardware shop). It presses each hot insert level with the plastic. Wind the nut on until the tip of the bolt just pokes out, file the tip level with the nut's face so that it is square, then take the nut off and smooth the end on fine sandpaper laid on something flat. The bolt's head is the handle. A 10 mm steel rod 150 to 200 mm long with a square end also works. Nothing wider than 12 mm fits beside the chamber wall.

## 1. Check the parts before printing

The case and the control board were drawn from listings and makers' drawings. Measure the real parts first, using the list in [design.md](design.md#to-measure-when-the-parts-arrive), and correct the model if they differ:

- the screen: board size, mounting holes, header position, pin order, thickness;
- a tactile switch: body height and plunger height;
- the encoder: body height and how far the shaft stands up;
- a driver: frame size, hole spacing, depth;
- a cell holder: outside size, and whether its fixing hole is in the middle and countersunk.

Then test the screen on its own from 3.3 V with `firmware/screen-test.yaml`. The steps are at the top of that file. If the screen needs 5 V, the main board needs a change described under "Not checked yet" in design.md.

## 2. Print

Print the key-fit test first: one key, and the two small pieces in `print/test/`, which are cut from the real model and take a fraction of the time and plastic of the body.

![The key-fit test: a piece of the body with both sockets, the end of the cartridge, and a key](images/key-fit-test.png)

- `key-fit-wall.stl` goes with the 3 mm thick front face of the case on the bed, as the body will be printed. It shows whether the sockets and the arch print cleanly without supports.
- `key-fit-cartridge-end.stl` goes with its cut face nearest the top of the case on the bed, as the cartridge will be printed. It shows whether the roof of the notch needs a support.
- The key should slide through the rear socket, the cartridge end and into the closed socket with a little play (0.3 mm a side), and come out again by hand.

If the fit is wrong, correct the model before printing the body, which is the long one. Then print the rest.

Print the speaker test next: `print/test/speaker-pocket-test.stl`, one speaker pocket on its own, printed like the body, and one grille. Fit a real driver and the grille as in step 6. Look at whether the driver's solder tabs pass through the 54 mm hole, whether its foam is squeezed evenly all round, whether the grille drops in and sits flush, and whether anything buzzes when it plays loudly. The gap round the grille is only 0.2 mm, so leave the slicer's elephant foot compensation on (0.15 mm). If the grille is tight, take the lip off its front edge with a few strokes of fine sandpaper, or raise `grille_gap` in the model.

When the body is printed:

1. Pull the supports out of the two speaker pockets. The marks they leave are behind the grilles.
2. Snap out the two thin ribbed panels in the card slot and in the battery door opening. They hold up the long bridges over those openings while the body prints. Each is joined to the body only along the edge nearest the front: run a knife along that edge, then bend the panel outwards. Trim what is left.
3. The eight driver screw holes and the eight holes for the grille's screws are closed by a skin one layer thick, which gives them a clean start. Push a screw or an awl through each.

![The body as it prints, seen from below: the snap-out panel in the battery door opening, dark, and the one in the card slot behind the screen opening](images/snap-out-panels.png)

These steps were worked out from the model and from the sliced layers, and have not been tried on a print.

Check on the printed body:

- a key slides through the rear socket on each chamber wall, through the cartridge and into the closed socket in front of it;
- the caps drop into their holes from inside and move freely;
- a grille drops into its recess, sits flush with the front, and does not flex under a firm thumb.

## 3. Solder the main board

The board arrives with its small parts fitted. Solder by hand:

1. On the side with the assembled parts: the upright USB-C socket and the slide switch. They must stand square, because they reach through openings in the back panel.
2. On the other side: the ribbon header, the four screw terminals (two speakers, two cells) and the pin header for the card reader. Leave the holes marked CARD SWITCH empty: this player has no card switch. Turn each terminal so that its wire openings are on the side with the thin printed line: up for the cells, towards the middle of the board for the speakers.

Before going on, power the board from USB with nothing else connected and check 3.3 V at the test pad. Then put the firmware on it (step 9) and check that it starts. Faults are far easier to find now than inside the case.

## 4. Solder the control board

Everything on it is through-hole. Use the printed jig so the knob, buttons and screen end up at the heights the case expects:

1. Put the encoder and the four switches into their pockets in the jig. Fit the pin header to the screen with its short pins through the screen and the long ones pointing back; the other way round, the pins hit the case front. Lay the screen glass down in its pocket and put the printed spacer on its back, thin strap upwards and over the screen's flex cable.
2. Lower the board over the six pegs so every part's pins come through and the board lies flat on the jig.
3. Solder from the back, then trim the long header pins.
4. Turn the board over and solder the ribbon header and the capacitors on the other side.

Pin 1 of the ribbon header is marked on both boards. The red stripe on the cable goes to pin 1 at both ends.

## 5. Fit the cell holders to the cradle

Do this without cells in the holders.

Each holder goes upside down under the cradle's top plate, open side facing down towards where the battery door will be. Stick it there with thin double-sided tape. The cradle's walls hold the pair in place sideways and the battery door is just below the cells, so the tape mainly has to hold while you take a cell out.

1. Wipe the back of each holder and the inside of the top plate with isopropyl alcohol and let them dry.
2. Cover as much of the holder's back as you can with tape. It must be 0.5 mm thick at most: there is only 1 mm of room between the cells and the battery door.
3. Lead the wires out through the notches, as described below, before you stick the holder down. It is hard to move afterwards.
4. Press each holder down hard for about 30 seconds, and leave it overnight before you put cells in.

If the tape does not hold, use a screw: the top plate has a hole over the middle of each holder for an M3 x 8 countersunk screw, from inside the holder, with a nut on top of the plate. The holder's own hole is plain, in plastic 2 to 2.5 mm thick, so first widen its inside edge by hand with a countersink bit or a 6.5 mm drill until the screw head sits just below the surface. Do not go right through. Then cover the head with insulating tape, so it cannot rub through the cell's wrapper.

Lead the wires out before fixing the holders. Each end of the cradle has a notch, 8 mm wide, through the end wall and the edge of the top plate, towards the back. The leads at that end of both holders go out through it and straight up beside the speaker chamber wall, then across to the battery terminals on the main board. Keep them forward of the main board's screw pad, which is just above and behind the notch.

![The battery cradle from behind: a notch at each end for the holders' leads](images/battery-cradle.png)

Not tried: whether the leads of real holders are long enough and come out where the notches are.

## 6. Build up the body from the front

First press the sixteen heat-set inserts into their 4 mm holes: four round each speaker opening, from the back, six in the posts at the back rim and two in the bottom, for the battery door. Do the speaker ones first, while there is room for the iron. For each one:

1. Push it in with the soldering iron until it stands 0.3 to 0.5 mm above the surface, then take the iron away.
2. At once, press the cold flush-press tool (see [Tools](#tools)) straight down on it until the tool touches the plastic all round, and hold it for 5 to 10 seconds while the plastic sets.
3. When it is cool, trim any plastic that has bulged up, and run an M3 screw in by hand to check that the insert is straight and its thread is clear.

The drivers' inserts go in from the back because their screws come from the front: the screws then pull them against 2 mm of plastic, not out of their holes. The other side of each hole is only 3.4 mm wide, so stop when the insert is level.

The other screws cut their own thread in 2.5 mm holes, so do not overtighten them.

1. **Drivers**, from the front. Leave the foam ring on the back of the frame. Pass the wires in first, then set the driver in its pocket. Fix it with four M3 x 8 screws from the front, a washer under each, tightened a little at a time in a cross pattern until the foam is squeezed all round. By the model it goes from about 2.5 mm to 1.6 mm. The foam settles, so tighten them once more the next day, before the grille goes on. Pass the wires through the hole in the chamber wall into the centre bay. The hole is just below the socket for the cartridge key, so lead them down or inwards at once, clear of the socket.
2. **Grilles.** Drop each one into its recess with its four posts in their holes. It rests on a ledge above and below the driver, flush with the front. Fix it from inside the case with four M3 x 8 screws, which cut their own thread in the posts. Stop as soon as they are snug: they only have to hold the grille.

Now lay the body front face down on a cloth.

3. **Button caps.** Drop the four caps into their holes from inside, symbols the right way up: previous and next above, play/pause and stop below.
4. **Control board.** Plug the ribbon cable into it first. The two pairs of posts for the main board stand in the way of a straight path: turn the board about 25 degrees, one side edge first, until it is past them, then square it up. This was worked out from the 3D model and has not been tried. Lower the board onto its six posts so each switch plunger enters its cap's square socket and the encoder shaft goes through the front. Fix it with six M3 screws from behind. Check that every button clicks and returns, and that the knob turns and clicks.
5. **Battery cradle.** Lower the cradle, with its holders, into the bottom of the centre bay. Fix it with two screws from above, through the card opening in the top of the body. This must be done before the cartridge goes in.

## 7. Cartridge and keys

1. Lower the cartridge through the opening in the top until its top plate sits flush in its seat.
2. From the back, push a key through the rear socket on each chamber wall, through the end of the cartridge, until it stops in the closed socket in front. About 6 mm of each key is left standing out of the rear socket.
3. **Card reader**, from the back. It does not fit through the opening in the top, so it goes on after the cartridge. Hold it with its parts facing backwards and its header pins at the bottom, and fix it with two M3 x 6 screws into the two mounts with holes. The other two mounts only support it. Plug in its cable now: the main board will cover the lower screw.

![The back of the cartridge: two mounts with screw holes and two plain ones for the reader](images/cartridge-mounts.png)

Nothing is screwed to the cartridge. The keys hold it down, and the back panel keeps the keys in. To take the cartridge out later: back panel off, main board off, unscrew the reader, pull both keys, lift the cartridge.

![A key through the rear socket and the end of the cartridge](images/cartridge-retention.png)

## 8. Main board, wiring and music

1. **Music.** Copy the music onto the microSD card on a computer: one folder for each album or story (see [firmware/README.md](../firmware/README.md)). Put the card into the socket on the main board now. It cannot be reached once the case is closed.
2. **Main board.** Stand the board upright at the back of the centre bay, USB-C socket and switch facing backwards, and screw it to its four pads.
3. **Wiring.**
   - ribbon cable from the control board to the ribbon header, red stripe to pin 1;
   - left and right speaker wires to their screw terminals;
   - card reader to its 4-pin header (ground, power, data, clock: check the order against the reader's own labels);
   - each cell holder's leads to its own battery terminal, red to positive (marked + on the board). The wires go into the top of the battery terminals, so leave enough length to loop over.
4. Leave the cells out for now. Plug in USB and check that the screen comes on, the buttons and knob do what the screen says, and a card is read.

## 9. Firmware

There are two ways.

**Ready-made firmware (no tools to install).** Not published yet; when it is, it will be on the project's releases page.

1. Connect the board by USB and write `firmware.factory.bin` to it at address 0, for example with the web page at `https://web.esphome.io` in Chrome or Edge.
2. The player opens its own Wi-Fi network and makes itself a password. On the player: knob, Info, turn the knob once to see both.
3. Join that network from a phone with that password and give the page that opens your home Wi-Fi details.
4. Open `http://<player address>:8080`, sign in with the name `boomlet` and the player's password, and give each NFC card a folder.

**Your own build**, in `firmware/`, with [ESPHome](https://esphome.io) installed:

1. Copy `secrets.example.yaml` to `secrets.yaml` and fill in your Wi-Fi name and password, and a password for the player (its web page and its own network).
2. Optional, for AirPlay from an iPhone: `python3 tools/fetch-airplay-key.py` (see the firmware notes for what that key is).
3. Connect the board by USB and run `esphome run boomlet32.yaml`. The first time, choose the USB port when asked. Later updates can go over Wi-Fi.
4. Open `http://<player address>:8080`, sign in with the name `boomlet` and your password, and give each NFC card a folder.

The firmware has run on a prototype board without screen, knob, reader or memory card, and not yet on the boomlet32 boards. [firmware/README.md](../firmware/README.md) lists what is untested.

## 10. Close the case

1. Stick soft foam, about 2 mm thick, on the lowered step inside the rim and on the tops of the two chamber walls, so each speaker chamber is sealed. The back panel squeezes it to 1 mm.
2. Put the back panel on. The USB-C socket and the switch lever come through their openings, and the two stops on the panel end up behind the keys. Fix it with six M3 x 8 cap screws. The heads sit flush in their recesses.
3. Turn the player onto its back. Put the two cells into the holders through the opening in the bottom, the right way round as marked in each holder. To take a cell out later, lever up one end gently with a finger on the holder, so that the holder is not pulled off its tape.
4. Fit the battery door and screw it down with two M3 x 6 cap screws. Longer ones reach the bottom of their holes before they are tight. **The door must always be screwed on:** the cells must not be reachable by a child without a tool.
5. Push the knob onto the encoder shaft until it stops. It should float about 1.5 mm off the front and click when pressed.
6. Stick the four rubber feet into their recesses underneath.

## 11. First use

- Switch on at the back. Put a card in the top: its folder starts playing.
- Turn the knob for volume. Press it for the menu (sleep timer, information).
- Charge by USB-C.
- If the player stays dead after you fit the cells, plug in USB for a moment. The battery protection chip can start in its off state and is woken by the charger. Expected from how such chips work, not yet seen on this board.
- In Home Assistant the player appears through ESPHome, with a volume limit and a "Playback Allowed" switch.

## What this guide cannot tell you yet

- Whether the drivers fit their pockets, whether their own foam seals well enough, and whether the grilles stay quiet at full volume. The speakers were moved to the front after the first test piece did not fit; the new one has not been tried.
- Any of the screw lengths. They come from the model and have not been tried.
- Whether double-sided tape keeps the cell holders in place when a cell is taken out.
- Whether the cell holders' leads reach the main board through the notches in the cradle.
- Whether the card reader reads every card through the cartridge: the mounts are copied from the first player but have not been printed for this one.
- Whether the keys fit as drawn, and whether the cartridge prints without support.
- Anything measured on a finished player: battery life, loudness, how long it takes to start.
