#!/usr/bin/env bash
# Compila la ROM de Mundo de Campeones (lo llama scripts/build.sh --room campeones). Los argumentos pasan a make.
set -euo pipefail

GAME="$(cd "$(dirname "$0")/.." && pwd)/pokeemerald-expansion"
[ -d "$GAME" ] || { echo "Falta pokeemerald-expansion/ (scripts/get-expansion.sh)" >&2; exit 1; }
make -C "$GAME" -j"$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)" BUILD=firered "$@"
