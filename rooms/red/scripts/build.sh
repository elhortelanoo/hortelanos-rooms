#!/usr/bin/env bash
# Valida y compila la ROM de Daily Red (lo llama scripts/build.sh --room red). Los argumentos pasan a make.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
PY="${PYTHON:-python3}"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }

# Nombres, 3.ª gen, castellano y aprendizaje de Esmeralda: si algo falla, no se compila.
for check in check-names check-gen3 check-spanish check-tmhm; do
  "$PY" "$ROOT/scripts/$check.py" "$GAME" || { echo "ERROR: $check.py encontró problemas; no se compila." >&2; exit 1; }
done

make -C "$GAME" -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)" BUILD=firered "$@"

if [ "$#" -eq 0 ]; then
  # Lo que espera scripts/package.sh: ROM comprimida, símbolos del archivo y retrato de RED para el lanzador.
  mkdir -p "$ROOT/web/game" "$ROOT/content/assets"
  gzip -9 -n -c "$GAME/pokefirered.gba" > "$ROOT/web/game/dailymaximo.gba.gz"
  "$PY" "$ROOT/scripts/gen-archive-assets.py"
  cp -f "$GAME/graphics/trainers/front_pics/red.png" "$ROOT/web/game/maximo.png"
  cp -f "$GAME/graphics/trainers/front_pics/red.png" "$ROOT/content/assets/maximo.png"
fi
