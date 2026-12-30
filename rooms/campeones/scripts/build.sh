#!/usr/bin/env bash
# Compila la ROM de Mundo de Campeones (lo llama scripts/build.sh --room campeones). Los argumentos pasan a make.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }
make -C "$GAME" -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)" BUILD=firered "$@"

# Lo que lleva de verdad la ROM: reglas de 4.ª generación y los equipos de overlay/data/equipos.party, dato a dato.
if [ "$#" -eq 0 ]; then "${PYTHON:-python3}" "$ROOT/scripts/check-campeones.py" "$GAME"; fi
