#!/usr/bin/env bash
# Valida y compila la ROM de Daily Gold (lo llama scripts/build.sh --room gold). Los argumentos pasan a make.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
PY="${PYTHON:-python3}"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }

# Nombres, 3.ª gen, castellano y aprendizaje de Esmeralda: si algo falla, no se compila. Los de textos son del castellano.
CHECKS="check-names check-gen3 check-spanish check-tmhm"
[ "${ROOM_LANG:-es}" = es ] || CHECKS="check-gen3 check-tmhm"
for check in $CHECKS; do
  "$PY" "$ROOT/scripts/$check.py" "$GAME" || { echo "ERROR: $check.py encontró problemas; no se compila." >&2; exit 1; }
done

# JOBS: procesos en paralelo (por defecto, todos).
make -C "$GAME" -j"${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)}" BUILD=firered "$@"

if [ "$#" -eq 0 ]; then
  # Lo que espera scripts/package.sh: ROM comprimida, símbolos del archivo y el retrato que ya usa el lanzador (content/assets/gold.png).
  mkdir -p "$ROOT/web/game"
  gzip -9 -n -c "$GAME/pokefirered.gba" > "$ROOT/web/game/dailymaximo.gba.gz"
  "$PY" "$ROOT/scripts/gen-archive-assets.py"
  cp -f "$ROOT/content/assets/gold.png" "$ROOT/web/game/maximo.png"
fi
