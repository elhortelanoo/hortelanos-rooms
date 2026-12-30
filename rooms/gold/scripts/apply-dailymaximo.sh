#!/usr/bin/env bash
# Copia el motor y lo propio de Daily Gold dentro de pokeemerald-expansion/, traduce (salvo con ROOM_LANG=en) y aplica los
# ganchos, en ese orden.
# Lo llama get-expansion.sh. overlay/ tiene la misma forma que el árbol del juego: se copia tal cual.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
ENGINE="${HORTELANO_ENGINE:-$ROOT/../../../engine}"
PY="${PYTHON:-python3}"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }
[ -f "$ENGINE/overlay/src/daily_core.c" ] && [ -f "$ROOT/overlay/src/daily_rules.c" ] \
  || { echo "Falta el motor o daily_rules.c: compila con scripts/build.sh --room gold" >&2; exit 1; }

for d in include src; do cp -Rf "$ENGINE/overlay/$d/." "$GAME/$d/"; done
for d in include src data graphics; do cp -Rf "$ROOT/overlay/$d/." "$GAME/$d/"; done

if [ "${ROOM_LANG:-es}" = es ]; then PYTHON="$PY" bash "$ROOT/scripts/apply-locale.sh"; fi
"$PY" "$ROOT/scripts/patch-dailymaximo-hooks.py" "$GAME"
echo "Daily Gold overlay applied."
