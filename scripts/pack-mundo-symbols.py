#!/usr/bin/env python3
"""symbols/mundo.json del pack de un juego con puente (docs/PROTOCOLO-MUNDO.md), leído del ELF y de la ROM recién compilados.

    scripts/pack-mundo-symbols.py <rom.gba> <rom.elf> <salida.json>

Son direcciones finales. Dónde cae cada campo dentro de gMain y gBattleResults no se escribe a mano: la propia ROM lo
lleva (gHoLMundoLayout y gHoLMundoLayoutInBattle, en hall_of_legends_mundo.c), puesto por el compilador que la hizo.
"""
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

EWRAM = (0x02000000, 0x02040000)
IWRAM = (0x03000000, 0x03008000)
ROM = (0x08000000, 0x0A000000)
NAMES = ("gHoLMundo", "gMain", "gBattleMainFunc", "HandleTurnActionSelectionState", "SetActionsAndBattlersTurnOrder",
         "gBattleResults", "gRngValue", "gBattleMons", "gBattleOutcome", "gHoLMundoLayout", "gHoLMundoLayoutInBattle")


def fail(message: str) -> None:
    raise SystemExit(f"pack-mundo-symbols: {message}")


def read_symbols(elf: Path) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for line in subprocess.check_output(["arm-none-eabi-nm", "-S", str(elf)], text=True).splitlines():
        fields = line.split()
        if len(fields) != 4 or fields[-1] not in NAMES:
            continue
        if fields[-1] in found:  # dos estáticas con el mismo nombre: no se sabría cuál es
            fail(f"{fields[-1]} aparece dos veces en el ELF")
        found[fields[-1]] = (int(fields[0], 16), int(fields[1], 16))
    missing = [name for name in NAMES if name not in found]
    if missing:
        fail(f"faltan símbolos en el ELF: {missing}")
    return found


def main() -> None:
    if len(sys.argv) != 4:
        fail("uso: pack-mundo-symbols.py <rom.gba> <rom.elf> <salida.json>")
    rom_path, elf, out = map(Path, sys.argv[1:4])
    rom = rom_path.read_bytes()
    found = read_symbols(elf)

    def address(name: str, zone: tuple[int, int], offset: int = 0) -> int:
        start, size = found[name]
        if not zone[0] <= start + offset < zone[1] or offset >= max(size, 1):
            fail(f"{name}+{offset}: dirección inesperada (0x{start:08x}, {size} bytes)")
        return start + offset

    def in_rom(name: str) -> bytes:
        start, size = found[name]
        data = rom[start - ROM[0]:start - ROM[0] + size]
        if not ROM[0] <= start < ROM[1] or len(data) != size:
            fail(f"{name} no está en la ROM")
        return data

    frame, keys, turn = struct.unpack("<III", in_rom("gHoLMundoLayout"))
    flags = [(i, byte) for i, byte in enumerate(in_rom("gHoLMundoLayoutInBattle")) if byte]
    if len(flags) != 1 or flags[0][1] != 2:  # la web mira ese byte con la máscara 2
        fail(f"gMain.inBattle no es el bit 1 de un byte: {flags}")

    addresses = {
        "mundo": address("gHoLMundo", EWRAM),
        "frame": address("gMain", IWRAM, frame),
        "heldKeys": address("gMain", IWRAM, keys),
        "inBattle": address("gMain", IWRAM, flags[0][0]),
        "mainFunc": address("gBattleMainFunc", IWRAM),
        "choose": address("HandleTurnActionSelectionState", ROM) | 1,     # como se guarda en gBattleMainFunc: Thumb
        "chosen": address("SetActionsAndBattlersTurnOrder", ROM) | 1,
        "turn": address("gBattleResults", IWRAM, turn),
        "rng": address("gRngValue", IWRAM),
        "battleMons": address("gBattleMons", EWRAM),
        "outcome": address("gBattleOutcome", EWRAM),
    }
    data = {"format": "mundo-v1", "romSha256": hashlib.sha256(rom).hexdigest(), "addresses": addresses}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"pack-mundo-symbols: {out} (mundo 0x{addresses['mundo']:08x})")


if __name__ == "__main__":
    main()
