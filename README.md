# boomlet32

A small battery boom box for young children, built around an ESP32-S3. A card pushed into the top starts an album or a story. A knob sets the volume and four big buttons do previous, next, play/pause and stop.

![The case, from the front](docs/images/case-front.png)

![The same view with the case see-through](docs/images/case-seethrough-front.png)

## Status: design in progress, not yet buildable

This repository is being published while the design is still being worked out. You cannot build a working player from it today.

| Part | State on 30 December 2026 |
| --- | --- |
| Case | Modelled in 3D. Not printed yet, apart from test pieces: the cartridge keys hold as intended. The cartridge has mounts for the card reader, copied from the first player and not printed yet; the first speaker test piece did not fit a real driver, so the drivers now go in from the front behind separate grilles, not printed yet; the cell holders have not been tried |
| Circuit | Complete as a parts and connections list for two boards, with automatic checks. Not reviewed by anyone else and not built |
| Main board layout | Placed and routed on two layers (88 x 67 mm), rule check clean, JLCPCB files written. Ordered 30 December 2026, not yet built. Not reviewed by anyone else |
| Control board layout | Placed and routed, rule check clean. The screen's header position was checked with a real module on a 3D-printed copy of the board; the knob and the buttons fit it too. The screen runs from 3.3 V (tried on a real module, 30 December 2026). Ordered 30 December 2026, not yet built |
| Earlier single-board layout | Routed and rule-clean, but superseded and never ordered. Kept for reference |
| Firmware | Written and compiling. It has run on a prototype board without screen, knob, card reader or memory card, not yet on these boards: cards, buttons, knob, screen, music from the microSD card with track name, position and carrying on after power-off, a web page for managing the card, an AirPlay receiver and deep sleep. Parts of it are tested on a computer |
| Build guide | First draft, written from the model and the circuit before anything was built |

An earlier single-speaker player with the same card idea has been built and is in daily use. This design is its successor.

## What it will be

- **Size:** 244 mm wide, 106 mm high, 80 mm deep. Printed pieces: body, two speaker grilles, back panel, card cartridge and its two keys, battery cradle, battery door, button caps and knob.
- **Sound:** two 2 inch, 4 ohm drivers, each in its own sealed chamber, each with its own MAX98357A amplifier fed from a 5 V boost converter (about 3 W a side).
- **Cards:** NFC cards read by a PN532 module behind a slot in the top.
- **Controls:** 2.42 inch OLED, a rotary encoder and four 12 mm buttons on a hand-soldered, all through-hole control board.
- **Processor:** ESP32-S3-WROOM-1-N16R8 on the main board, with a microSD socket for music.
- **Power:** two 18650 cells in parallel, USB-C charging, a fuel gauge, and protection against over-discharge, short circuit and a cell fitted backwards.
- **Music:** from the microSD card with no network, or streamed over Wi-Fi from Music Assistant and Home Assistant.
- **Settings:** a web page served by the player. No phone app.
- **Child safety:** the cells sit behind a door held by screws, so they cannot be reached without a tool.

The reasons behind each choice are in [docs/design.md](docs/design.md).

## The boards

| Main board, parts side | Main board, wiring side |
| --- | --- |
| ![Main board from the side with the assembled parts](docs/images/board-main-parts.png) | ![Main board from the side with the connectors](docs/images/board-main-wiring.png) |
| **Control board, front** | **Control board, back** |
| ![Control board from the front, where the screen, knob and buttons go](docs/images/board-control-front.png) | ![Control board from the back, with the ribbon header](docs/images/board-control-back.png) |

Rendered in KiCad from the board files, not photographs. Parts without a 3D model are missing from the pictures: on the main board the USB-C socket, power switch, screw terminals, boot and reset buttons, fuses, coil, charger and battery gauge; on the control board the knob, buttons and screen.

## What is in the repository

| Path | Contents |
| --- | --- |
| [docs/design.md](docs/design.md) | The design record: decisions, reasons, parts, and what is still unchecked |
| [docs/build-guide.md](docs/build-guide.md) | Draft build guide: what to print and buy, and the order of assembly |
| [hardware/enclosure/](hardware/enclosure/) | The case: SolidCraft model, a STEP export of the whole assembly, STL files of the printed pieces, and the earlier OpenSCAD concept mock-up |
| [hardware/pcb/](hardware/pcb/) | The circuit for the two boards (a Python file that defines and checks every part and connection), the routed main board in KiCad, its JLCPCB files and the scripts that generate them |
| [firmware/](firmware/) | ESPHome firmware: the player, the microSD music component, the AirPlay receiver, bench test configurations and tests that run on a computer |
| [home-assistant/](home-assistant/) | A Home Assistant automation that plays each card on the player it was put in, for one player or several |
| [hardware/pcb-single-board-draft/](hardware/pcb-single-board-draft/) | The superseded single-board design: KiCad board, generator scripts, Gerbers and JLCPCB files. Do not order it |

## Following along or helping

Corrections are welcome, especially to the circuit: open an issue. The list of things not yet measured or tested is at the end of [docs/design.md](docs/design.md).

## Credits

- The two-speaker layout was inspired by the Signalform open-source boombox on MakerWorld. The shape and design here are our own.
- [Sonocotta's Esparagus Media Center](https://github.com/sonocotta/esparagus-media-center) was the reference for ESP32 audio hardware.
- [Yaydio](https://github.com/JakesMD/Yaydio) inspired the card interaction.

## Licence

- Hardware (case models, circuit, board files): CERN Open Hardware Licence Version 2 - Permissive.
- Firmware: GNU General Public License version 3.
- Python files and scripts: MIT.
- Documentation and pictures: Creative Commons Attribution 4.0.

See [LICENSE.md](LICENSE.md).
