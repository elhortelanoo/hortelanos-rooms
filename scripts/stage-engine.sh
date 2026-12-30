#!/usr/bin/env bash
# Copia lo común de engine/ (y los ganchos de la room) al árbol de una room trasladada (rooms/<id>/_legacy/), para que sus scripts
# (que buscan patches/, locale/es/ y overlay/graphics/ junto a ellos) funcionen sin cambios.
#
#   scripts/stage-engine.sh <id>        lo llama scripts/build.sh --room <id>
#
# Con ROOM_LANG=en (build.sh --lang en), los textos de la room son los de rooms/<id>/locale/en/ y no se copian los gráficos con
# letras en español (si la room necesita su versión inglesa, está en rooms/<id>/locale/en/graphics/). Una room con _legacy
# versionado no se toca: la inglesa se prepara en rooms/<id>/_legacy-en/, una copia que no se versiona y se rehace cada vez.
#
# Con KIND=free en room.env la room no es un daily: no se genera daily_rules.c ni se pide dailymax_texts.h.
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
ROOM_LANG="${ROOM_LANG:-es}"
GEN=3
KIND=daily
VALIDATORS=""
SHARED_FROM=""
SHARED_FILES=""
# room.env se lee sin los CR de un checkout de Windows (si no, GEN="4\r" nunca es 4).
# shellcheck disable=SC1090
[ -f "$ROOT/rooms/$ROOM/room.env" ] && source <(tr -d '\r' < "$ROOT/rooms/$ROOM/room.env")

# Room sin _legacy propio (SHARED_FROM en room.env): _legacy se genera entero, con los archivos que esa room comparte de
# otra (SHARED_FILES, los que aún no están en engine/) y, encima, lo suyo. No se versiona; se conserva solo el árbol compilado.
if [ -n "$SHARED_FROM" ]; then
  [[ "$SHARED_FROM" =~ ^[a-z0-9_-]+$ ]] || { echo "SHARED_FROM no válido: $SHARED_FROM" >&2; exit 1; }
  FROM="$ROOT/rooms/$SHARED_FROM/_legacy"
  mkdir -p "$LEGACY"
  find "$LEGACY" -mindepth 1 -maxdepth 1 ! -name pokeemerald-expansion ! -name .cache -exec rm -rf {} +
  for f in $SHARED_FILES; do
    [ -f "$FROM/$f" ] || { echo "Falta rooms/$SHARED_FROM/_legacy/$f (SHARED_FILES de $ROOM)" >&2; exit 1; }
    mkdir -p "$LEGACY/$(dirname "$f")"
    cp -a "$FROM/$f" "$LEGACY/$f"
  done
  for d in overlay scripts content tests checks.json; do
    [ -e "$ROOT/rooms/$ROOM/$d" ] || continue
    if [ -d "$ROOT/rooms/$ROOM/$d" ]; then mkdir -p "$LEGACY/$d"; cp -a "$ROOT/rooms/$ROOM/$d/." "$LEGACY/$d/"; else cp -a "$ROOT/rooms/$ROOM/$d" "$LEGACY/$d"; fi
  done
fi
[ -d "$LEGACY" ] || { echo "No existe rooms/$ROOM/_legacy" >&2; exit 1; }
if [ "$ROOM_LANG" = en ] && [ -z "$SHARED_FROM" ]; then
  FROM="$LEGACY"; LEGACY="$ROOT/rooms/$ROOM/_legacy-en"
  mkdir -p "$LEGACY"
  find "$LEGACY" -mindepth 1 -maxdepth 1 ! -name pokeemerald-expansion ! -name .cache -exec rm -rf {} +
  find "$FROM" -mindepth 1 -maxdepth 1 ! -name pokeemerald-expansion ! -name .cache -exec cp -a -t "$LEGACY" {} +
fi

mkdir -p "$LEGACY/patches" "$LEGACY/locale/es" "$LEGACY/overlay/graphics" "$LEGACY/scripts/hooks"
cp -a "$ROOT/engine/patches/." "$LEGACY/patches/"
cp -a "$ROOT/engine/locale/es/." "$LEGACY/locale/es/"
cp -a "$ROOT/engine/overlay/graphics/." "$LEGACY/overlay/graphics/"
if [ "$ROOM_LANG" = en ]; then
  EN="$ROOT/rooms/$ROOM/locale/en"
  [ "$KIND" = free ] || [ -f "$EN/dailymax_texts.h" ] || { echo "Falta rooms/$ROOM/locale/en/dailymax_texts.h" >&2; exit 1; }
  # De summary_screen solo lleva letras tiles.png; lo demás es diseño.
  for g in fonts types battle_interface interface party_menu summary_screen/tiles.png; do rm -rf "${LEGACY:?}/overlay/graphics/$g"; done
  if [ -d "$EN/graphics" ]; then cp -a "$EN/graphics/." "$LEGACY/overlay/graphics/"; fi
  if [ "$KIND" != free ]; then
  cp -f "$EN/dailymax_texts.h" "$LEGACY/overlay/include/dailymax_texts.h"
  # Las pruebas de mecánicas comprueban mensajes del juego (MESSAGE): los mismos, en el idioma de esta ROM. Todos tienen que estar.
  python3 - "$LEGACY/overlay/test" "$EN/test_messages.json" <<'PY'
import json, re, sys
from pathlib import Path
table = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if Path(sys.argv[2]).is_file() else {}
for f in sorted(Path(sys.argv[1]).glob("*.c")):
    text = f.read_text(encoding="utf-8")
    new = re.sub(r'MESSAGE\("([^"]*)"\)', lambda m: f'MESSAGE("{table[m.group(1)]}")', text)
    if new != text:
        f.write_text(new, encoding="utf-8", newline="\n")
PY
  fi
fi
# Ganchos: engine/hooks/ (común, gen3/gen4 y mods/) y los de la room (rooms/<id>/hooks.py) con el nombre que
# espera apply-dailymaximo.sh. Se borra antes lo copiado para que un módulo quitado de engine/ no se quede.
rm -rf "$LEGACY/scripts/hooks"
mkdir -p "$LEGACY/scripts/hooks"
cp -a "$ROOT/engine/hooks/." "$LEGACY/scripts/hooks/"
[ -f "$ROOT/rooms/$ROOM/hooks.py" ] || { echo "Falta rooms/$ROOM/hooks.py" >&2; exit 1; }
cp -f "$ROOT/rooms/$ROOM/hooks.py" "$LEGACY/scripts/patch-dailymaximo-hooks.py"
# Reglas del generador de equipos de la room (gDailyRules): overlay/src/daily_rules.c desde rooms/<id>/room.json.
[ "$KIND" = free ] || python3 "$ROOT/scripts/gen-room-config.py" "$ROOM" "$LEGACY/overlay/src/daily_rules.c"
# Validadores: locale_guard.py (común) y los de VALIDATORS de room.env, con los nombres que espera su build.sh.
cp -f "$ROOT/engine/validators/locale_guard.py" "$LEGACY/scripts/locale_guard.py"
declare -A VALIDATOR_FILE=(
  [gen3]="gen3.py:check-gen3.py" [gen4]="gen4.py:check-gen4.py"
  [abilities]="mods/abilities.py:check-abilities.py" [kings_rock]="mods/kings_rock.py:check-kings-rock.py"
  [tmhm_platinum]="mods/tmhm_platinum.py:check-tmhm.py" [tmhm_emerald]="mods/tmhm_emerald.py:check-tmhm.py"
)
for v in $VALIDATORS; do
  [ -n "${VALIDATOR_FILE[$v]:-}" ] || { echo "Validador desconocido en rooms/$ROOM/room.env: $v" >&2; exit 1; }
  cp -f "$ROOT/engine/validators/${VALIDATOR_FILE[$v]%%:*}" "$LEGACY/scripts/${VALIDATOR_FILE[$v]##*:}"
done
if [ "$GEN" != 4 ]; then rm -rf "$LEGACY/locale/es/gen4"; fi
echo "engine/ -> rooms/$ROOM/$(basename "$LEGACY") (idioma=$ROOM_LANG, GEN=$GEN, validadores: ${VALIDATORS:-ninguno})"
