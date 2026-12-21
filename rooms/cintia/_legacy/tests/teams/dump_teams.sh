#!/usr/bin/env bash
# Vuelca el equipo de la ROM de pruebas para una o varias semillas.
# Linux necesita mgba-sdl y Xvfb; macOS usa la app mGBA del toolchain local.
#
#   bash tests/teams/dump_teams.sh "1 2 3" > equipos.txt
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SEEDS="${1:?uso: dump_teams.sh \"semilla semilla ...\"}"
ROMGZ="${ROMGZ:-$ROOT/web/game/dailymaximo-debug.gba.gz}"
ELF="${ELF:-$ROOT/web/game/dailymaximo-debug.elf}"
NM="${NM:-$ROOT/.toolchain/arm-none-eabi/bin/arm-none-eabi-nm}"
MGBA="${MGBA:-$ROOT/.toolchain/mGBA.app/Contents/MacOS/mGBA}"
[ -x "$NM" ] || NM=arm-none-eabi-nm
if [ "$(uname)" != Darwin ] && [ "$MGBA" = "$ROOT/.toolchain/mGBA.app/Contents/MacOS/mGBA" ]; then
  MGBA=mgba-sdl
fi
ADDR=$("$NM" "$ELF" | awk '$3=="gDailyMaxTeamDump"{print $1}')
[ -n "$ADDR" ] || { echo "ROM sin gDailyMaxTeamDump: compílala con -Debug" >&2; exit 1; }
ARCHIVE_ADDR=$("$NM" "$ELF" | awk '$3=="gDailyMaxArchive"{print $1}')
[ -n "$ARCHIVE_ADDR" ] || { echo "ROM sin gDailyMaxArchive: compílala con -Debug" >&2; exit 1; }
[ -f "$ROMGZ" ] || { echo "Falta ROM de pruebas: $ROMGZ" >&2; exit 1; }
[ -x "$MGBA" ] || command -v "$MGBA" >/dev/null || { echo "No encuentro mGBA: $MGBA" >&2; exit 1; }
BASE=$((16#$ADDR))
WORK="$(mktemp -d)"
trap 'if [ "${KEEP_DUMP_LOG:-0}" = 1 ]; then echo "mGBA log: $WORK/out.txt" >&2; else rm -rf "$WORK"; fi' EXIT
gzip -dc "$ROMGZ" > "$WORK/base.gba"
export SDL_AUDIODRIVER=dummy
for S in $SEEDS; do
  node -e '
const fs=require("fs");const r=fs.readFileSync(process.argv[2]);const m=Buffer.from("DAILYMAX-CONF-V1");
const o=r.indexOf(m)+16;if(o<16)throw Error("No encuentro DAILYMAX-CONF-V1");
r.writeUInt32LE(Number(process.argv[1])>>>0,o);r.writeUInt16LE(0,o+4);r.writeUInt16LE(0,o+6);r.writeUInt8(1,o+8);
fs.writeFileSync(process.argv[3],r)' "$S" "$WORK/base.gba" "$WORK/seeded.gba"
  if [ "$(uname)" = Darwin ]; then
    "$MGBA" -g "$WORK/seeded.gba" >"$WORK/out.txt" 2>&1 &
    EMU=$!
    sleep 3
    python3 "$ROOT/scripts/gdb-team-dump.py" "$S" "$BASE" "$((102 * 4))" "$ARCHIVE_ADDR"
    kill "$EMU" 2>/dev/null || true
    wait "$EMU" 2>/dev/null || true
  else
    pkill -x mgba-sdl 2>/dev/null || true
    pkill Xvfb 2>/dev/null || true
    sleep 1
    Xvfb :79 -screen 0 480x320x24 >"$WORK/xvfb.log" 2>&1 & XV=$!
    sleep 1
    export DISPLAY=:79
    mkfifo "$WORK/in"
    ( exec 3<>"$WORK/in"; exec "$MGBA" -d "$WORK/seeded.gba" <&3 >"$WORK/out.txt" 2>&1 ) &
    EMU=$!
    sleep 2
    exec 4>"$WORK/in"
    echo c >&4
    sleep 6
    kill -INT "$EMU" 2>/dev/null || true
    sleep 1
    for i in $(seq 0 101); do printf 'r/4 0x%x\n' $((BASE + i * 4)) >&4; done
    sleep 2
    echo q >&4
    sleep 1
    kill "$EMU" 2>/dev/null || true
    kill "$XV" 2>/dev/null || true
    exec 4>&-
    echo "SEED $S"
    grep -E '^ 0x' "$WORK/out.txt" | tr -d ' ' | tr '\n' ' '
    echo
  fi
done
