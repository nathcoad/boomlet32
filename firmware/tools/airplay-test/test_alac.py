#!/usr/bin/env python3
"""Check the firmware's ALAC decoder against Apple's encoder (macOS only: needs afconvert).

Makes test sounds, encodes them with afconvert, decodes them with components/airplay/alac.cpp
built for this computer, and compares every sample.
"""
import math, os, random, struct, subprocess, sys, tempfile, wave

HERE = os.path.dirname(os.path.abspath(__file__))


def make_wav(path, kind, channels, seconds=4, rate=44100):
    rnd = random.Random(kind)
    frames = bytearray()
    for i in range(seconds * rate):
        t = i / rate
        for ch in range(channels):
            if kind == "silence":
                v = 0
            elif kind == "tone":
                v = 12000 * math.sin(2 * math.pi * (440 + 220 * ch) * t)
            elif kind == "noise":
                v = rnd.randint(-32768, 32767)
            elif kind == "music":  # tones that come and go, some noise, a silent stretch, full-scale peaks
                env = 0.5 + 0.5 * math.sin(2 * math.pi * 0.7 * t + ch)
                v = env * (9000 * math.sin(2 * math.pi * 196 * t) + 5000 * math.sin(2 * math.pi * 1318 * t + ch))
                v += rnd.gauss(0, 300)
                if 1.5 < t < 2.0:
                    v = 0
                if 3.0 < t < 3.05:
                    v = 32767 if (i // 20) % 2 else -32768
            else:  # quiet: a few counts either side of zero
                v = rnd.randint(-3, 3)
            frames += struct.pack("<h", max(-32768, min(32767, int(v))))
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return bytes(frames)


def read_caf(path):
    data = open(path, "rb").read()
    assert data[:4] == b"caff"
    pos, chunks = 8, {}
    while pos + 12 <= len(data):
        kind, size = data[pos:pos + 4], struct.unpack(">q", data[pos + 4:pos + 12])[0]
        if size < 0:
            size = len(data) - pos - 12
        chunks[kind] = data[pos + 12:pos + 12 + size]
        pos += 12 + size
    cookie = chunks[b"kuki"]
    if cookie[4:8] == b"frma":   # old-style wrapping
        cookie = cookie[24:]
    frame_length, _, bits, pb, mb, kb, channels = struct.unpack(">IBBBBBB", cookie[:10])
    pakt = chunks[b"pakt"]
    count, valid = struct.unpack(">qq", pakt[:16])
    sizes, p = [], 24
    for _ in range(count):
        n = 0
        while True:
            b = pakt[p]; p += 1
            n = (n << 7) | (b & 0x7F)
            if not b & 0x80:
                break
        sizes.append(n)
    audio, off, packets = chunks[b"data"][4:], 0, []
    for n in sizes:
        packets.append(audio[off:off + n]); off += n
    return (frame_length, bits, pb, mb, kb, channels), packets, valid


def main():
    work = tempfile.mkdtemp(prefix="alac-test-")
    exe = os.path.join(work, "alac_main")
    subprocess.check_call(["c++", "-std=c++17", "-O1", "-Wall", "-fsanitize=address,undefined", "-o", exe,
                           os.path.join(HERE, "alac_main.cpp"), os.path.join(HERE, "../../components/airplay/alac.cpp")])
    failed = 0
    # afconvert makes 4096-sample packets and AirPlay sends 352; the decoder treats both alike.
    for kind in ("silence", "tone", "noise", "music", "quiet"):
        for channels in (2, 1):
            wav, caf = os.path.join(work, "t.wav"), os.path.join(work, "t.caf")
            original = make_wav(wav, kind, channels)
            subprocess.check_call(["afconvert", "-f", "caff", "-d", "alac", wav, caf], stdout=subprocess.DEVNULL)
            params, packets, valid = read_caf(caf)
            packed = os.path.join(work, "t.bin")
            with open(packed, "wb") as f:
                f.write(struct.pack("<6I", *params))
                for pkt in packets:
                    f.write(struct.pack("<I", len(pkt)) + pkt)
            out = os.path.join(work, "t.pcm")
            rc = subprocess.call([exe, packed, out])
            decoded = open(out, "rb").read()[:valid * channels * 2] if rc == 0 else b""
            ok = rc == 0 and decoded == original
            failed += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {kind:8s} {channels} ch, {params[0]} per packet, {len(packets)} packets")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
