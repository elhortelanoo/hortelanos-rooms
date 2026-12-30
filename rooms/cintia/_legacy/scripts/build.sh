#!/usr/bin/env bash
# Builds the game in pokeemerald-expansion/ (see scripts/get-expansion.sh).
# On macOS it uses the project-local toolchain and GNU make 4 from
# scripts/setup-macos.sh; elsewhere, the toolchain from the expansion's
# INSTALL.md (devkitARM or arm-none-eabi-gcc) and the system's make.
# Builds FireRed unless BUILD says otherwise; args are passed to make as-is.
#
#   scripts/build.sh                      # pokeemerald-expansion/pokefirered.gba
#   scripts/build.sh check                # the expansion's test suite, FireRed build
#   scripts/build.sh clean                # needed when switching games
#   BUILD=leafgreen scripts/build.sh      # pokeleafgreen.gba
#   BUILD=emerald scripts/build.sh        # pokeemerald.gba
#
# A plain FireRed build also writes the browser player's copy of the game
# (web/game/, see scripts/serve.py).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TC="$ROOT/.toolchain"
GAME_DIR="$ROOT/pokeemerald-expansion"

# The pre-build config audit invokes arm-none-eabi-gcc to inspect the effective
# config, so expose the project-local compiler before running the audits.
if [ -x "$TC/arm-none-eabi/bin/arm-none-eabi-gcc" ]; then
  export PATH="$TC/arm-none-eabi/bin:$PATH"
fi

if [ ! -d "$GAME_DIR" ]; then
  echo "pokeemerald-expansion/ missing. Run scripts/get-expansion.sh first."; exit 1
fi

# Antes de compilar: nombres y textos en castellano coherentes (falla la compilación si no lo son).
# check-names y check-spanish son del castellano: la ROM inglesa (ROOM_LANG=en) no los pasa.
[ "${ROOM_LANG:-es}" != es ] || "${PYTHON:-python3}" "$ROOT/scripts/check-names.py" "$GAME_DIR" || { echo "ERROR: check-names.py encontró problemas; no se compila."; exit 1; }
"${PYTHON:-python3}" "$ROOT/scripts/check-gen4.py" "$GAME_DIR" --max-gen 4 || { echo "ERROR: check-gen4.py encontró configuración o contenido fuera de la 4.ª gen; no se compila."; exit 1; }
[ "${ROOM_LANG:-es}" != es ] || "${PYTHON:-python3}" "$ROOT/scripts/check-spanish.py" "$GAME_DIR" || { echo "ERROR: check-spanish.py encontró textos sin traducir o con códigos distintos; no se compila."; exit 1; }
"${PYTHON:-python3}" "$ROOT/scripts/check-tmhm.py" "$GAME_DIR" || { echo "ERROR: check-tmhm.py: los datos de aprendizaje del generador no son los de Platino; no se compila."; exit 1; }

MAKE_ARGS=()
if [ -x "$TC/arm-none-eabi/bin/arm-none-eabi-gcc" ] && [ -x "$TC/make/bin/make" ]; then
  MAKE="$TC/make/bin/make"
  MAKE_ARGS+=(TOOLCHAIN="$TC/arm-none-eabi")
  # gbagfx/rsfont ask pkg-config for libpng; clang also honours these variables,
  # which lets it find our static libpng without pkg-config/Homebrew.
  export CPATH="$TC/libpng/include${CPATH:+:$CPATH}"
  export LIBRARY_PATH="$TC/libpng/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
  # A no-op pkg-config so the tool Makefiles don't print "command not found".
  export PATH="$ROOT/scripts/shims:$PATH"
elif [ "$(uname)" = Darwin ]; then
  echo "Toolchain missing. Run scripts/setup-macos.sh first."; exit 1
else
  MAKE=make
fi

JOBS="$(sysctl -n hw.ncpu 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)"
GAME="${BUILD:-firered}"
# The Makefile treats any value other than firered/leafgreen as Emerald.
[ "$GAME" = emerald ] && GAME=""

"$MAKE" -C "$GAME_DIR" -j"$JOBS" ${MAKE_ARGS[@]+"${MAKE_ARGS[@]}"} BUILD="$GAME" "$@"

# Si se ha compilado la ROM (solo opciones y variables, no `check` ni `clean`): habilidades por especie y Roca del
# Rey de la 4.ª gen, leídas del ELF ya compilado. Si fallan, no se actualiza la copia web.
BUILDS_ROM=1
for arg in "$@"; do
  case "$arg" in -*|*=*) ;; *) BUILDS_ROM=0 ;; esac
done
if [ "$BUILDS_ROM" = 1 ]; then
  "${PYTHON:-python3}" "$ROOT/scripts/check-abilities.py" "$GAME_DIR" --elf "$GAME_DIR/poke${GAME:-emerald}.elf" || { echo "ERROR: check-abilities.py: las habilidades por especie no son las de la 4.ª gen."; exit 1; }
  "${PYTHON:-python3}" "$ROOT/scripts/check-kings-rock.py" "$GAME_DIR" --elf "$GAME_DIR/poke${GAME:-emerald}.elf" || { echo "ERROR: check-kings-rock.py: Roca del Rey no se activa como en Platino."; exit 1; }
fi

if [ "$#" -eq 0 ] && [ "$GAME" = firered ]; then
  # The browser player downloads a gzipped copy (32 MB -> about a third, the
  # rest of the cartridge is padding) and unpacks it in the browser.
  mkdir -p "$ROOT/web/game" "$ROOT/content/assets"
  gzip -9 -n -c "$GAME_DIR/pokefirered.gba" > "$ROOT/web/game/dailymaximo.gba.gz"
  "${PYTHON:-python3}" "$ROOT/scripts/gen-archive-assets.py"
  # Retrato de la portada: el sprite de CINTIA que trae el parche del Hall of Legends.
  BOSS_PIC="$GAME_DIR/graphics/trainers/front_pics/hol_cynthia.png"
  if [ -f "$BOSS_PIC" ]; then
    cp -f "$BOSS_PIC" "$ROOT/web/game/maximo.png"
    cp -f "$BOSS_PIC" "$ROOT/content/assets/maximo.png"
    "${PYTHON:-python3}" "$ROOT/tools/make_web_portrait.py" "$ROOT/web/game/maximo.png" "$ROOT/content/assets/maximo.png"
  fi
  echo
  echo "Built pokeemerald-expansion/pokefirered.gba"
  [ -n "${HOL_PLAY:-}" ] || echo "Browser copy: web/game/dailymaximo.gba.gz (play with: node scripts/serve.mjs)"
fi
