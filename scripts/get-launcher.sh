#!/usr/bin/env bash
# Deja en build/launcher la rama web del lanzador (público): package.sh usa su extractor de nombres y
# verify-pack.sh sus comprobaciones de pack v2. Con LAUNCHER_DIR se usa otra copia y no se descarga nada.
# Escribe la ruta por la salida estándar.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -n "${LAUNCHER_DIR:-}" ]; then
  [ -f "$LAUNCHER_DIR/scripts/publish-pack.mjs" ] || { echo "LAUNCHER_DIR no es el lanzador: $LAUNCHER_DIR" >&2; exit 1; }
  (cd "$LAUNCHER_DIR" && pwd)
  exit 0
fi
DIR="$ROOT/build/launcher"
rm -rf "$DIR"
git clone --quiet --depth 1 --branch web https://github.com/elhortelanoo/hortelanos-daily "$DIR" >&2
echo "Lanzador (web): $(git -C "$DIR" rev-parse --short HEAD)" >&2
echo "$DIR"
