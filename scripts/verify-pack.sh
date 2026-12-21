#!/usr/bin/env bash
# Comprueba un pack v2 empaquetado con las mismas reglas que el lanzador (rama web). No publica nada.
#
#   scripts/verify-pack.sh dist/dailycintia 0.1.7
#
# La carpeta lleva <pack>-content.zip y SHA256SUMS (scripts/package.sh). LAUNCHER_DIR: ver get-launcher.sh.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="${1:?uso: verify-pack.sh <carpeta-dist> <versión>}"
VERSION="${2:?uso: verify-pack.sh <carpeta-dist> <versión>}"
DIST="$(cd "$DIST" && pwd)"
(cd "$DIST" && sha256sum -c SHA256SUMS)
LAUNCHER="$("$ROOT/scripts/get-launcher.sh")"
node "$ROOT/scripts/verify-pack.mjs" "$LAUNCHER" "$DIST/$(basename "$DIST")-content.zip" "$VERSION"
