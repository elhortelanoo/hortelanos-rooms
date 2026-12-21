#!/usr/bin/env python3
"""archive/symbols.json de un pack v2, leído del ELF y de la ROM recién compilados.

    scripts/pack-symbols.py <rom.gba> <rom.elf> <charmap.txt> <salida.json>

Es lo que hace gen-archive-assets.py de la room más gBattleResults, obligatorio en v2 (turnos del historial).
"""
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

EWRAM = (0x02000000, 0x02040000)
IWRAM = (0x03000000, 0x03008000)
# símbolo del ELF -> (clave en symbols.json, tamaño esperado o None, zona de RAM)
SYMBOLS = {
    "gParties": ("gPlayerParty", 2400, EWRAM),
    "gPartiesCount": ("gPlayerPartyCount", 4, EWRAM),
    "gDailyMaxArchive": ("gDailyMaxArchive", 1300, EWRAM),
    "gBattleResults": ("gBattleResults", None, IWRAM),
}


def main() -> None:
    if len(sys.argv) != 5:
        raise SystemExit("uso: pack-symbols.py <rom.gba> <rom.elf> <charmap.txt> <salida.json>")
    rom, elf, charmap_path, out = map(Path, sys.argv[1:5])
    listing = subprocess.check_output(["arm-none-eabi-nm", "-S", str(elf)], text=True)
    found = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) != 4 or fields[-1] not in SYMBOLS:
            continue
        address, size, name = int(fields[0], 16), int(fields[1], 16), fields[-1]
        key, expected, (low, high) = SYMBOLS[name]
        if (expected is not None and size != expected) or not low <= address <= high - size:
            raise SystemExit(f"pack-symbols: layout de RAM inesperado: {line}")
        found[key] = address
    missing = [key for key, _, _ in SYMBOLS.values() if key not in found]
    if missing:
        raise SystemExit(f"pack-symbols: faltan símbolos en el ELF: {missing}")

    charmap = {}
    for line in charmap_path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^('(?:[^'\\]|\\.)+')\s*=\s*([0-9A-F]{2})(?:\s|$)", line)
        if match and int(match[2], 16) < 0xFA:
            charmap.setdefault(str(int(match[2], 16)), ast.literal_eval(match[1]))

    data = {"format": "steven-expansion-v1", "romSha256": hashlib.sha256(rom.read_bytes()).hexdigest(),
            **{key: found[key] for key, _, _ in SYMBOLS.values()}, "charmap": charmap}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"pack-symbols: {out} (gBattleResults 0x{found['gBattleResults']:08x})")


if __name__ == "__main__":
    main()
