#!/usr/bin/env bash
# Empaqueta el pack v2 de una room ya compilada (scripts/build.sh --room <id>, sin --debug).
#
#   scripts/package.sh --room cintia --version 0.1.7
#
# Una room con inglés (rooms/<id>/locale/en/) necesita las dos ROM compiladas (también con --lang en) y las lleva en el mismo zip.
#
# Salida en dist/<pack>/: <pack>-content.zip (reproducible), SHA256SUMS y NOTAS.md (novedades de jugador).
# Falla si content/NOVEDADES.md de la room está vacío. No publica nada.
# Variables opcionales: LAUNCHER_DIR (ver get-launcher.sh), BUILD_DIR (rom.gba, rom.elf y charmap.txt, y los de «-en») y
# GAME_DIR (árbol de la expansion con el que se compilaron, en cualquier idioma).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ROOM=""; VERSION=""
while [ $# -gt 0 ]; do
  case "$1" in
    --room) ROOM="${2:?--room necesita un id}"; shift 2 ;;
    --version) VERSION="${2:?--version necesita x.y.z}"; shift 2 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1" >&2; exit 2 ;;
  esac
done
[[ "$ROOM" =~ ^[a-z0-9_-]+$ ]] || { echo "Uso: scripts/package.sh --room <id> --version X.Y.Z" >&2; exit 2; }
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "--version debe ser x.y.z: «$VERSION»" >&2; exit 2; }

LEGACY="$ROOT/rooms/$ROOM/_legacy"
BUILD="${BUILD_DIR:-$ROOT/build/$ROOM}"
GAME="${GAME_DIR:-$LEGACY/pokeemerald-expansion}"
ID="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["pack"]["id"])' "$ROOT/rooms/$ROOM/room.json")"
KIND="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8")).get("kind", "daily"))' "$ROOT/rooms/$ROOM/room.json")"
HAS_EN=0; [ -d "$ROOT/rooms/$ROOM/locale/en" ] && HAS_EN=1
if [ "$HAS_EN" = 1 ]; then
  for f in rom-en.gba rom-en.elf charmap-en.txt; do
    [ -f "$BUILD/$f" ] || { echo "Falta $BUILD/$f (compila antes: scripts/build.sh --room $ROOM --lang en)" >&2; exit 1; }
  done
fi
OUT="$ROOT/dist/$ID"; STAGING="$OUT/staging"; WORK="$OUT/work"

make_zip() {
python3 - "$STAGING" "$OUT" "$ID" <<'PY'
import hashlib, sys, zipfile
from pathlib import Path
staging, out, ident = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
upload = out / f"{ident}-content.zip"
# Zip reproducible: orden fijo, fecha fija, game.manifest.json en la raíz.
with zipfile.ZipFile(upload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in sorted(staging.rglob("*")):
        if f.is_file():
            info = zipfile.ZipInfo(f.relative_to(staging).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, f.read_bytes())
line = f"{hashlib.sha256(upload.read_bytes()).hexdigest()}  {upload.name}"
(out / "SHA256SUMS").write_text(line + "\n", encoding="utf-8", newline="\n")
print(line)
PY
}

# Un juego libre solo lleva las dos ROM, sus créditos y el manifiesto: ni nombres, ni retrato, ni novedades. Si tiene puente
# con el launcher (pack.symbols en room.json), además las direcciones de cada ROM, sacadas de su ELF.
if [ "$KIND" = free ]; then
  for f in "$BUILD/rom.gba" "$BUILD/rom-en.gba" "$ROOT/rooms/$ROOM/content/licenses.txt"; do
    [ -f "$f" ] || { echo "Falta $f (compila antes en los dos idiomas: scripts/build.sh --room $ROOM [--lang en])" >&2; exit 1; }
  done
  rm -rf "$OUT"; mkdir -p "$STAGING/rom"
  gzip -9 -n -c "$BUILD/rom.gba" > "$STAGING/rom/$ID.gba.gz"
  gzip -9 -n -c "$BUILD/rom-en.gba" > "$STAGING/rom/$ID-en.gba.gz"
  cp "$ROOT/rooms/$ROOM/content/licenses.txt" "$STAGING/licenses.txt"
  if python3 -c 'import json,sys; sys.exit(not json.load(open(sys.argv[1], encoding="utf-8"))["pack"].get("symbols"))' "$ROOT/rooms/$ROOM/room.json"; then
    for f in "$BUILD/rom.elf" "$BUILD/rom-en.elf"; do [ -f "$f" ] || { echo "Falta $f" >&2; exit 1; }; done
    python3 "$ROOT/scripts/pack-mundo-symbols.py" "$BUILD/rom.gba" "$BUILD/rom.elf" "$STAGING/symbols/mundo.json"
    python3 "$ROOT/scripts/pack-mundo-symbols.py" "$BUILD/rom-en.gba" "$BUILD/rom-en.elf" "$STAGING/symbols/mundo-en.json"
  fi
  COMMIT="$(git -C "$ROOT" rev-parse --short=12 HEAD 2>/dev/null || true)"
  python3 "$ROOT/scripts/gen-room-config.py" "$ROOM" --manifest "$STAGING/game.manifest.json" --version "$VERSION" \
    ${COMMIT:+--rooms-commit "$COMMIT"}
  make_zip
  echo "Pack listo en $OUT"
  exit 0
fi
for f in "$BUILD/rom.gba" "$BUILD/rom.elf" "$BUILD/charmap.txt" "$LEGACY/web/game/maximo.png" "$LEGACY/content/licenses.txt"; do
  [ -f "$f" ] || { echo "Falta $f (compila antes: scripts/build.sh --room $ROOM)" >&2; exit 1; }
done

rm -rf "$OUT"
mkdir -p "$STAGING/rom" "$STAGING/assets" "$STAGING/archive" "$WORK"

# Novedades primero: es lo más barato que puede fallar.
bash "$LEGACY/scripts/build-release-notes.sh" "$OUT/NOTAS.md" "$ID-v$VERSION" "$VERSION" - -

TITLE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["pack"].get("titleAsset", "assets/maximo.png"))' "$ROOT/rooms/$ROOM/room.json")"
LAUNCHER="$("$ROOT/scripts/get-launcher.sh")"
# Nombres ya conocidos de un equipo real, para localizar las tablas de la ROM (los guarda el lanzador).
KNOWN="$(find "$LAUNCHER/scripts/names-es-known" -name "$ID-*.json" | sort -V | tail -1)"
# Un juego recién portado aún no tiene el suyo: vale el de Steven (misma base, mismos números y nombres; el extractor
# falla si alguno no coincide con la ROM).
[ -n "$KNOWN" ] || KNOWN="$(find "$LAUNCHER/scripts/names-es-known" -name "dailysteven-*.json" | sort -V | tail -1)"

gzip -9 -n -c "$BUILD/rom.gba" > "$STAGING/rom/dailymaximo.gba.gz"
cp "$LEGACY/web/game/maximo.png" "$STAGING/$TITLE"
cp "$LEGACY/content/licenses.txt" "$STAGING/licenses.txt"
python3 "$ROOT/scripts/pack-symbols.py" "$BUILD/rom.gba" "$BUILD/rom.elf" "$BUILD/charmap.txt" "$STAGING/archive/symbols.json"
if [ "$HAS_EN" = 1 ]; then
  gzip -9 -n -c "$BUILD/rom-en.gba" > "$STAGING/rom/dailymaximo-en.gba.gz"
  python3 "$ROOT/scripts/pack-symbols.py" "$BUILD/rom-en.gba" "$BUILD/rom-en.elf" "$BUILD/charmap-en.txt" "$STAGING/archive/symbols-en.json"
fi
python3 -I "$LAUNCHER/scripts/extract-expansion-names.py" "$BUILD/rom.gba" "$STAGING/archive/symbols.json" "$KNOWN" \
  "$GAME/include/constants" "$WORK/names-table.json"
node "$ROOT/scripts/pack-names.mjs" "$LAUNCHER" "$WORK/names-table.json" "$STAGING/archive/names-es.json"
COMMIT="$(git -C "$ROOT" rev-parse --short=12 HEAD 2>/dev/null || true)"
python3 "$ROOT/scripts/gen-room-config.py" "$ROOM" --manifest "$STAGING/game.manifest.json" --version "$VERSION" \
  ${COMMIT:+--rooms-commit "$COMMIT"}

make_zip
rm -rf "$WORK"
echo "Pack listo en $OUT"
