#!/bin/sh
# Check the routed main board and write everything JLCPCB needs into manufacturing/.
# Route first with tools/route_best.sh. Needs KiCad 10 (its bundled Python and kicad-cli).
set -eu
cd "$(dirname "$0")/.."
KPY="${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
# Stop KiCad's Python writing cache files into the KiCad app: on macOS that breaks the app's signature.
export PYTHONDONTWRITEBYTECODE=1
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
BOARD=boomlet32-main.kicad_pcb
OUT=manufacturing
mkdir -p "$OUT"

"$KICAD_CLI" pcb drc --refill-zones --save-board --severity-all \
  --format report -o "$OUT/drc-main.rpt" "$BOARD"
if ! grep -q "Found 0 unconnected" "$OUT/drc-main.rpt" || grep -q "; error" "$OUT/drc-main.rpt"; then
  echo "The board has open links or rule errors: see $OUT/drc-main.rpt. No order files written." >&2
  exit 1
fi
"$KPY" tools/export_jlcpcb.py

rm -rf "$OUT/gerbers" "$OUT/drill"
mkdir -p "$OUT/gerbers" "$OUT/drill"
"$KICAD_CLI" pcb export gerbers --check-zones --no-x2 --subtract-soldermask \
  --layers "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" -o "$OUT/gerbers/" "$BOARD"
"$KICAD_CLI" pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
  -o "$OUT/drill/" "$BOARD"
"$KICAD_CLI" pcb export svg --layers "F.Cu,F.SilkS,F.Fab,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet \
  -o boomlet32-main-back.svg "$BOARD"
"$KICAD_CLI" pcb export svg --layers "B.Cu,B.SilkS,B.Fab,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mirror \
  -o boomlet32-main-front.svg "$BOARD"
rm -f "$OUT/boomlet32-main-gerbers.zip"
(cd "$OUT" && zip -qr boomlet32-main-gerbers.zip gerbers drill -x '*.pdf')
echo "build complete: $OUT/boomlet32-main-gerbers.zip"
