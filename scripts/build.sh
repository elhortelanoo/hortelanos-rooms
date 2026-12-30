#!/usr/bin/env bash
# Compila una room: obtiene la base, aplica motor + room y deja la ROM en build/<id>/.
#
#   scripts/build.sh --room cintia [--lang es|en] [--debug] [--clean]
#
#   --lang    idioma de la ROM (por defecto, es). «en» solo en las rooms con rooms/<id>/locale/en/; sale en
#             build/<id>/rom-en.gba, rom-en.elf y charmap-en.txt, y la española no se toca.
#   --debug   ROM de pruebas (DAILYMAX_DEBUG 1: semillas 900001/900002, lote de equipos para el banco dorado).
#             Sale en build/<id>/rom-debug.gba y rom-debug.elf; la normal no se toca.
#   --clean   regenera el árbol de la expansion desde cero. Al cambiar de idioma se regenera siempre.
#
# Una room con KIND=free en su room.env no es un daily: no tiene semilla, dailymax_texts.h ni ROM de pruebas (--debug).
#
# Salida en build/<id>/: rom.gba (o rom-debug.gba), el .elf, charmap.txt, BUILD-INFO.txt (versión, compilador, SHA-256).
# Hoy las rooms trasladadas compilan con su motor propio (rooms/<id>/_legacy/scripts/*); este script solo
# lo orquesta, así que el ROM sale exactamente como antes. Pide arm-none-eabi-gcc del base.lock en el PATH.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ROOM=""; ROOM_LANG=es; DEBUG=0; CLEAN=0
while [ $# -gt 0 ]; do
  case "$1" in
    --room) ROOM="${2:?--room necesita un id}"; shift 2 ;;
    --lang) ROOM_LANG="${2:?--lang necesita es o en}"; shift 2 ;;
    --debug) DEBUG=1; shift ;;
    --clean) CLEAN=1; shift ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done
[[ "$ROOM" =~ ^[a-z0-9_-]+$ ]] || { echo "Uso: scripts/build.sh --room <id> [--lang es|en] [--debug] [--clean]" >&2; exit 2; }
[[ "$ROOM_LANG" =~ ^(es|en)$ ]] || { echo "Idioma no válido: $ROOM_LANG (es o en)" >&2; exit 2; }
export ROOM_LANG   # lo leen stage-engine.sh, los scripts de la room y sus ganchos
LEGACY="$ROOT/rooms/$ROOM/_legacy"
# Con _legacy versionado (sin SHARED_FROM en room.env), la inglesa se compila en una copia aparte (stage-engine.sh).
if [ "$ROOM_LANG" = en ] && ! grep -q '^SHARED_FROM=' "$ROOT/rooms/$ROOM/room.env"; then LEGACY="$ROOT/rooms/$ROOM/_legacy-en"; fi
[ -f "$ROOT/rooms/$ROOM/room.json" ] || { echo "No existe rooms/$ROOM/room.json (la room no está trasladada o el id es otro)." >&2; exit 1; }
KIND="$(tr -d '\r' < "$ROOT/rooms/$ROOM/room.env" | sed -n 's/^KIND=//p')"; KIND="${KIND:-daily}"
[[ "$KIND" =~ ^(daily|free)$ ]] || { echo "KIND no válido en rooms/$ROOM/room.env: $KIND (daily o free)" >&2; exit 1; }
[ "$KIND" = daily ] || [ "$DEBUG" = 0 ] || { echo "La room $ROOM es libre (KIND=free): no tiene ROM de pruebas (--debug)." >&2; exit 1; }
HAS_EN=0; [ -d "$ROOT/rooms/$ROOM/locale/en" ] && HAS_EN=1
[ "$ROOM_LANG" = es ] || [ "$HAS_EN" = 1 ] || { echo "La room $ROOM no tiene inglés (rooms/$ROOM/locale/en)." >&2; exit 1; }

# shellcheck disable=SC1091
source "$ROOT/engine/base.lock"
echo "$HOL_PATCH_SHA256  $ROOT/engine/patches/hall-of-legends.patch" | sha256sum -c - >/dev/null \
  || { echo "engine/patches/hall-of-legends.patch no es el de engine/base.lock" >&2; exit 1; }
command -v arm-none-eabi-gcc >/dev/null || { echo "Falta arm-none-eabi-gcc ($ARM_GCC_VERSION) en el PATH." >&2; exit 1; }
GCC_LINE="$(arm-none-eabi-gcc --version | head -1)"
case "$GCC_LINE" in *14.2.1*) ;; *) echo "El compilador no es GCC 14.2.1: $GCC_LINE" >&2; exit 1 ;; esac

"$ROOT/scripts/stage-engine.sh" "$ROOM"
grep -q "$EXPANSION_COMMIT" "$LEGACY/scripts/get-expansion.sh" \
  || { echo "get-expansion.sh de $ROOM no fija el commit $EXPANSION_COMMIT de engine/base.lock" >&2; exit 1; }
cd "$LEGACY"
chmod +x scripts/*.sh
GAME="$LEGACY/pokeemerald-expansion"
# El árbol es de un solo idioma: la marca se escribe al acabar de generarlo, así que uno a medias o sin marca se rehace.
MARK="$GAME/.room-lang"
if [ "$HAS_EN" = 1 ] && [ "$(cat "$MARK" 2>/dev/null)" != "$ROOM_LANG" ]; then CLEAN=1; fi
if [ "$CLEAN" = 1 ] || [ ! -d "$GAME" ]; then
  rm -rf "$GAME"
  HOL_PLAY=1 scripts/get-expansion.sh
  if [ "$HAS_EN" = 1 ]; then echo "$ROOM_LANG" > "$MARK"; fi
fi

if [ "$KIND" = daily ]; then
H="$GAME/include/constants/dailymaximo.h"
set_debug() { sed -i "s/^#define DAILYMAX_DEBUG [01]/#define DAILYMAX_DEBUG $1/" "$H"; }
trap 'set_debug 0 2>/dev/null || true' EXIT
set_debug "$DEBUG"
grep -q "^#define DAILYMAX_DEBUG $DEBUG" "$H" || { echo "No se pudo fijar DAILYMAX_DEBUG $DEBUG" >&2; exit 1; }
fi
HOL_PLAY=1 scripts/build.sh

OUT="$ROOT/build/$ROOM"; mkdir -p "$OUT"
LANG_SUFFIX=""; [ "$ROOM_LANG" = es ] || LANG_SUFFIX="-$ROOM_LANG"
SUFFIX="$LANG_SUFFIX"; [ "$DEBUG" = 1 ] && SUFFIX="$SUFFIX-debug"
cp -f "$GAME/pokefirered.gba" "$OUT/rom$SUFFIX.gba"
cp -f "$GAME/pokefirered.elf" "$OUT/rom$SUFFIX.elf"
cp -f "$GAME/charmap.txt" "$OUT/charmap$LANG_SUFFIX.txt"
SHA="$(sha256sum "$OUT/rom$SUFFIX.gba" | cut -d' ' -f1)"
{
  echo "room=$ROOM lang=$ROOM_LANG debug=$DEBUG"
  echo "git=$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo desconocido)"
  echo "gcc=$GCC_LINE"
  echo "expansion=$EXPANSION_COMMIT"
  echo "rom$SUFFIX.gba sha256=$SHA bytes=$(stat -c %s "$OUT/rom$SUFFIX.gba")"
} | tee "$OUT/BUILD-INFO$SUFFIX.txt"
