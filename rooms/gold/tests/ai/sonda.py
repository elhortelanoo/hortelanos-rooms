#!/usr/bin/env python3
"""Monta la sonda de IA: compila sonda_original.c o sonda_motor.c y la coloca al final de una COPIA de la ROM, junto a
las situaciones. Solo cambia dos puntos de la copia: el arranque salta a la sonda y el generador de números al azar
pasa a ser una lista fija. La IA que se ejecuta es la de la ROM, sin tocar."""
from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES, BLOB = 0x09800000, 0x09F00000
MAGIC = 0x534F4E44
MON = struct.Struct("<II6H4B2B2x")
CASE = struct.Struct("<" + f"{9 * MON.size}s" + "I2I2I2I" + "2H2H2H2H8H" + "3H" + "16B" + "10B" + "8B" + "B3x" + "0I")
CASE_SIZE = (CASE.size + 3) & ~3
RESULT = struct.Struct("<4B4H4b")
BATCH = 2500  # Los resultados se guardan en la memoria del juego: no caben muchos más.
FLAGS = ["-mthumb", "-mthumb-interwork", "-mabi=apcs-gnu", "-mtune=arm7tdmi", "-march=armv4t", "-mlong-calls", "-O2",
         "-ffreestanding", "-fno-builtin", "-w", "-iquote", "include", "-DMODERN=1"]
KINDS = {
    "original": ("sonda_original.c", ["-DFIRERED", "-DREVISION=0", "-DENGLISH"], "Random"),
    "motor": ("sonda_motor.c", ["-DFIRERED", "-DTESTING=0", "-std=gnu17"], "Random32"),
}
BOOT = "CB2_InitCopyrightScreenAfterBootup"


def symbols(elf: Path, prefix: str) -> dict[str, int]:
    out = subprocess.run([prefix + "nm", str(elf)], check=True, capture_output=True, text=True).stdout
    return {p[2]: int(p[0], 16) for p in (line.split() for line in out.splitlines()) if len(p) == 3}


def jump(rom: bytearray, address: int, target: int) -> None:
    """Salto Thumb largo al principio de una función: ldr r3, [pc] / bx r3 / dirección."""
    offset = (address & ~1) - 0x08000000
    code = struct.pack("<HHI", 0x4B00, 0x4718, target | 1)
    if offset % 4:
        code = struct.pack("<H", 0x46C0) + code
    rom[offset:offset + len(code)] = code


def build(rom_path: str, elf_path: str, game: str, kind: str, cases: list[bytes], engine_ai: bool = False,
          prefix: str = "arm-none-eabi-") -> tuple[bytes, int]:
    """Devuelve la ROM con la sonda y la dirección de su bloque de estado. engine_ai: sin la IA de Rojo Fuego."""
    source, defines, rng = KINDS[kind]
    syms = symbols(Path(elf_path), prefix)
    with tempfile.TemporaryDirectory() as tmp:
        obj, elf, raw = (str(Path(tmp) / n) for n in ("s.o", "s.elf", "s.bin"))
        score = ["-DSONDA_SCORE=((s8 *)%#x)" % (syms["sAi"] + 17)] if kind == "motor" else []
        subprocess.run([prefix + "gcc", *FLAGS, *defines, *score, "-I", str(HERE), "-c", str(HERE / source), "-o", obj], check=True, cwd=game)
        subprocess.run([prefix + "ld", "-Ttext", hex(BLOB), "-e", "SondaMain", "-R", str(Path(elf_path).resolve()), obj, "-o", elf,
                        subprocess.run([prefix + "gcc", "-mthumb", "-print-libgcc-file-name"], check=True, capture_output=True, text=True).stdout.strip()],
                       check=True)
        subprocess.run([prefix + "objcopy", "-O", "binary", elf, raw], check=True)
        blob, mine = Path(raw).read_bytes(), symbols(Path(elf), prefix)
    rom = bytearray(Path(rom_path).read_bytes())
    rom += b"\xff" * (0x02000000 - len(rom))
    jump(rom, syms[BOOT], mine["SondaMain"])
    jump(rom, syms[rng], mine["SondaRandom"])
    if engine_ai:
        offset = (syms["FrAi_IsActive"] & ~1) - 0x08000000
        rom[offset:offset + 4] = struct.pack("<HH", 0x2000, 0x4770)  # return FALSE
    data = struct.pack("<I", len(cases)) + b"".join(c.ljust(CASE_SIZE, b"\0") for c in cases)
    if CASES + len(data) > BLOB:
        raise SystemExit("demasiadas situaciones para una sola ROM")
    for address, content in ((CASES, data), (BLOB, blob)):
        rom[address - 0x08000000:address - 0x08000000 + len(content)] = content
    return bytes(rom), syms["gStringVar4"]


def solve(rom_path: str, elf_path: str, game: str, kind: str, cases: list[bytes], seconds: int = 900) -> list[tuple]:
    """Lo que decide esa ROM en cada situación. mGBA sin ventana, con el arranque de rom_dump.py."""
    if len(cases) > BATCH:
        return [r for i in range(0, len(cases), BATCH) for r in solve(rom_path, elf_path, game, kind, cases[i:i + BATCH], seconds)]
    os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp(prefix="sin-escritorio-")  # Nunca en el escritorio.
    sys.path.insert(0, str(HERE.parent / "teams"))
    import rom_dump

    rom, state = build(rom_path, elf_path, game, kind, cases)
    with rom_dump.Rom.running(None, rom) as gdb:
        for _ in range(seconds):
            gdb.cont()
            time.sleep(1)
            gdb.interrupt()
            magic, results, count = (int.from_bytes(gdb.mem(state + o, 4), "little") for o in (0, 4, 8))
            if magic == MAGIC and count == len(cases):
                raw = gdb.mem(results, count * RESULT.size)
                return [RESULT.unpack_from(raw, i * RESULT.size) for i in range(count)]
    raise SystemExit("la sonda no termina")
