#!/usr/bin/env bash
# Builds and preserves the debug ROM + symbols used by scripts/daily-team.sh,
# then restores the normal ROM for local play.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
CONFIG="$GAME/include/constants/dailymaximo.h"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/. Ejecuta scripts/get-expansion.sh." >&2; exit 1; }
[ -f "$CONFIG" ] || { echo "Falta $CONFIG; vuelve a aplicar Daily Steven." >&2; exit 1; }

set_debug_flag() {
  python3 -c 'from pathlib import Path; import sys; p=Path(sys.argv[1]); target=sys.argv[2]; other="0" if target == "1" else "1"; s=p.read_text(); s=s.replace(f"#define DAILYMAX_DEBUG {other}", f"#define DAILYMAX_DEBUG {target}", 1); p.write_text(s)' "$CONFIG" "$1"
}

trap 'set_debug_flag 0' EXIT
set_debug_flag 1
bash "$ROOT/scripts/build.sh"
mkdir -p "$ROOT/web/game"
cp -f "$ROOT/web/game/dailymaximo.gba.gz" "$ROOT/web/game/dailymaximo-debug.gba.gz"
cp -f "$GAME/pokefirered.elf" "$ROOT/web/game/dailymaximo-debug.elf"

set_debug_flag 0
bash "$ROOT/scripts/build.sh"
echo "ROM normal restaurada; ROM de depuración y símbolos guardados en web/game/."
