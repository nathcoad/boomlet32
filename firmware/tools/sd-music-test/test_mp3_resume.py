#!/usr/bin/env python3
"""Check that an MP3 track can be picked up part-way through, with the decoder the firmware uses.

The firmware carries on a story by starting its MP3 file at a byte in the middle. This builds
ESPHome's MP3 decoder (microMP3) for this computer and, for several starting places in a file:
  - picks the starting byte exactly as the firmware's audio server does;
  - decodes from there to the end;
  - requires every sample from half a second in to be the one a decode of the whole file gives,
    at most two decode errors at the start, and no burst louder than the music itself.

Three files are tried: a steady bit rate with a tag at the start, a variable bit rate, and a low
rate mono file such as a story might be.

Needs ffmpeg or lame to make the files, and the decoder's source, which ESPHome downloads the
first time `esphome compile boomlet32.yaml` is run (into .esphome/build). Without either, the
test says so and is left out.

This proves the decoder and the choice of starting byte. It does not prove the player end to end
on the board.
"""
import glob, math, os, shutil, struct, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../../components/sd_music")
FOUND = glob.glob(os.path.join(HERE, "../../.esphome/build/*/managed_components/esphome__micro-mp3"))


def make_wav(path, channels, rate, seconds):
    with wave.open(path, "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        frames = bytearray()
        for i in range(rate * seconds):
            t = i / rate
            # sweeping tones with a slow beat, so no two seconds are alike
            a = int(9000 * math.sin(2 * math.pi * (220 + 9 * t) * t) * (0.6 + 0.4 * math.sin(t * 1.7)))
            b = int(7000 * math.sin(2 * math.pi * (330 + 5 * t) * t) * (0.6 + 0.4 * math.cos(t * 1.1)))
            frames += struct.pack("<h", a) if channels == 1 else struct.pack("<hh", a, b)
        out.writeframes(bytes(frames))


def encode(wav, mp3, kind):
    """kind: 'cbr' 128 kbit/s with a tag, 'vbr', or 'low' 48 kbit/s."""
    if shutil.which("lame"):
        args = {"cbr": ["-b", "128", "--tt", "Test tone", "--ta", "Nobody", "--add-id3v2"],
                "vbr": ["-V", "4"],
                "low": ["-b", "48"]}[kind]
        cmd = ["lame", "--quiet"] + args + [wav, mp3]
    else:
        args = {"cbr": ["-b:a", "128k", "-metadata", "title=Test tone", "-id3v2_version", "3"],
                "vbr": ["-q:a", "4"],
                "low": ["-b:a", "48k"]}[kind]
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", wav] + args + [mp3]
    subprocess.run(cmd, check=True)


def main():
    if not FOUND:
        print("the MP3 decoder's source is not here yet: run `esphome compile boomlet32.yaml` once. Test left out")
        return 0
    if not (shutil.which("lame") or shutil.which("ffmpeg")):
        print("no ffmpeg or lame on this computer: test left out")
        return 0
    lib = FOUND[0]
    with tempfile.TemporaryDirectory() as folder:
        binary = os.path.join(folder, "mp3_resume_main")
        sources = [os.path.join(HERE, "mp3_resume_main.cpp"), os.path.join(lib, "src/mp3_decoder.cpp")]
        sources += glob.glob(os.path.join(lib, "src/opencore-mp3dec/*.cpp"))
        subprocess.run(
            ["c++", "-std=c++17", "-O2", "-w", "-I", SRC, "-I", os.path.join(lib, "include"),
             "-I", os.path.join(lib, "src"), "-I", os.path.join(lib, "src/opencore-mp3dec")]
            + sources + ["-o", binary],
            check=True,
        )
        worst = 0
        for kind, channels, rate in (("cbr", 2, 44100), ("vbr", 2, 44100), ("low", 1, 22050)):
            wav = os.path.join(folder, kind + ".wav")
            mp3 = os.path.join(folder, kind + ".mp3")
            make_wav(wav, channels, rate, 40)
            encode(wav, mp3, kind)
            print(kind)
            worst = max(worst, subprocess.run([binary, mp3]).returncode)
        return worst


if __name__ == "__main__":
    sys.exit(main())
