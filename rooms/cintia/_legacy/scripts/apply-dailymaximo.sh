#!/usr/bin/env bash
# Copia el overlay de Daily Cintia (C, cabeceras, escena de Agatha) dentro de pokeemerald-expansion/
# y lo engancha en Hall of Legends.
#
# Orden (importante): 1) overlay, 2) traducción (locale/es), 3) ganchos de Daily Cintia.
# Los ganchos buscan textos que ya están en castellano, por eso la traducción va antes.
#
#   scripts/apply-dailymaximo.sh                 # todo
#   scripts/apply-dailymaximo.sh --overlay-only  # solo copia los archivos del overlay (compilación rápida)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GAME="$ROOT/pokeemerald-expansion"

if [ ! -d "$GAME" ]; then
  echo "pokeemerald-expansion/ missing. Run scripts/get-expansion.sh first."
  exit 1
fi

cp -f "$ROOT/overlay/include/dailymaximo.h" "$GAME/include/dailymaximo.h"
cp -f "$ROOT/overlay/include/dailymax_texts.h" "$GAME/include/dailymax_texts.h"
# Motor común (rooms/<id>/_legacy/ -> ../../../engine): daily_seed.h, daily_core.{h,c} y el generador de equipos (daily_team.{h,c}).
ENGINE="${HORTELANO_ENGINE:-$ROOT/../../../engine}"
[ -f "$ENGINE/overlay/include/daily_seed.h" ] && [ -f "$ENGINE/overlay/src/daily_core.c" ] && [ -f "$ENGINE/overlay/src/daily_team.c" ] || { echo "Falta $ENGINE/overlay/include/daily_seed.h (motor común). Compila con scripts/build.sh --room <id> desde hortelanos-rooms." >&2; exit 1; }
cp -f "$ENGINE/overlay/include/daily_seed.h" "$GAME/include/daily_seed.h"
cp -f "$ENGINE/overlay/include/daily_core.h" "$GAME/include/daily_core.h"
cp -f "$ENGINE/overlay/include/daily_team.h" "$GAME/include/daily_team.h"
cp -f "$ROOT/overlay/include/dailymax_seed.h" "$GAME/include/dailymax_seed.h"
cp -f "$ROOT/overlay/include/dailymax_platinum.h" "$GAME/include/dailymax_platinum.h"
# Archivos de versiones anteriores que ya no se usan.
rm -f "$GAME/include/dailymax_emerald.h" "$GAME/include/dailymaximo_partner.h" "$GAME/data/scripts/dailymax_bruno.inc"
mkdir -p "$GAME/include/constants"
cp -f "$ROOT/overlay/include/constants/dailymaximo.h" "$GAME/include/constants/dailymaximo.h"
cp -f "$ENGINE/overlay/src/daily_core.c" "$GAME/src/daily_core.c"
cp -f "$ENGINE/overlay/src/daily_team.c" "$GAME/src/daily_team.c"
# Reglas de la room (gDailyRules), generadas desde rooms/<id>/room.json por scripts/gen-room-config.py (lo llama stage-engine.sh).
[ -f "$ROOT/overlay/src/daily_rules.c" ] || { echo "Falta overlay/src/daily_rules.c (scripts/gen-room-config.py <id>; lo hace scripts/stage-engine.sh)." >&2; exit 1; }
cp -f "$ROOT/overlay/src/daily_rules.c" "$GAME/src/daily_rules.c"
cp -f "$ROOT/overlay/src/dailymaximo.c" "$GAME/src/dailymaximo.c"
cp -f "$ROOT/overlay/src/dailymaximo_team.c" "$GAME/src/dailymaximo_team.c"
mkdir -p "$GAME/data/scripts"
cp -f "$ROOT/overlay/data/dailymax_agatha.inc" "$GAME/data/scripts/dailymax_agatha.inc"
# Mapa del evento especial (sala oscura): lo registran los ganchos (map_groups.json y event_scripts.s).
mkdir -p "$GAME/data/maps/SpecialRoom"
cp -f "$ROOT/overlay/data/maps/SpecialRoom/map.json" "$GAME/data/maps/SpecialRoom/map.json"
cp -f "$ROOT/overlay/data/maps/SpecialRoom/scripts.inc" "$GAME/data/maps/SpecialRoom/scripts.inc"
# Gráficos en castellano (rótulos de la ficha y tipos): los genera tools/make_es_graphics.py
if [ -d "$ROOT/overlay/graphics" ]; then
  cp -rf "$ROOT/overlay/graphics/." "$GAME/graphics/"
fi
# Música del combate contra CINTIA: sustituye al MIDI de mus_rg_vs_champion (la clase Champion Frlg la usa; mismo grupo de instrumentos GM).
mkdir -p "$GAME/sound/songs/midi"
cp -f "$ROOT/overlay/sound/songs/midi/mus_rg_vs_champion.mid" "$GAME/sound/songs/midi/mus_rg_vs_champion.mid"
mkdir -p "$GAME/test/battle"
cp -f "$ROOT/overlay/test/gen3_surf_earthquake.c" "$GAME/test/battle/gen3_surf_earthquake.c"
cp -f "$ROOT/overlay/test/gen3_mechanics.c" "$GAME/test/battle/gen3_mechanics.c"

if [ "${1:-}" = "--overlay-only" ]; then
  echo "Daily Cintia overlay files copied (overlay-only)."
  exit 0
fi

PY="${PYTHON:-python3}"

# 1) Traducción primero (la ROM inglesa, ROOM_LANG=en, se queda con los textos originales de la expansion).
if [[ "${ROOM_LANG:-es}" = es && -f "$ROOT/locale/es/SOURCE.json" ]]; then
  PYTHON="$PY" bash "$ROOT/scripts/apply-locale.sh"
fi

# 2) Ganchos después.
"$PY" "$ROOT/scripts/patch-dailymaximo-hooks.py" "$GAME"

echo "Daily Cintia overlay applied."
