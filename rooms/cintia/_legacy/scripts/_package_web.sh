#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
mkdir -p "$ROOT/web/game" "$ROOT/content/assets"
gzip -9 -n -c "$GAME/pokefirered.gba" > "$ROOT/web/game/dailymaximo.gba.gz"
BOSS="$GAME/graphics/trainers/front_pics/hol_cynthia.png"
if [ -f "$BOSS" ]; then
  cp -f "$BOSS" "$ROOT/web/game/maximo.png"
  cp -f "$BOSS" "$ROOT/content/assets/maximo.png"
  "${PYTHON:-python3}" "$ROOT/tools/make_web_portrait.py" "$ROOT/web/game/maximo.png" "$ROOT/content/assets/maximo.png"
fi
ls -la "$ROOT/web/game/"
echo "ROM bytes: $(wc -c < "$ROOT/web/game/dailymaximo.gba.gz")"
# Confirm config magic is in the ROM
python3 - <<'PY'
import gzip, pathlib
rom = gzip.open(pathlib.Path('web/game/dailymaximo.gba.gz'), 'rb').read()
magic = b'DAILYMAX-CONF-V1'
print('config magic offset', rom.find(magic))
print('status magic offset', rom.find(b'DAILYMAX-STATUS1'))
PY
