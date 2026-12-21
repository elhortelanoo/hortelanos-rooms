#!/usr/bin/env bash
# Copia lo común de engine/ al árbol de una room trasladada (rooms/<id>/_legacy/), para que sus scripts
# (que buscan patches/, locale/es/ y overlay/graphics/ junto a ellos) funcionen sin cambios.
#
#   scripts/stage-engine.sh <id>        lo llama scripts/build.sh --room <id>
#
# Lo copiado no se versiona dentro de _legacy (lo ignora su .gitignore): la fuente es engine/. Se sobrescribe
# en cada compilación, así que un cambio en engine/ llega siempre. Un archivo propio de la room (que no está
# en engine/) nunca se toca. Para cambiar algo común, se edita engine/ (los scripts de fetch-* regeneran
# archivos dentro de _legacy: hay que copiar el resultado a engine/).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ROOM="${1:?uso: stage-engine.sh <id>}"
[[ "$ROOM" =~ ^[a-z0-9_-]+$ ]] || { echo "Room no válida: $ROOM" >&2; exit 2; }
LEGACY="$ROOT/rooms/$ROOM/_legacy"
[ -d "$LEGACY" ] || { echo "No existe rooms/$ROOM/_legacy" >&2; exit 1; }
GEN=3
# shellcheck disable=SC1090
[ -f "$ROOT/rooms/$ROOM/room.env" ] && source "$ROOT/rooms/$ROOM/room.env"

mkdir -p "$LEGACY/patches" "$LEGACY/locale/es" "$LEGACY/overlay/graphics"
cp -a "$ROOT/engine/patches/." "$LEGACY/patches/"
cp -a "$ROOT/engine/locale/es/." "$LEGACY/locale/es/"
cp -a "$ROOT/engine/overlay/graphics/." "$LEGACY/overlay/graphics/"
if [ "$GEN" != 4 ]; then rm -rf "$LEGACY/locale/es/gen4"; fi
echo "engine/ -> rooms/$ROOM/_legacy (GEN=$GEN)"
