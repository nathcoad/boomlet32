#!/bin/sh
# Route the main board several times and keep the attempt with the fewest open connections
# as KiCad counts them (the router's own count includes ground links that the pours make).
# Needs FREEROUTING_JAR; see autoroute.py. Usage: tools/route_best.sh [attempts] [passes]
set -eu
cd "$(dirname "$0")/.."
KPY="${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
BOARD=boomlet32-main.kicad_pcb
WORK=manufacturing/autoroute
"$KPY" tools/generate_main_board.py
rm -f "$WORK"/attempt*.ses
ATTEMPTS="${1:-3}" "$KPY" tools/autoroute.py "${2:-60}" || true
best=999
for ses in "$WORK"/attempt*.ses; do
  [ -s "$ses" ] || continue
  "$KPY" tools/generate_main_board.py >/dev/null
  SES_ONLY="$PWD/$ses" "$KPY" tools/autoroute.py >/dev/null
  "$KICAD_CLI" pcb drc --refill-zones --save-board --severity-all --format json -o "$WORK/drc.json" "$BOARD" >/dev/null
  n=$(python3 -c "import json,sys; print(len(json.load(open(sys.argv[1])).get('unconnected_items', [])))" "$WORK/drc.json")
  echo "$(basename "$ses"): $n open"
  if [ "$n" -lt "$best" ]; then best=$n; cp "$BOARD" "$WORK/best.kicad_pcb"; cp "$WORK/drc.json" "$WORK/best-drc.json"; fi
done
cp "$WORK/best.kicad_pcb" "$BOARD"
echo "kept the attempt with $best open connections"
