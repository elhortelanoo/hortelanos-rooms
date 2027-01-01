#!/usr/bin/env bash
# Copia los gráficos, traduce el árbol del juego (salvo con ROOM_LANG=en) y aplica los ganchos de Mundo de Campeones,
# en ese orden.
# Lo llama get-expansion.sh, que espera este nombre; del código de los dailies no se copia nada.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
PY="${PYTHON:-python3}"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }

cp -Rf "$ROOT/overlay/graphics/." "$GAME/graphics/"
if [ "${ROOM_LANG:-es}" = es ]; then PYTHON="$PY" bash "$ROOT/scripts/apply-locale.sh"; fi
"$PY" "$ROOT/scripts/patch-dailymaximo-hooks.py" "$GAME"
