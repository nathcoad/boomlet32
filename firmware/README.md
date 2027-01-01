# Firmware

ESPHome firmware for boomlet32. Early work: it has run on a prototype board with no screen, knob, card reader or memory card (Wi-Fi, Home Assistant, Music Assistant, the web page and AirPlay from an iPhone), and on nothing else yet.

ESPHome does the hardware, Wi-Fi, updates, Home Assistant and Music Assistant. What the player does with cards, buttons, the knob and the screen is our own C++ in `components/boomlet`, so the YAML file is only wiring.

## What is here

| Path | What it is |
| --- | --- |
| `boomlet32-base.yaml` | The player firmware for the boomlet32 boards, without Wi-Fi details or passwords: every pin, and one line per button or card event handing it to the `boomlet` component. Not built by itself |
| `boomlet32.yaml` | The base plus your own Wi-Fi details and password from `secrets.yaml`: for a player you build the firmware for yourself |
| `boomlet32-release.yaml` | The base with nothing personal in it: the ready-made firmware, set up on the player itself. See "Ready-made firmware" |
| `boomlet32-prototype.yaml` | `boomlet32.yaml` for a board that is not a boomlet32, for trying the firmware before the boards exist |
| `components/access/` | The player's own password: made at first start, stored on the player, shown on its screen, changeable from the web page |
| `tools/fetch-airplay-key.py` | Downloads the key iPhones need for AirPlay. See "Playing from a phone" |
| `components/boomlet/` | The player's behaviour: cards, buttons, knob, menu, screen, where music comes from |
| `components/airplay/` | An AirPlay 1 receiver, so a phone can play through the player. Includes its own Apple Lossless decoder |
| `tools/airplay-test/` | Tests for the AirPlay receiver that run on a computer |
| `components/usb_audio/` | The player as a USB speaker for a computer or phone |
| `components/sd_music/` | An ESPHome component that plays folders of music from a microSD card and serves a web page for managing the card |
| `tools/sd-music-test/` | Tests for the track position and for carrying on inside an MP3 file, that run on a computer |
| `boomlet32-bench.yaml` | A cut-down firmware for trying the component on a bench board: audio, Wi-Fi, the card and the web page. No screen, buttons or card reader |
| `screen-test.yaml` | A bench test for the 2.42 inch screen on its own: four test pictures, no Wi-Fi. It checks whether the screen runs from 3.3 V. The steps are at the top of the file |
| `secrets.example.yaml` | Copy to `secrets.yaml` and fill in your Wi-Fi details and a password. `secrets.yaml` is never committed. Not needed for the ready-made firmware |

## How the microSD player works

ESPHome already has a media player with a playlist and a source that decodes audio fetched over HTTP. Instead of writing a second decoder for files, the component serves the card's files over HTTP on the device itself and hands the player addresses such as `http://127.0.0.1:8081/sd/Stories/Three%20Pigs/01.mp3`. Decoding, resampling, pause, next and previous are then ESPHome's own.

- The card is mounted as a FAT filesystem at `/sd`. It must be formatted FAT32.
- A folder is one album or story. Its audio files (`.mp3`, `.flac`, `.wav`, `.opus`, and `.ogg` files that hold Opus) play in name order, with `2` before `10`. Ogg Vorbis is not supported: ESPHome has no switch for that decoder.
- ESPHome builds in only the decoders listed under `audio:` `codecs:` in the YAML file. Without that list the firmware decodes FLAC alone.
- `cards.txt` in the root of the card maps a card number to a folder, one `number=folder` per line. The web page edits it.
- Two small web servers run. One, on port 8081, answers only requests from the device itself and feeds the player. The other, on port 8080, is the page for people.

### Track name, position and carrying on

ESPHome's player does not say which file it is on or how far in. The audio server does know, because the player asks it for each file as that file's turn comes, so the component keeps track there.

- **Track name.** The file name without its extension, underscores and track number: `01 - The Wolf.mp3` shows as "The Wolf". A number stays if it may be part of the name, as in `3 Little Pigs.mp3`. Tags inside the file are not read. A name too long for the screen moves along.
- **Screen.** Folder name above, track name in the middle, then the track number and time, such as `3/12  1:05`, and a bar along the bottom.
- **Time** is counted while the player is playing. **The bar** is how far through the file the decoder has got. The player reads ahead (200 kB here), so the component takes that off what has been read from the card; after the last byte has been read it lets the bar run on at the rate the track played at so far. For a file with a steady bit rate this is right to within a second. For a variable bit rate the bar is a little out, and a file smaller than the read-ahead only has a guessed rate.
- **Previous and next** within a folder are done by the component, which knows the whole folder. Previous goes to the start of the track if it is more than 5 seconds in, and to the track before otherwise. Next on the last track does nothing.
- **Carrying on, per card.** While a card's folder plays, its place is noted every 20 seconds, and written to flash at once when the music is paused (which is also what taking the card out does, and what always comes before sleep). A card put in again carries on in the same track, 5 seconds before where it stopped, whether or not other cards were played or the power was off in between. So two half-heard stories can be swapped back and forth. After a sudden power cut the place can be up to about 80 seconds old, because ESPHome writes notes to flash once a minute.
- The places of the last eight cards are kept; a ninth takes the slot of the card used longest ago. Stop, or the folder playing to its end, clears that card's place, so it starts from the beginning next time. A folder started from the web page has no card and no place is noted.
- Only MP3 can be picked up part-way through a file. The server skips the tag at the start of the file and begins at the first place where two MP3 frames follow each other, so the decoder starts on real sound. FLAC, WAV and Opus carry on from the start of the track they were in.
- If the files in the folder have changed (the track is not the same size as it was), the folder starts from its first track.

Checked on a computer, not on the board:

    python3 tools/sd-music-test/test_track_logic.py   # position, resume point, frame search, titles
    python3 tools/sd-music-test/test_mp3_resume.py    # ESPHome's MP3 decoder started in the middle of a file

The first runs the arithmetic against a pretend player whose true position is known, and tries the frame search at 80 places in a real MP3 file. It also checks the web page's password comparison and the table of places per card. The second builds the MP3 decoder the firmware uses for this computer and starts it at eight places in each of three files (steady bit rate with a tag, variable bit rate, low-rate mono), choosing the starting byte as the firmware does. From half a second in, every sample must equal the one a decode of the whole file gives; it does, with no decode errors. Both need ffmpeg or lame to make the test files, and the second needs `esphome compile boomlet32.yaml` to have been run once, which downloads the decoder.

Not checked: the whole chain on the board (the player asking for the file, the screen, the note in flash surviving a power cut), and how close the bar is on real music.

## What the player does

Where music comes from is decided per card:

- A card that has a folder in `cards.txt` plays that folder from the microSD card. This needs no network.
- Any other card is passed to Home Assistant, whose automation asks Music Assistant for its music. If the network is not up yet the card waits for it (30 seconds after it goes in); after that a press of play tries again.
- Taking the card out pauses. The same card put back carries on where it stopped. A different card starts its own music: from where that card last stopped if its music is on the microSD card, from the beginning otherwise. Pressing stop makes the card start from the beginning next time.

Controls:

| Control | Does |
| --- | --- |
| Play | Play or pause; starts the card that is in if nothing is playing |
| Stop | Stop |
| Previous, next | Skip a track, at most one every 0.3 s. For music from the microSD card, previous first goes back to the start of the track |
| Knob, turned | Volume, up to the limit set in Home Assistant |
| Knob, pressed | Opens the menu; turn to choose, press to select. It closes after 15 s, or with any button |
| Push on the card | Next track, or starts a card that was waiting |

The menu has a sleep timer (off, 15, 30, 45 or 60 minutes; the music pauses when it runs out), "USB speaker" (see below), an information page (battery, address, whether the music server and the memory card are there) and a way back.

Two settings appear in Home Assistant: a volume limit, and "Playback Allowed", which keeps the player quiet while it is off.

The amplifiers and their 5 V supply are switched on when sound starts and off after 30 seconds of silence. The screen turns off after two minutes without activity.

Carried over from the first player and kept on purpose:

- A card counts as taken out only when the reader has not seen it for 1.5 seconds, so one missed read neither stops the music nor scans the card again.
- Play and pause are decided from what this player is doing, not from what the server last said.
- A card that Home Assistant has no music for does not count as started, so putting it in again reports it again.

## More than one player

The same firmware can go on every player. Each one adds the last six characters of its own Wi-Fi address to its names, so two players never clash:

| Where | Looks like |
| --- | --- |
| On the network, and the player's own Wi-Fi | `boomlet32-a1b2c3` |
| Home Assistant, Music Assistant and AirPlay | `boomlet32 a1b2c3` |

The second Info page on the player shows its name, which tells you which one you are holding. To give a player a friendlier name, rename it in Home Assistant and in Music Assistant. AirPlay keeps the name from the firmware.

**Cards play on the player they were put in.** Home Assistant is told which player scanned the card, and has to find the same player among Music Assistant's. The two have no number in common in Home Assistant, but Music Assistant passes on the player's own name as its model, and the end of that name matches the Wi-Fi address Home Assistant has for the device. Renaming does not change either. [`home-assistant/cards-automation.yaml`](../home-assistant/cards-automation.yaml) is a ready automation that does this for any number of players. Cards with a folder on the microSD card need none of it: they always play on the player they are in.

If a player was in Home Assistant before it had this firmware, reload the Music Assistant integration once: Home Assistant only reads the model when it loads.

Checked on 31 December 2026: the lookup, against a running Home Assistant with another make of ESPHome player whose name also ends in its address; and, in Music Assistant's source, that the model comes from the player's name, over Sendspin and AirPlay alike. Not tried yet: a card in each of two boomlet32 players.

## Playing from a phone (AirPlay)

The player announces itself as an AirPlay speaker under its own name. Choose it on an iPhone, iPad or Mac and the sound comes out of the player; the screen shows the title, artist and album the phone sends.

- It is AirPlay 1: one phone to this one speaker. It does not play in step with other AirPlay speakers, and the sound is about a second behind the phone, so it suits music and not video.
- The phone's volume slider sets the player's volume, up to the volume limit.
- Play/pause and stop on the player end the phone's session: the phone sees the speaker go away and stops. A receiver of this kind cannot tell the phone to pause or skip, so previous and next do nothing.
- A card put in while a phone is playing takes over.
- The phone and the player must be on the same network. Away from home the player starts its own (see below).

**An iPhone needs a key that this project does not include.** Tried on 22 December 2026 with an iPhone on a prototype board: with unencrypted audio only, the phone lists the speaker, asks what it can do three times, and gives up with "Unable to Connect". With the RSA key of the original AirPort Express, the phone connects and plays.

That key was extracted from Apple's hardware in 2011 and has been published ever since in the source of open-source receivers. It is not in this repository. To use it:

    python3 tools/fetch-airplay-key.py

This downloads the copy in shairport-sync, checks it is the expected key, and writes `airplay-key.pem` next to the YAML files, where git ignores it. The firmware uses the file if it is there the next time it is built, and the build says which it did. Whether to use the key, and whether to pass on firmware that contains it, is your decision. The ready-made firmware published with this project is built with it. A key file somewhere else can be named with `rsa_key_file:` under the `airplay` media source.

Without the key the firmware builds and runs the same, and senders that accept unencrypted audio can still play.

Seen working with that key: the connection, the stream starting, volume and track details arriving. Playing from a Mac was listened to through a speaker on 1 January 2027 and works. Not yet tried with the phone or Mac and the player on the same subnet (they were on two routed ones).

Each request from a phone and the answer to it is written to the log at debug level, tagged `airplay`, without key material.

How it was checked without hardware:

    python3 tools/airplay-test/test_alac.py    # the decoder against Apple's own encoder (macOS)
    python3 tools/airplay-test/test_raop.py    # the receiver against a pretend phone

The first encodes test sounds with macOS's `afconvert` and requires the decoder to give back every sample. The second runs the receiver on the computer and sends it a session with packets out of order, one held back until asked for, and one never sent.

## Playing over USB

Choose "USB speaker" in the menu, then plug the player into a computer or phone. It appears there as a sound output called after the player, 48 kHz stereo, and plays what is sent to it.

- **The USB socket changes jobs.** The ESP32-S3 has one socket for two things: its built-in serial port, used for flashing and logs, and USB devices made in software, such as this one. Until "USB speaker" is chosen the socket is the serial port as usual. From then until the player is restarted it is a USB speaker only; updates over Wi-Fi still work.
- **Charging stops while it is on.** A phone cannot supply the 1 A the charger takes, so the firmware switches charging off (GPIO41) when the USB speaker is switched on. The player then runs from the cable, and charges again after a restart.
- The computer's volume slider and mute set the player's volume, up to the volume limit. When the player is plugged in, the slider starts at the volume the player already has. Moved while nothing is playing, it takes effect when sound starts.
- Play/pause and stop on the player mute and unmute: a USB speaker cannot tell the computer to pause. Previous and next do nothing.
- A card put in takes over. The computer's sound is then set aside until it stops sending for a moment, or until "USB speaker" is chosen in the menu again.
- `apple_hosts: true` (the default) builds it for Macs, and by assumption iPhones and iPads. Windows, Linux and Android want `apple_hosts: false`. This is a setting of the USB library that is fixed when the firmware is built.

**Tried with a Mac only** (22 December 2026 and 1 January 2027, prototype board, switched on from the start instead of from the menu). The Mac lists it under the player's name and sends sound at the right speed (48,002 samples a second measured), the sound of a video was right by ear, and the volume slider works. It has not been tried from a phone, or switched on from the menu, or with `apple_hosts: false`. On a Mac the same name may be listed twice: the one with the AirPlay symbol is the player over Wi-Fi. It uses Espressif's `usb_device_uac` component, which ESPHome downloads when compiling.

## Away from home

If the home network is not found within 30 seconds of starting, the player starts its own Wi-Fi network, named after the player. Its password is the player's password: `web_password` from `secrets.yaml` in your own build, or the one shown on the player's second Info page with the ready-made firmware. Join it with a phone and the player is there as an AirPlay speaker, and the web page is at `http://192.168.4.1:8080`. Cards with a folder on the microSD card work with no network at all.

Untested. One known risk: while its own network is up, ESPHome keeps looking for the home network, and those searches may interrupt the sound.

## Ready-made firmware

`boomlet32-release.yaml` builds firmware that can be handed to anyone: it holds no Wi-Fi details and no password. Everything personal is set on the player.

**First start.** The player has no Wi-Fi details, so it opens its own network, called `boomlet32-` and six characters that differ for each player. It also makes itself a password. On the player: knob, Info, turn the knob once; the second Info page shows the password and the network's name. Join that network from a phone with that password. A page should open by itself and ask for your home Wi-Fi; if it does not, open `http://192.168.4.1`. The player stores the details and joins your network.

**The password** is for the web page on port 8080 (name `boomlet`) and for the player's own network. It is 49 bits of randomness written as `xxxxx-xxxxx`, and you need the player in your hands to read it. It can be changed on the web page.

**Home Assistant** finds the player by itself and adds it without a key. Anyone on your network could do the same; build your own firmware with an `api:` `encryption:` key if that matters to you.

**Updates** go through the web page: "Update the firmware" and a `firmware.ota.bin` file. ESPHome's own update over Wi-Fi, which `esphome upload` uses, is left out of this firmware, because it would let anyone on the network replace the firmware without the password. One other way in remains: the page that asks for the home Wi-Fi (ESPHome's, on port 80) can also take a firmware file. It only runs while the player's own network is up, and joining that network takes the player's password.

A new firmware is on trial for about its first minute. If the player does not get through that minute (it crashes or cannot start), the next restart goes back to the firmware it had before.

**Factory reset.** Switch the player off. Hold the knob in, switch it on, and keep holding for ten seconds; the screen counts down from the third second. The player forgets its Wi-Fi details, its password (it makes a new one), each card's place and its settings, and starts as new. The memory card is not touched. Letting go before the end cancels it. Waking the player from sleep with the knob does not count as switching on.

**Flashing it** the first time needs a USB cable and `firmware.factory.bin`, written at address 0 with any ESP32 flashing tool, for example `esptool.py write_flash 0x0 firmware.factory.bin` or the web page at `https://web.esphome.io`.

## Sleep

After ten minutes with nothing playing, nothing touched and no USB power, the player goes into deep sleep: the processor stops, and the screen, card reader, memory card and amplifiers lose power. Any button or a press of the knob wakes it. Putting a card in does not: the reader is off. It then starts as from power-on, which takes a few seconds, and the press that woke it does nothing else. With a card in the slot it starts that card.

On USB power it does not sleep, so it stays reachable for updates and uploads. An upload on battery that takes longer than ten minutes with no button pressed would be cut off by sleep; do long uploads on USB power.

## The web page

Open `http://<player address>:8080`. It can:

- browse the card, make folders, delete files and folders;
- upload files into the folder being viewed;
- start a folder playing, and pause, stop, skip and change the volume;
- show the last card scanned and assign it to the folder being viewed.

The page asks for a name and password, in the browser's own box. The name is `boomlet` (or `web_username`). The password is the player's password: `web_password` from `secrets.yaml` in your own build, or the one the player made for itself with the ready-made firmware. A wrong password is answered after a one-second wait. Used by itself without either (`sd_music` with no `web_password` and no `access`), the page is open to anyone on the same network, and the log says so at every start.

Under "Player" the page shows the firmware version and has two buttons:

- **Change the password**, if the player made its own. The new one applies to the page at once and to the player's own network from the next restart.
- **Update the firmware**: choose a `firmware.ota.bin` file. It is written to the spare half of the flash and checked; only then does the player restart into it. A wrong, damaged or cut-off file changes nothing. Tried on the prototype board on 22 December 2026: an update, and refusals of a wrong password, a file of random bytes, a file with one byte changed and an upload cut off part way. A second update within a minute of the first is refused until the first has passed its trial.

The password protects against other people on the network changing the card. It does not hide anything: the page is plain HTTP, so the password and the music travel unencrypted, as on any device of this kind without a certificate.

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
  player_buffer_size: 200000   # that audio_http source's buffer_size; used to work out the track position
  web_password: !secret web_password   # or access: <id of an access component>; with neither the page is open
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
- Running it on a real boomlet32. On the prototype board only what needs no screen, knob, reader or card has been tried.
- Two players on one network, each with a card in.
- The ready-made firmware's first start (own network, the page that asks for the home Wi-Fi), the password page on the screen, changing the password, and the factory reset. All compile; none has run.
- Faster card reads while a card is in doubt: the first player changed the reader's interval on the fly; this one reads every half second.
- Anything measured: sleep current, battery life, how long a start from sleep takes.
- The battery gauge is a MAX17048 read through ESPHome's MAX17043 driver. The charge reading should be right; this is not confirmed.
- The USB speaker from a phone and by ear, and play, pause and skip sent back to the computer.
- Previous and next sent from Home Assistant to the player entity use the player's own list, which holds only the tracks still to come. The buttons and the web page go through the component and see the whole folder.

## Building

Needs ESPHome 2026.8 or newer.

    esphome compile boomlet32.yaml
    esphome compile boomlet32-release.yaml
    esphome compile boomlet32-bench.yaml

To update over Wi-Fi, `esphome run boomlet32.yaml` looks for players on the network and asks which one. If it finds none, which happens when the computer is on another subnet, give the address: `esphome run boomlet32.yaml --device <player address>`.

## Licence

The firmware is under the GNU General Public License version 3, the same as the ESPHome C++ code it is built with. The Python files are under MIT. See [LICENSE.md](../LICENSE.md).
