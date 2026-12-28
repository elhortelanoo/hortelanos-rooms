#!/usr/bin/env python3
"""ROM de Daily Gold lista para jugar un día concreto en cualquier emulador (lo mismo que escribe el lanzador).

uso:  python rooms/gold/tools/rom_de_un_dia.py build/gold/rom.gba 2026-12-28 [daily|lloron]
"""
import sys
from pathlib import Path

rom, day, mode = Path(sys.argv[1]), sys.argv[2], (sys.argv[3:] or ["daily"])[0]
data = bytearray(rom.read_bytes())
at = data.index(b"DAILYMAX-CONF-V1") + 16
seed = 0x811C9DC5
for byte in f"dailyoro:{day}".encode("ascii"):
    seed = ((seed ^ byte) * 0x01000193) & 0xFFFFFFFF
data[at:at + 4] = (seed or 1).to_bytes(4, "little")
data[at + 8] = 1
data[at + 9] = ["daily", "lloron"].index(mode)
out = rom.with_name(f"gold-{day}-{mode}.gba")
out.write_bytes(data)
print(out)
