#!/usr/bin/env python3
"""Check the arithmetic the microSD player uses for track position and resume.

Builds tools/sd-music-test/track_logic_main.cpp against components/sd_music/track_logic.h for this
computer and runs it. It checks, against a pretend player whose true position is known:
  - how far a track has played, from what the audio server has handed over;
  - where a track carries on after a break (5 s back, or from the start);
  - finding a real MP3 frame to start on inside a file, and skipping the tag at its start;
  - turning a file name into a title;
  - the web page's password check;
  - the table that keeps each card's place.

If ffmpeg or lame is installed, a real MP3 file is also made and the frame search is tried at
many starting places in it. Give a file of your own as the first argument to use that instead.

This proves the arithmetic, not the player: whether ESPHome's decoder plays cleanly from the
middle of a file is only known once it runs on the board.
"""
import math, os, shutil, struct, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../../components/sd_music")
BOOMLET = os.path.join(HERE, "../../components/boomlet")
ACCESS = os.path.join(HERE, "../../components/access")


def make_mp3(folder):
    """A 40 s MP3 of two sweeping tones, or None if there is no encoder on this computer."""
    wav = os.path.join(folder, "tone.wav")
    with wave.open(wav, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(44100)
        frames = bytearray()
        for i in range(44100 * 40):
            t = i / 44100
            left = int(9000 * math.sin(2 * math.pi * (220 + 10 * t) * t))
            right = int(7000 * math.sin(2 * math.pi * (330 + 7 * t) * t))
            frames += struct.pack("<hh", left, right)
        out.writeframes(bytes(frames))
    mp3 = os.path.join(folder, "tone.mp3")
    if shutil.which("ffmpeg"):
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-b:a", "128k",
               "-metadata", "title=Test tone", mp3]
    elif shutil.which("lame"):
        cmd = ["lame", "--quiet", "-b", "128", "--tt", "Test tone", wav, mp3]
    else:
        return None
    subprocess.run(cmd, check=True)
    return mp3


def main():
    with tempfile.TemporaryDirectory() as folder:
        binary = os.path.join(folder, "track_logic_main")
        subprocess.run(
            ["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", SRC, "-I", BOOMLET, "-I", ACCESS,
             os.path.join(HERE, "track_logic_main.cpp"), "-o", binary],
            check=True,
        )
        args = [binary]
        if len(sys.argv) > 1:
            args.append(sys.argv[1])
        else:
            mp3 = make_mp3(folder)
            if mp3:
                args.append(mp3)
            else:
                print("no ffmpeg or lame here: the real-file check is left out")
        return subprocess.run(args).returncode


if __name__ == "__main__":
    sys.exit(main())
