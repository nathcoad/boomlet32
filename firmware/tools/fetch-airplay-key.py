#!/usr/bin/env python3
"""Fetch the key that lets iPhones play to the AirPlay receiver.

iPhones refuse an AirPlay 1 speaker that offers unencrypted audio only. They accept one that can
answer with the RSA key of the original AirPort Express. That key is not part of this project. It
has been published since 2011 in the source of open-source receivers; this script downloads the
copy in shairport-sync and writes it to firmware/airplay-key.pem, which git ignores. The firmware
picks the file up by itself the next time it is built.

Whether to use the key, and whether to pass on firmware that contains it, is your decision.

    python3 tools/fetch-airplay-key.py
"""

import base64
import hashlib
import os
import re
import sys
import urllib.request
from pathlib import Path

SOURCE = "https://raw.githubusercontent.com/mikebrady/shairport-sync/master/common.c"
# SHA-256 of the key in binary (DER) form, so that a changed or tampered download is refused.
EXPECTED = "8959c62b4351cbaa702942f4572d37335a7a3dfdcc6f0d2763a2afb486e3ac8f"
BEGIN = "-----BEGIN RSA PRIVATE KEY-----"
END = "-----END RSA PRIVATE KEY-----"


def main() -> int:
    out = Path(__file__).resolve().parent.parent / "airplay-key.pem"
    print(f"downloading {SOURCE}")
    with urllib.request.urlopen(SOURCE, timeout=30) as reply:
        source = reply.read().decode("utf-8", errors="replace")
    if BEGIN not in source or END not in source:
        print("no key found in the downloaded file; the source may have moved", file=sys.stderr)
        return 1
    block = source[source.index(BEGIN) + len(BEGIN) : source.index(END)]
    # It is a C string: quoted pieces with \n between them.
    body = re.sub(r'[^A-Za-z0-9+/=]', "", block.replace("\\n", ""))
    try:
        der = base64.b64decode(body, validate=True)
    except ValueError:
        print("the key in the downloaded file could not be read", file=sys.stderr)
        return 1
    if hashlib.sha256(der).hexdigest() != EXPECTED:
        print("the downloaded key is not the one expected; nothing written", file=sys.stderr)
        return 1
    lines = [body[i : i + 64] for i in range(0, len(body), 64)]
    text = "\n".join([BEGIN, *lines, END]) + "\n"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        handle.write(text)
    print(f"written to {out}")
    print("build the firmware again and the AirPlay receiver will accept iPhones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
