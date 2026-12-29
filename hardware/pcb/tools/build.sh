#!/bin/sh
# Check both routed boards and write everything JLCPCB needs into manufacturing/.
# Route first with tools/route_best.sh. Needs KiCad 10 (its bundled Python and kicad-cli).
set -eu
cd "$(dirname "$0")/.."
KPY="${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
# Stop KiCad's Python writing cache files into the KiCad app: on macOS that breaks the app's signature.
export PYTHONDONTWRITEBYTECODE=1
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
OUT=manufacturing
mkdir -p "$OUT"

# Rule check, gerbers, drill files and the zip for one board. $1: main or control
order_files() {
  board="boomlet32-$1.kicad_pcb"
  work="$OUT/$1"
  "$KICAD_CLI" pcb drc --refill-zones --save-board --severity-all \
    --format report -o "$OUT/drc-$1.rpt" "$board"
  if ! grep -q "Found 0 unconnected" "$OUT/drc-$1.rpt" || grep -q "; error" "$OUT/drc-$1.rpt"; then
    echo "The $1 board has open links or rule errors: see $OUT/drc-$1.rpt. No order files written." >&2
    exit 1
  fi
  rm -rf "$work"
  mkdir -p "$work/gerbers" "$work/drill"
  "$KICAD_CLI" pcb export gerbers --check-zones --no-x2 --subtract-soldermask \
    --layers "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" -o "$work/gerbers/" "$board"
  "$KICAD_CLI" pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
    -o "$work/drill/" "$board"
  rm -f "$OUT/boomlet32-$1-gerbers.zip"
  (cd "$work" && zip -qr "../boomlet32-$1-gerbers.zip" gerbers drill -x '*.pdf')
  echo "wrote $OUT/boomlet32-$1-gerbers.zip"
}

order_files main
order_files control

# Only the main board is assembled by JLCPCB, so only it needs a parts list and placement file.
"$KPY" tools/export_jlcpcb.py
"$KICAD_CLI" pcb export svg --layers "F.Cu,F.SilkS,F.Fab,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet \
  -o boomlet32-main-back.svg boomlet32-main.kicad_pcb
"$KICAD_CLI" pcb export svg --layers "B.Cu,B.SilkS,B.Fab,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mirror \
  -o boomlet32-main-front.svg boomlet32-main.kicad_pcb
