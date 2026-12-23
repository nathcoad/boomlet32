#!/bin/sh
# Route the main board several times and keep the attempt with the fewest open connections
# as KiCad counts them (the router's own count includes links that are already made).
# Each attempt is completed by finish.py, which closes links the router left open.
# Needs FREEROUTING_JAR; see autoroute.py. Usage: tools/route_best.sh [attempts] [passes]
# REUSE=1 skips the router and starts from the sessions of the last run.
set -eu
cd "$(dirname "$0")/.."
KPY="${KPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3}"
# Stop KiCad's Python writing cache files into the KiCad app: on macOS that breaks the app's signature.
export PYTHONDONTWRITEBYTECODE=1
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
BOARD=boomlet32-main.kicad_pcb
WORK=manufacturing/autoroute
"$KPY" tools/generate_main_board.py
if [ -z "${REUSE:-}" ]; then
  rm -f "$WORK"/attempt*.ses
  ROUTE_ONLY=1 ATTEMPTS="${1:-4}" JOBS="${JOBS:-4}" "$KPY" tools/autoroute.py "${2:-12}"
fi
best=999
for ses in "$WORK"/attempt*.ses; do
  [ -s "$ses" ] || continue
  "$KPY" tools/generate_main_board.py >/dev/null
  echo "$(basename "$ses"):"
  SES_ONLY="$PWD/$ses" "$KPY" tools/autoroute.py | grep -v "memory leak" || true
  "$KICAD_CLI" pcb drc --refill-zones --save-board --severity-all --format json -o "$WORK/drc.json" "$BOARD" >/dev/null
  # open links, plus any rule error
  n=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(len(d.get('unconnected_items', [])) + sum(v['severity'] == 'error' for v in d['violations']))" "$WORK/drc.json")
  echo "$(basename "$ses"): $n open links or errors"
  if [ "$n" -lt "$best" ]; then best=$n; cp "$BOARD" "$WORK/best.kicad_pcb"; cp "$WORK/drc.json" "$WORK/best-drc.json"; fi
  if [ "$best" -eq 0 ]; then break; fi
done
cp "$WORK/best.kicad_pcb" "$BOARD"
echo "kept the attempt with $best open links or errors"
