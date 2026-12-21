#!/usr/bin/env python3
"""Small fixes applied to the routed board (repeatable, touches no tracks).

The ground pin of the card-switch header sits in a patch of front copper that the router
boxed in, so its thermal spokes only reach that patch. A solid connection removes the
starved-thermal warning; the pin is still tied to the back ground pour through its hole.
The slide switch's shell tabs at the board edge get the same treatment.
"""
import sys
import pcbnew

board = pcbnew.LoadBoard(sys.argv[1])
for ref, num in (("J5", "2"), ("SW4", "SH")):
    for pad in board.FindFootprintByReference(ref).Pads():
        if pad.GetNumber() == num:
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
pcbnew.SaveBoard(sys.argv[1], board)
