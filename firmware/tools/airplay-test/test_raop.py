#!/usr/bin/env python3
"""Check the firmware's AirPlay receiver with a pretend phone.

Builds components/airplay for this computer, then plays the part of an AirPlay 1 sender: the RTSP
conversation, then audio packets by UDP. Some packets are sent out of order, one is held back until
the receiver asks for it again, and one is never sent. The receiver's output must be the audio that
was sent, with one packet of silence where the lost one was.

This proves the receiver against this script's idea of the protocol, not against a real phone.
"""
import math, os, random, socket, struct, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../../components/airplay")
FRAMES = 352


def packet_audio(index):
    """352 stereo samples for packet number index, as 16-bit little-endian bytes."""
    rnd = random.Random(index)
    out = bytearray()
    for i in range(FRAMES):
        t = (index * FRAMES + i) / 44100
        left = int(9000 * math.sin(2 * math.pi * 330 * t)) + rnd.randint(-50, 50)
        right = int(7000 * math.sin(2 * math.pi * 494 * t)) + rnd.randint(-50, 50)
        out += struct.pack("<hh", left, right)
    return bytes(out)


def alac_uncompressed(pcm):
    """One ALAC packet holding the samples as they are (the format allows that)."""
    bits = "001" + "0" * 4 + "0" * 12 + "0" + "00" + "1"
    for (sample,) in struct.iter_unpack("<h", pcm):
        bits += format(sample & 0xFFFF, "016b")
    bits += "111"
    bits += "0" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big")


class Sender:
    def __init__(self, port):
        self.tcp = socket.create_connection(("127.0.0.1", port))
        self.cseq = 0
        self.control = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.control.bind(("127.0.0.1", 0))
        self.timing = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.timing.bind(("127.0.0.1", 0))
        self.audio = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sent = {}          # seq -> RTP packet
        self.never = set()      # seqs that are never sent, even when asked for
        self.resend_requests = 0
        self.timing_requests = 0
        self.running = True
        threading.Thread(target=self.serve_control, daemon=True).start()
        threading.Thread(target=self.serve_timing, daemon=True).start()

    def request(self, method, headers=None, body=b"", uri="rtsp://127.0.0.1/1"):
        self.cseq += 1
        head = f"{method} {uri} RTSP/1.0\r\nCSeq: {self.cseq}\r\n"
        for k, v in (headers or {}).items():
            head += f"{k}: {v}\r\n"
        if body:
            head += f"Content-Length: {len(body)}\r\n"
        self.tcp.sendall(head.encode() + b"\r\n" + body)
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = self.tcp.recv(4096)
            if not chunk:
                raise RuntimeError(f"{method}: connection closed")
            data += chunk
        head, _, rest = data.partition(b"\r\n\r\n")
        lines = head.decode().split("\r\n")
        fields = {l.split(":", 1)[0].lower(): l.split(":", 1)[1].strip() for l in lines[1:] if ":" in l}
        length = int(fields.get("content-length", 0))
        while len(rest) < length:
            rest += self.tcp.recv(4096)
        assert fields.get("cseq") == str(self.cseq), f"{method}: CSeq {fields.get('cseq')}"
        return lines[0], fields, rest

    def serve_control(self):
        self.control.settimeout(0.2)
        while self.running:
            try:
                data, addr = self.control.recvfrom(64)
            except socket.timeout:
                continue
            if len(data) == 8 and data[1] == 0xD5:
                first, count = struct.unpack(">HH", data[4:8])
                self.resend_requests += 1
                for seq in range(first, first + count):
                    seq &= 0xFFFF
                    if seq in self.sent and seq not in self.never:
                        self.control.sendto(b"\x80\xD6" + struct.pack(">H", seq) + self.sent[seq], self.receiver_control)

    def serve_timing(self):
        self.timing.settimeout(0.2)
        while self.running:
            try:
                data, addr = self.timing.recvfrom(64)
            except socket.timeout:
                continue
            if len(data) == 32 and data[1] == 0xD2:
                self.timing_requests += 1

    def rtp(self, seq, index):
        packet = struct.pack(">BBHII", 0x80, 0x60, seq, index * FRAMES, 0x1234) + alac_uncompressed(packet_audio(index))
        self.sent[seq] = packet
        return packet

    def send(self, seq):
        self.audio.sendto(self.sent[seq], self.receiver_audio)


def main():
    work = tempfile.mkdtemp(prefix="raop-test-")
    exe = os.path.join(work, "raop_main")
    subprocess.check_call(["c++", "-std=c++17", "-O1", "-Wall", "-Wextra", "-fsanitize=address,undefined", "-o", exe,
                           os.path.join(HERE, "raop_main.cpp"), os.path.join(SRC, "raop.cpp"), os.path.join(SRC, "alac.cpp")])
    port = 15000 + os.getpid() % 2000
    out = os.path.join(work, "out.pcm")
    receiver = subprocess.Popen([exe, str(port), out], stdout=subprocess.PIPE, text=True)
    assert receiver.stdout.readline().strip() == "listening"
    problems = []

    s = Sender(port)
    status, fields, _ = s.request("OPTIONS", uri="*")
    assert status.endswith("200 OK") and "ANNOUNCE" in fields["public"], status

    # a second connection that only asks OPTIONS must not disturb anything (phones do this)
    probe = Sender(port)
    assert probe.request("OPTIONS", uri="*")[0].endswith("200 OK")

    sdp = ("v=0\r\no=iTunes 1 0 IN IP4 127.0.0.1\r\ns=iTunes\r\nc=IN IP4 127.0.0.1\r\nt=0 0\r\n"
           "m=audio 0 RTP/AVP 96\r\na=rtpmap:96 AppleLossless\r\n"
           "a=fmtp:96 352 0 16 40 10 14 2 255 0 0 44100\r\n").encode()
    assert s.request("ANNOUNCE", {"Content-Type": "application/sdp"}, sdp)[0].endswith("200 OK")
    status, fields, _ = s.request("SETUP", {"Transport": "RTP/AVP/UDP;unicast;interleaved=0-1;mode=record;"
                                            f"control_port={s.control.getsockname()[1]};timing_port={s.timing.getsockname()[1]}"})
    assert status.endswith("200 OK"), status
    ports = dict(p.split("=") for p in fields["transport"].split(";") if "=" in p)
    s.receiver_audio = ("127.0.0.1", int(ports["server_port"]))
    s.receiver_control = ("127.0.0.1", int(ports["control_port"]))
    first_seq = 65400   # so the sequence number wraps round to 0 during the test
    assert s.request("RECORD", {"Range": "npt=0-", "RTP-Info": f"seq={first_seq};rtptime=0"})[0].endswith("200 OK")
    assert s.request("SET_PARAMETER", {"Content-Type": "text/parameters"}, b"volume: -15.000000\r\n")[0].endswith("200 OK")

    def item(tag, text):
        return tag + struct.pack(">I", len(text)) + text
    dmap = item(b"mlit", item(b"minm", "Test Song".encode()) + item(b"asar", b"The Testers") + item(b"asal", b"Bench"))
    assert s.request("SET_PARAMETER", {"Content-Type": "application/x-dmap-tagged"}, dmap)[0].endswith("200 OK")
    assert s.request("SET_PARAMETER", {"Content-Type": "text/parameters"},
                     f"progress: 0/44100/{44100 * 200}\r\n".encode())[0].endswith("200 OK")
    # cover art: far too big to keep; must be answered and skipped without upsetting what follows
    assert s.request("SET_PARAMETER", {"Content-Type": "image/jpeg"}, bytes(200000))[0].endswith("200 OK")
    status, _, body = s.request("GET_PARAMETER", {"Content-Type": "text/parameters"}, b"volume\r\n")
    assert status.endswith("200 OK") and body.startswith(b"volume:"), body

    # --- first stretch: 400 packets, with trouble
    total = 400
    held_back, lost, swapped = 150, 220, 300
    expected = bytearray()
    for i in range(total):
        s.rtp((first_seq + i) & 0xFFFF, i)
    s.never.add((first_seq + lost) & 0xFFFF)
    for i in range(total):
        expected += bytes(FRAMES * 4) if i == lost else packet_audio(i)
    i = 0
    while i < total:
        if i in (held_back, lost):
            pass                                   # the receiver has to ask
        elif i == swapped:
            s.send((first_seq + i + 1) & 0xFFFF)   # two packets in the wrong order
            s.send((first_seq + i) & 0xFFFF)
            i += 1
        else:
            s.send((first_seq + i) & 0xFFFF)
        i += 1
        time.sleep(0.002)                          # four times as fast as real time
    time.sleep(1.0)

    # --- flush (the phone paused or skipped), then a second stretch with new numbers
    second_seq = (first_seq + total + 37) & 0xFFFF
    assert s.request("FLUSH", {"RTP-Info": f"seq={second_seq};rtptime=0"})[0].endswith("200 OK")
    s.audio.sendto(s.sent[(first_seq + 10) & 0xFFFF], s.receiver_audio)   # a straggler from before the flush
    for i in range(200):
        s.rtp((second_seq + i) & 0xFFFF, 1000 + i)
        s.send((second_seq + i) & 0xFFFF)
        expected += packet_audio(1000 + i)
        time.sleep(0.002)
    time.sleep(4.0)   # long enough for a timing request
    assert s.request("TEARDOWN")[0].endswith("200 OK")
    s.running = False

    receiver.wait(timeout=10)
    report = dict(line.strip().split("=", 1) for line in receiver.stdout if "=" in line)
    got = open(out, "rb").read()
    if got != bytes(expected):
        n = min(len(got), len(expected))
        first = next((k for k in range(0, n, FRAMES * 4) if got[k:k + FRAMES * 4] != expected[k:k + FRAMES * 4]), n)
        problems.append(f"audio differs: got {len(got) // (FRAMES * 4)} packets, expected {len(expected) // (FRAMES * 4)}, "
                        f"first difference at packet {first // (FRAMES * 4)}")
    if abs(float(report.get("volume", -1)) - 0.5) > 0.001:
        problems.append(f"volume {report.get('volume')}, expected 0.5")
    if (report.get("title"), report.get("artist"), report.get("album")) != ("Test Song", "The Testers", "Bench"):
        problems.append(f"metadata {report}")
    if report.get("duration") != "200.0":
        problems.append(f"duration {report.get('duration')}")
    if s.resend_requests < 2:
        problems.append("the receiver did not ask for the missing packets")
    if s.timing_requests < 1:
        problems.append("the receiver never asked the time")
    if receiver.returncode != 0:
        problems.append(f"receiver exit code {receiver.returncode}")
    for p in problems:
        print("FAIL", p)
    if not problems:
        print(f"ok   {len(got) // (FRAMES * 4)} packets played as sent; resend requests {s.resend_requests}, "
              f"timing requests {s.timing_requests}, volume and track details received")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
