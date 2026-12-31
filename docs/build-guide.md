# Building a boomlet32

**Draft, updated 31 December 2026. Nobody has built a player from this guide yet.** The steps and their order are worked out from the 3D model and the circuit, not from a finished build. Where a step depends on something that is not settled, it says so. Expect it to change as the first player is put together.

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

### Colours

Any colours work. This is the plan for the first player:

| Colour | Pieces |
| --- | --- |
| Pastel blue (Siddament PETG V2, Pastel Blue) | Body, both speaker grilles, back panel, battery door |
| Orange | Knob, the four button caps, card cartridge |
| White | The ring on the knob and the symbols on the button caps |
| Anything left over | Battery cradle, screen spacer, cartridge keys, soldering jig: none of them shows on the finished player |

- The grilles are in the body colour so that they blend into the front. In orange they would be the largest coloured areas on the player and draw the eye away from the knob and buttons.
- Print the grilles and the body from the same roll and on the same build plate, front face down, so that shade and texture match. Print a grille first: it takes about an hour and 10 g, and shows the real shade before you start the body, which takes about 8 hours and 270 g.
- The two 3MF files open in purple and white. Those are only preview colours: give the parts named "Knob" and "Cap" the orange filament, and those named "Ring" and "Symbol" the white.
- The charge lights shine through thin spots in the back panel, so a dark back panel may hide them.

### Boards

- **Main board:** ordered assembled from JLCPCB with the files in `hardware/pcb/manufacturing/`. See [hardware/pcb/README.md](../hardware/pcb/README.md) for what to upload and what to check in the preview.
- **Control board:** `hardware/pcb/boomlet32-control.kicad_pcb`. Test your screen from 3.3 V before ordering it, and check the fit first by printing `hardware/enclosure/print/test/control-board-mockup.stl`, a copy of the board with all its holes.

### Bought parts

Quantities are for one player. Most listings sell packs, so the leftovers go towards a second one.

**About the links.** Those marked "bought for the first player" are what was ordered for it. They have not all arrived or been fitted yet, so they are not proven either. The rest are examples found on 31 December 2026, and only their titles were checked. AliExpress listings change and disappear often, and many sell several sizes on one page, so go by the "what to choose" column and not by the picture. If a link is dead, search for the words in the first column.

**Three parts must match the main board exactly:** the USB-C socket, the power switch and the screw terminals. The LCSC links are for the exact parts the board was drawn for, and are the safer choice. Look-alikes can have different pins or a different height.

#### Soldered to the main board by hand

JLCPCB fits all the small parts. These are left for you:

| Part | How many | What to choose and check | Where |
| --- | --- | --- | --- |
| Upright USB-C socket, 16-pin, through-hole | 1 | SHOU HAN TYPE-C 16PLC-H10.0. It must be **10.0 mm** tall to reach through the back panel, and have 16 pins, not 6, 14 or 24 | [LCSC C3151747](https://www.lcsc.com/product-detail/C3151747.html) (exact part), or [AliExpress](https://www.aliexpress.com/item/1005009514198319.html): choose 10.0 mm and compare its pins with the board |
| Upright slide switch, 3 pins | 1 | SHOU HAN SS12D07VG6: the number at the end is the lever length, **6 mm** | [LCSC C2939728](https://www.lcsc.com/product-detail/C2939728.html) (exact part), or [AliExpress](https://www.aliexpress.com/item/1005008114427670.html): choose 6 mm |
| Screw terminal, 2-way, 2.54 mm pitch | 4 | KF128-2.54-2P. Two for the speakers, two for the cells | [LCSC C474920](https://www.lcsc.com/product-detail/C474920.html) (exact part), or [AliExpress](https://www.aliexpress.com/item/1005012046249808.html), 50 pieces, bought for the first player: choose 2P |
| 2 x 7 shrouded box header, 2.54 mm, straight | 2 | 14 pins, through-hole, straight and not right-angle. One is for the control board | [AliExpress](https://www.aliexpress.com/item/1005006228735956.html), bought for the first player: choose 14 pin |
| Pin header strip, 2.54 mm, single row | 1 strip of 40 | Snap off 4 pins for the card reader's place on the main board and 4 for the screen. The reader itself needs right-angled pins, see its row | [AliExpress](https://www.aliexpress.com/item/32670970932.html) |

The board also has places for a card switch (J5) and spare pins (J6). Leave both empty.

#### Control board

This board has no small parts and comes bare. It also takes one of the box headers above.

| Part | How many | What to choose and check | Where |
| --- | --- | --- | --- |
| 2.42 inch OLED screen, SSD1309, 128 x 64, **4-pin I2C** | 1 | Pins in the order GND, VDD, SCL, SDA, and a board of 70.08 x 48.04 mm: the case and board are drawn for that one. Not the 7-pin SPI version. It comes with a 4-pin header to solder on | [Core Electronics CE09964](https://core-electronics.com.au/large-oled-i2c-display-ssd1309.html) (Australia), bought for the first player, or [AliExpress](https://www.aliexpress.com/item/1005006344573856.html): compare the board size and pin order |
| EC11 rotary encoder with push switch, upright | 1 | **20 mm** shaft, 6 mm across, splined ("plum") and not D-shaped ("half") | [AliExpress](https://www.aliexpress.com/item/2006131451.html), 20 pieces, bought for the first player: choose 20 mm, plum if asked |
| 12 x 12 mm tactile switch, through-hole, square plunger | 4 | 12 x 12 x 7.3 mm, 4 pins. No caps needed: the printed ones go straight on the square plunger | [AliExpress](https://www.aliexpress.com/item/1005008832469150.html), 50 pieces, bought for the first player |
| 100 nF ceramic capacitor, through-hole | 2 | Marked 104. The holes are 2.5 mm apart: legs 5 mm apart also go in if you bend them gently. 16 V or more | [Jaycar RC5490](https://www.jaycar.com.au/100nf-50vdc-monolithic-capacitor/p/RC5490) (Australia), bought for the first player, legs 5 mm apart, or [AliExpress](https://www.aliexpress.com/item/2000733997.html), 100 pieces, 2.54 mm apart |
| 10 uF electrolytic capacitor, through-hole | 1 | 5 mm across, legs 2 mm apart. 16 V or more. The longer leg is positive | [Jaycar RE6075](https://www.jaycar.com.au/10uf-63vdc-electrolytic-rb-capacitor/p/RE6075) (Australia), bought for the first player, or [AliExpress](https://www.aliexpress.com/item/1005010812151238.html), 5 x 11 mm |

#### Speakers, card reader, power and wiring

| Part | How many | What to choose and check | Where |
| --- | --- | --- | --- |
| 2 inch, 4 ohm full-range speaker driver | 2 | **57 mm square frame**, 53 mm cut-out, screw holes on a 46 mm square, about 40 mm deep. Many "2 inch" drivers are 52 mm and do not fit. With the foam ring that comes stuck to the back of its frame: leave it on, it is the seal. The frame's four edges are folded forward by about 2 mm | [AliExpress](https://www.aliexpress.com/item/1005012921869286.html), "GHXAMP for Guoguang 2 inch", a pair, bought for the first player |
| PN532 NFC reader module, V3 | 1 | The red V3 board with two screw holes. The mounts in the case are drawn for it. Set its two small switches to I2C. Its 4-pin header must be a right-angled one, with the pins pointing away from the board's edge: straight pins with a plug on them do not fit. Nothing on the board may stand more than about 4 mm high | [AliExpress](https://www.aliexpress.com/item/1005008129054574.html), bought for the first player |
| 4-wire cable, 2.54 mm sockets at both ends | 1 | Female to female, 20 cm. From the reader to the main board | [AliExpress](https://www.aliexpress.com/item/32852345973.html) |
| 14-way ribbon cable with 2 x 7 sockets | 1 | 14 pin, 2.54 mm pitch, female to female, 10 cm | [AliExpress](https://www.aliexpress.com/item/1005003161799870.html), bought for the first player: choose 14 pin, 10 cm |
| Two-core speaker wire, 22 AWG | about 1 m | Only if the drivers' own leads do not reach the main board | [AliExpress](https://www.aliexpress.com/item/1005009193164415.html): choose 22 AWG |
| Single 18650 cell holder with leads | 2 | 74.5 x 21.5 x 17.7 mm outside. One cell each, not a double holder | [Core Electronics PRT-12899](https://core-electronics.com.au/battery-holder-1x18650-wire-leads.html) (Australia), bought for the first player: SparkFun's holder, listed at exactly this size. Or [AliExpress](https://www.aliexpress.com/item/1005006160957345.html): check the size |
| 18650 lithium-ion cell | 2 | Bare flat-top cells, 65 mm long, two the same, bought together. Longer cells with a built-in protection circuit may not fit; the main board has its own | [Jaycar SB2630](https://www.jaycar.com.au/18650-samsung-3500mah-3-7v-flat-top-li-ion-rechargeable-battery/p/SB2630) (Australia, Samsung 3500 mAh), bought for the first player, or a battery shop near you. **Do not buy these on AliExpress:** fake and re-wrapped cells are common, and these go in a toy |
| microSD card, formatted FAT32 | 1 | 32 GB or smaller usually comes as FAT32. A known brand | A shop near you: fake cards are common online |

#### Screws, nuts and inserts

| Part | How many | What to choose and check | Where |
| --- | --- | --- | --- |
| M3 x 8 socket head cap screw | 18 | Eight for the grilles, six for the back panel, four for the main board | [AliExpress](https://www.aliexpress.com/item/1005005218718202.html): one page for all four lengths |
| M3 x 6 socket head cap screw | 10 | Six for the control board, two for the battery door, two for the card reader | Same page |
| M3 x 10 socket head cap screw | 2 | Battery cradle | Same page |
| M3 x 12 socket head cap screw | 8 | The drivers | Same page |
| M3 nyloc nut (nut with a nylon ring) | 8 | The drivers. 5.5 mm across the flats, 4 mm tall (DIN 985) | [AliExpress](https://www.aliexpress.us/item/3256806808789087.html): choose M3. Or any hardware shop |
| M3 washer | 8 | Under the drivers' screws. 7 mm across, 0.5 mm thick (DIN 125) | [AliExpress](https://www.aliexpress.com/item/1005007974012240.html): choose M3 |
| M3 heat-set insert, **3 mm long**, for a 4 mm hole | 8 | Six for the back panel's posts, two for the battery door. The case is drawn for CNC Kitchen's M3 x 3, which is 4.5 mm or a little more across. Not the 5 mm wide "Voron" size, which needs a 4.4 mm hole, and not the 5.7 mm long one, which is too deep | [AliExpress](https://www.aliexpress.com/item/1005004317573745.html), 50 pieces: choose M3 x 3 x 4.5 |

#### Foam, tape, feet and cards

| Part | How many | What to choose and check | Where |
| --- | --- | --- | --- |
| **Soft foam strip, 2 mm thick, sticky on one side** | about 0.6 m | Easy to forget, and the sound suffers without it. Seals the back panel against the two speaker chambers. It is squeezed to 1 mm, so 3 mm foam is too thick. The steps it sits on are 1.8 and 3 mm wide, so buy it 5 mm wide and cut it down the middle into two 2.5 mm strips. Neoprene or EPDM sponge is softer than EVA | [AliExpress](https://www.aliexpress.com/item/33044536486.html), EVA: choose 5 mm wide, 2 mm thick |
| Thin, strong double-sided tape | about 0.3 m | 0.5 mm thick at most. Holds the cell holders to the cradle (see step 5). Not foam mounting tape, which is about 1 mm thick or more and would push the cells against the battery door | [AliExpress](https://www.aliexpress.com/item/1005002294235627.html), 0.2 mm: choose 10 mm wide |
| Stick-on rubber feet, round | 4 | 10 to 12 mm across and at least 2 mm thick: the recesses are 12.4 mm wide and 1 mm deep | [AliExpress](https://www.aliexpress.com/item/1005011667834990.html): choose the size |
| Cable ties, 2.5 mm wide, about 100 mm long | about 8 | For the loops in the case, whose slots are 3.4 x 1.8 mm | Any hardware or electronics shop |
| Hot glue or neutral-cure silicone | a little | Seals the holes for the speaker wires. Not silicone that smells of vinegar: it can corrode copper | Any hardware shop |
| Soft foam or felt tape | about 20 cm | To wrap the spare length of the card reader's cable. An offcut of the foam strip will do | Any hardware shop |
| NFC cards, 13.56 MHz | one per album or story | Bank-card size, 85.6 x 54 mm and about 0.8 mm thick. NTAG213 or NTAG215. Not the small 30 x 22 mm cards or the round tags, and not 125 kHz cards | [AliExpress](https://www.aliexpress.com/item/1005008218417278.html), 10 or 50 pieces: check the size |

**Only if the tape does not hold the cell holders:** two M3 x 8 countersunk screws and two M3 nuts (see step 5).

### Tools

Soldering iron, a 2.5 mm hex driver with a shaft at least 80 mm long (the control board's screws are reached from the back of the body), wire cutters and strippers, a multimeter, a 5.5 mm nut driver (at least 65 mm long and less than 12 mm thick, for the nuts behind the drivers), a computer with [ESPHome](https://esphome.io) 2026.8 or newer, and a USB-C cable.

You also need solder, isopropyl alcohol, a sharp knife and fine sandpaper.

For the heat-set inserts, besides the soldering iron:

- **A flush-press tool, made from an M10 bolt with its nut** (under $2 at a hardware shop). It presses each hot insert level with the plastic. Wind the nut on until the tip of the bolt just pokes out, file the tip level with the nut's face so that it is square, then take the nut off and smooth the end on fine sandpaper laid on something flat. The bolt's head is the handle. A 10 mm steel rod with a square end also works.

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

Print the speaker test next: `print/test/speaker-pocket-test.stl`, one speaker pocket on its own, printed like the body, and one grille. With it print `print/test/nut-pocket-test.stl`, a small strip that takes about 10 minutes. It has three pockets for an M3 nut, 5.5, 5.6 and 5.7 mm wide, marked with one, two and three notches. The case is drawn with the middle one. If your nuts do not go into it, or fall straight out, set `nut_af` in the model to the width that holds them and export the body again. Fit a real driver and the grille as in step 6. Look at whether the driver's solder tabs pass through the 54 mm hole, whether its foam is squeezed evenly all round, whether the grille drops in and sits flush, and whether anything buzzes when it plays loudly. The gap round the grille is only 0.2 mm, so leave the slicer's elephant foot compensation on (0.15 mm). If the grille is tight, take the lip off its front edge with a few strokes of fine sandpaper, or raise `grille_gap` in the model.

Print the card opening test as well: `print/test/card-opening-test.stl`, the top of the case around the card slot, and the real `card-cartridge.stl`, which you need anyway. The test piece is already turned the right way: it stands on its long edge, 34 mm tall, and needs no supports. By the slicer it takes about 50 minutes and 10 g, and the cartridge about an hour and 26 g.

![The card opening test as it stands on the print bed, with the ribbed snap-out panel in the opening](images/card-opening-test.png)

1. Snap out the ribbed panel, as described below for the body. This is also the first try of that panel.
2. Screw the reader to the cartridge as in step 7, plug its cable in, and lower both through the opening. The edge of the test piece that was on the bed is the front of the case, so the reader goes towards the other edge, where the rim is wider. By the model the reader passes the back edge with 0.8 mm to spare.
3. The top plate should drop into its seat and sit flush all round.
4. Hold a card in the slot and look at whether it goes in and comes out easily.

If the reader touches the edge, its parts are taller than the 3.5 mm the model allows. Measure them before printing the body.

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

What holds what, for this step and the ones after it:

| What | Screws | What they go into |
| --- | --- | --- |
| Drivers | 8 of M3 x 12, with washers | Nyloc nuts, in the hexagonal pockets behind the drivers |
| Grilles | 8 of M3 x 8 | Straight into the plastic of the grilles' posts |
| Control board | 6 of M3 x 6 | Straight into the plastic of its posts |
| Battery cradle | 2 of M3 x 10 | Straight into the plastic |
| Card reader | 2 of M3 x 6 | Straight into the plastic of the cartridge |
| Main board | 4 of M3 x 8 | Straight into the plastic of its pads |
| Back panel | 6 of M3 x 8 | **Heat-set inserts**, in the posts at the back rim of the body |
| Battery door | 2 of M3 x 6 | **Heat-set inserts**, in the bottom of the body |

The inserts are where the case is opened again later, for repairs or to change the cells: metal threads last, and a screw driven into plastic wears its hole out.

First press the eight heat-set inserts into their 4 mm holes: six in the posts at the back rim and two in the bottom, for the battery door. For each one:

1. Push it in with the soldering iron until it stands 0.3 to 0.5 mm above the surface, then take the iron away.
2. At once, press the cold flush-press tool (see [Tools](#tools)) straight down on it until the tool touches the plastic all round, and hold it for 5 to 10 seconds while the plastic sets.
3. When it is cool, trim any plastic that has bulged up, and run an M3 screw in by hand to check that the insert is straight and its thread is clear.

The drivers have no inserts. Their screws go right through into nyloc nuts, because a screw that only squeezes foam is never very tight and could shake loose.

The screws that go straight into the plastic cut their own thread in 2.5 mm holes, so do not overtighten them.

1. **Drivers**, from the front. Leave the foam ring on the back of the frame. Pass the wires in first, then set the driver in its pocket. Put four M3 x 12 screws in from the front, a washer under each head. From the back, press an M3 nyloc nut into the hexagonal pocket at each hole, flat side in and nylon ring towards you, and turn the screw until it catches. The pocket is only 1 mm deep: it stops the nut turning while you work from the front, and the nut driver still fits over the part that stands out. Hold the nut with the driver when the screw reaches the nylon ring and gets stiff. Tighten a little at a time in a cross pattern until the foam is squeezed all round, and no further, or the frame may bend. By the model the foam goes from about 2.5 mm to 1.6 mm, and the end of each screw then stands about 1 mm out of its nut. The foam settles, so tighten them once more the next day, before the grille goes on. Pass the wires through the hole in the chamber wall into the centre bay. The hole is just below the socket for the cartridge key, so lead them down or inwards at once, clear of the socket.
2. **Grilles.** Drop each one into its recess with its four posts in their holes. It rests on a ledge above and below the driver, flush with the front. Fix it from inside the case with four M3 x 8 screws, which cut their own thread in the posts. Stop as soon as they are snug: they only have to hold the grille.

![Behind a driver, seen from the back: the four hexagonal nut pockets round the opening. The round recesses above and below are for the grille's screws](images/driver-nut-pockets.png)

Now lay the body front face down on a cloth.

3. **Button caps.** Drop the four caps into their holes from inside, symbols the right way up: previous and next above, play/pause and stop below.
4. **Control board.** Plug the ribbon cable into it first. The two pairs of posts for the main board stand in the way of a straight path: turn the board about 25 degrees, one side edge first, until it is past them, then square it up. This was worked out from the 3D model and has not been tried. Lower the board onto its six posts so each switch plunger enters its cap's square socket and the encoder shaft goes through the front. Fix it with six M3 x 6 screws from behind. Check that every button clicks and returns, and that the knob turns and clicks.
5. **Battery cradle.** Lower the cradle, with its holders, into the bottom of the centre bay. Fix it with two M3 x 10 screws from above, through the card opening in the top of the body. This must be done before the cartridge goes in.

## 7. Cartridge and keys

1. **Card reader**, on the bench. Hold it against the back of the cartridge with its parts facing away from the cartridge and its header pins at the bottom, pointing down. Fix it with two M3 x 6 screws into the two mounts with holes. The other two mounts only support it.
2. Lower the cartridge, with the reader on it, through the opening in the top until its top plate sits flush in its seat. The reader goes towards the back of the case. There is only 0.8 mm between it and the edge of the opening, so keep the cartridge upright.
3. From the back, push a key through the rear socket on each chamber wall, through the end of the cartridge, until it stops in the closed socket in front. About 6 mm of each key is left standing out of the rear socket.
4. From the back, plug the cable onto the reader's pins. Do it now, while the main board is not in the way yet.

![The back of the cartridge: two mounts with screw holes and two plain ones for the reader](images/cartridge-mounts.png)

![The reader on the back of the cartridge, ready to be lowered in. The red block is the space the model allows for the reader and its parts](images/cartridge-reader.png)

The cartridge itself has no screws. The keys hold it down, and the back panel keeps the keys in. To take the cartridge out later: back panel off, pull both keys, and lift the cartridge out with the reader on it. The main board can stay in if the reader's cable has enough slack to come up with it; this has not been tried.

![A key through the rear socket and the end of the cartridge](images/cartridge-retention.png)

## 8. Main board, wiring and music

1. **Music.** Copy the music onto the microSD card on a computer: one folder for each album or story (see [firmware/README.md](../firmware/README.md)). Put the card into the socket on the main board now. It cannot be reached once the case is closed.
2. **Wiring, with the board still outside the case.** Its connectors are on the side that faces into the case and cannot be reached once it is in place. Lay the board just behind the open back and connect:
   - ribbon cable from the control board to the ribbon header, red stripe to pin 1;
   - left and right speaker wires to their screw terminals;
   - card reader to its 4-pin header (ground, power, data, clock: check the order against the reader's own labels);
   - each cell holder's leads to its own battery terminal, red to positive (marked + on the board). The wires go into the top of the battery terminals, so leave enough length to loop over.
3. **Test.** Leave the cells out for now. Put the firmware on over USB (step 9), then check that the screen comes on, the buttons and knob do what the screen says, a card is read and both speakers play. Unplug it again.
4. **Tie the cables down**, so that nothing can flap or buzz. There are two loops for cable ties on each side wall of the centre bay and one inside each speaker chamber, just below the hole for the speaker wire. They take ties up to 3 mm wide.
   - In each chamber: tie the speaker wire to the loop, clear of the back of the driver.
   - In the centre bay: tie the speaker wire and the cell leads to the loops on their side. Leave just enough free wire after the loop for the board to come out again.
   - Card reader cable: fold the spare length together, wrap it in soft foam or felt tape and tie it loosely to an upper loop. It needs a little slack, so that the cartridge can be lifted out later.
   - Seal the two holes for the speaker wires with a blob of hot glue or neutral-cure silicone. An open hole lets air through from the speaker chamber, which can hiss and costs some bass, and the wire can rattle in it.
   - Cut the ties off short, with no sharp ends against a wire.
5. **Main board.** Stand the board upright at the back of the centre bay, USB-C socket and switch facing backwards, without trapping a cable behind it, and screw it to its four pads with M3 x 8 screws.

![Loops for cable ties: two on the side wall of the centre bay, between the pads for the main board, and one inside each speaker chamber](images/cable-tie-loops.png)

## 9. Firmware

There are two ways.

**Ready-made firmware (no tools to install).** Not published yet; when it is, it will be on the project's releases page.

1. Connect the board by USB and write `firmware.factory.bin` to it at address 0, for example with the web page at `https://web.esphome.io` in Chrome or Edge.
2. The player opens its own Wi-Fi network, `boomlet32-` and six characters of its own, and makes itself a password. On the player: knob, Info, turn the knob once to see both.
3. Join that network from a phone with that password and give the page that opens your home Wi-Fi details.
4. Open `http://<player address>:8080`, sign in with the name `boomlet` and the player's password, and give each NFC card a folder.

**Your own build**, in `firmware/`, with [ESPHome](https://esphome.io) installed:

1. Copy `secrets.example.yaml` to `secrets.yaml` and fill in your Wi-Fi name and password, and a password for the player (its web page and its own network).
2. Optional, for AirPlay from an iPhone: `python3 tools/fetch-airplay-key.py` (see the firmware notes for what that key is).
3. Connect the board by USB and run `esphome run boomlet32.yaml`. The first time, choose the USB port when asked. Later updates can go over Wi-Fi.
4. Open `http://<player address>:8080`, sign in with the name `boomlet` and your password, and give each NFC card a folder.

**Building more than one?** Use the same firmware on each. Every player adds six characters of its own to its name, so they do not clash. For music from Music Assistant, add [the card automation](../home-assistant/cards-automation.yaml) to Home Assistant once: it plays each card on the player it was put in. See [More than one player](../firmware/README.md#more-than-one-player).

The firmware has run on a prototype board without screen, knob, reader or memory card, and not yet on the boomlet32 boards. [firmware/README.md](../firmware/README.md) lists what is untested.

## 10. Close the case

1. **Listen for rattles first.** Shake the case gently: nothing should knock. Then play something with a lot of bass, fairly loud, and touch each cable in turn. If a buzz stops when you touch one, tie or wrap that one better.
2. Stick soft foam, about 2 mm thick, on the lowered step inside the rim and on the tops of the two chamber walls, so each speaker chamber is sealed. The back panel squeezes it to 1 mm.
3. Put the back panel on. The USB-C socket and the switch lever come through their openings, and the two stops on the panel end up behind the keys. Fix it with six M3 x 8 cap screws. The heads sit flush in their recesses.
4. Turn the player onto its back. Put the two cells into the holders through the opening in the bottom, the right way round as marked in each holder. To take a cell out later, lever up one end gently with a finger on the holder, so that the holder is not pulled off its tape.
5. Fit the battery door and screw it down with two M3 x 6 cap screws. Longer ones reach the bottom of their holes before they are tight. **The door must always be screwed on:** the cells must not be reachable by a child without a tool.
6. Push the knob onto the encoder shaft until it stops. It should float about 1.5 mm off the front and click when pressed.
7. Stick the four rubber feet into their recesses underneath.

## 11. First use

- Switch on at the back. Put a card in the top: its folder starts playing.
- Turn the knob for volume. Press it for the menu (sleep timer, information).
- Charge by USB-C.
- If the player stays dead after you fit the cells, plug in USB for a moment. The battery protection chip can start in its off state and is woken by the charger. Expected from how such chips work, not yet seen on this board.
- In Home Assistant the player appears through ESPHome, with a volume limit and a "Playback Allowed" switch.

## What this guide cannot tell you yet

- Whether the drivers fit their pockets, whether their own foam seals well enough, and whether the grilles stay quiet at full volume. The speakers were moved to the front after the first test piece did not fit; the new one has not been tried.
- Whether the nut pockets hold the nuts well enough to tighten the drivers from the front alone.
- Whether the cable tie loops are in the best places, and whether the wires are long enough to connect the main board outside the case.
- Any of the screw lengths. They come from the model and have not been tried.
- Whether double-sided tape keeps the cell holders in place when a cell is taken out.
- Whether the cell holders' leads reach the main board through the notches in the cradle.
- Whether a real reader passes through the opening in the top as it does in the model: it depends on how tall its parts are. The card opening test shows it.
- Whether the card reader reads every card through the cartridge: the mounts are copied from the first player but have not been printed for this one.
- Whether the keys fit as drawn, and whether the cartridge prints without support.
- Anything measured on a finished player: battery life, loudness, how long it takes to start.
