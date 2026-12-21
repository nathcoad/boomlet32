# Firmware

ESPHome firmware for boomlet32. Early work: it compiles, but it has not yet been run on hardware.

## What is here

| Path | What it is |
| --- | --- |
| `components/sd_music/` | An ESPHome component that plays folders of music from a microSD card and serves a web page for managing the card |
| `boomlet32-bench.yaml` | A cut-down firmware for trying the component on a bench board: audio, Wi-Fi, the card and the web page. No screen, buttons or card reader |
| `screen-test.yaml` | A bench test for the 2.42 inch screen on its own: four test pictures, no Wi-Fi. It checks whether the screen runs from 3.3 V. The steps are at the top of the file |
| `secrets.example.yaml` | Copy to `secrets.yaml` and fill in your Wi-Fi details. `secrets.yaml` is never committed |

## How the microSD player works

ESPHome already has a media player with a playlist and a source that decodes audio fetched over HTTP. Instead of writing a second decoder for files, the component serves the card's files over HTTP on the device itself and hands the player addresses such as `http://127.0.0.1:8081/sd/Stories/Three%20Pigs/01.mp3`. Decoding, resampling, pause, next and previous are then ESPHome's own.

- The card is mounted as a FAT filesystem at `/sd`. It must be formatted FAT32.
- A folder is one album or story. Its audio files (`.mp3`, `.flac`, `.wav`, `.ogg`, `.opus`) play in name order, with `2` before `10`.
- `cards.txt` in the root of the card maps a card number to a folder, one `number=folder` per line. The web page edits it.
- Two small web servers run. One, on port 8081, answers only requests from the device itself and feeds the player. The other, on port 8080, is the page for people.

## The web page

Open `http://<player address>:8080`. It can:

- browse the card, make folders, delete files and folders;
- upload files into the folder being viewed;
- start a folder playing, and pause, stop, skip and change the volume;
- show the last card scanned and assign it to the folder being viewed.

There is no password yet. Anyone on the same network can use the page.

## Configuration

```yaml
external_components:
  - source:
      type: local
      path: components

sd_music:
  id: sd
  mode: sdmmc        # or spi
  clk_pin: GPIO12
  cmd_pin: GPIO11    # MOSI
  d0_pin: GPIO13     # MISO
  cs_pin: GPIO10
  media_player: local_player   # a speaker_source media player with an audio_http source
```

`sdmmc` uses the same four wires as SPI but talks to the card in its faster native mode with one data line. It needs the socket wired straight to the chip with pull-ups, as on the boomlet32 main board. Breakout boards with a level-shifter chip only pass signals one way and need `spi`.

From a card reader or button, in a lambda:

```yaml
- lambda: |-
    if (!id(sd).play_card(x)) {
      // the card has no folder on the microSD card
    }
```

`id(sd).play_folder("/Stories/Three Pigs")` starts a folder directly.

## Not done yet

- Running it on real hardware. Reading the card, the device fetching from itself, and upload speed are all untested.
- A full boomlet32 firmware with the screen, knob, buttons and card reader.
- The player's own Wi-Fi network for use away from home, and a password for the page.
- Resuming a story where it stopped after the power has been off.
- Showing the track name on the screen.

## Building

Needs ESPHome 2026.8 or newer.

    esphome compile boomlet32-bench.yaml
