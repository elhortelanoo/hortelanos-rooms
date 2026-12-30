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
ID="$(basename "$DIST")"
# Un juego libre ("kind": "free" en su room.json) no es un daily: tiene sus propias comprobaciones.
if python3 - "$ROOT" "$ID" <<'PY'
import json, sys
from pathlib import Path
rooms = [json.loads(p.read_text(encoding="utf-8")) for p in Path(sys.argv[1], "rooms").glob("*/room.json")]
sys.exit(0 if any(r["pack"]["id"] == sys.argv[2] and r.get("kind") == "free" for r in rooms) else 1)
PY
then
  node "$ROOT/scripts/verify-free-pack.mjs" "$LAUNCHER" "$DIST/$ID-content.zip" "$VERSION" "$ID"
  exit
fi
node "$ROOT/scripts/verify-pack.mjs" "$LAUNCHER" "$DIST/$(basename "$DIST")-content.zip" "$VERSION"
