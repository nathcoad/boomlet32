# Circuit for the two boards

The player has two boards joined by a 14-way ribbon cable: a main board (processor, amplifiers, power, microSD) and a control board (screen, encoder, four buttons).

- `tools/circuit.py` defines every part and every connection for both boards, and checks them: every net has at least two pins, the ribbon is identical at both ends, and no processor pin is used twice.
- `circuit-two-boards.md` is the readable list it writes. Edit the Python file, not the list.

Run it with plain Python 3, no other software needed:

    python3 tools/circuit.py

This is the circuit only. The boards are not laid out yet, the circuit has not been reviewed by anyone else, and none of it has been built. Part numbers in the LCSC column were looked up in JLCPCB's library in December 2026.
