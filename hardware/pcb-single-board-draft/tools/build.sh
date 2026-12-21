#!/bin/sh
# Regenerate, autoroute (unless SKIP_ROUTE=1), run DRC and export JLCPCB files.
# Needs KiCad 10 (bundled Python for pcbnew) and a Java 25+ runtime for Freerouting
# (tools/freerouting.jar, not included: download it from the Freerouting project).
set -eu
cd "$(dirname "$0")/.."
KPY="${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
KICAD_CLI="${KICAD_CLI:-kicad-cli}"
BOARD=kids-music-player-v2.kicad_pcb
OUT=manufacturing

if [ "${SKIP_ROUTE:-0}" != "1" ]; then
  "$KPY" tools/generate_board.py
  ATTEMPTS="${ATTEMPTS:-2}" "$KPY" tools/autoroute.py "${PASSES:-30}"
fi
"$KPY" tools/post_route.py "$BOARD"
"$KPY" tools/export_jlcpcb.py
"$KICAD_CLI" pcb drc --refill-zones --save-board --severity-all \
  --format report -o "$OUT/drc-v2.rpt" "$BOARD"
"$KPY" tools/check_gnd_islands.py "$BOARD"

rm -rf "$OUT/gerbers" "$OUT/drill"
mkdir -p "$OUT/gerbers" "$OUT/drill"
"$KICAD_CLI" pcb export gerbers --check-zones --no-x2 --subtract-soldermask \
  --layers "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts" -o "$OUT/gerbers/" "$BOARD"
"$KICAD_CLI" pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
  -o "$OUT/drill/" "$BOARD"
"$KICAD_CLI" pcb export svg --layers "F.Cu,F.SilkS,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet \
  -o kids-music-player-v2-components.svg "$BOARD"
"$KICAD_CLI" pcb export svg --layers "B.Cu,B.SilkS,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet --mirror \
  -o kids-music-player-v2-face.svg "$BOARD"
rm -f "$OUT/kids-music-player-v2-gerbers.zip"
(cd "$OUT" && zip -qr kids-music-player-v2-gerbers.zip gerbers drill)
echo "build complete: $OUT/kids-music-player-v2-gerbers.zip"
