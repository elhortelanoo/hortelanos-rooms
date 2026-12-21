#!/usr/bin/env python3
"""Semilla común: seed.py, seed.mjs y el C de engine/overlay/include/daily_seed.h dan los vectores de shared/seed/vectors.json.

uso: python3 tests/test_seed.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "shared" / "seed"
sys.path.insert(0, str(SEED))
import seed as S  # noqa: E402

V = json.loads((SEED / "vectors.json").read_text(encoding="utf-8"))


def fail(msg: str) -> None:
    sys.exit(f"FALLA: {msg}")


# 1) vectors.json es lo que sale de la implementación de referencia, y tiene la forma que dice seed.md.
if (SEED / "vectors.json").read_text(encoding="utf-8").replace("\r\n", "\n") != S.dump(S.vectors()):
    fail("vectors.json no es el que sale de seed.py (¿se cambió la especificación? entonces cambia la ROM de todas las rooms)")
if V["start"] != "2026-01-01" or V["days"] != 730:
    fail("vectors.json debe cubrir 2026-01-01 .. 2027-12-31")
if set(V["prefixes"]) != {"dailysteven", "dailycintia", "dailyred", "dailygold"} or V["prefixes"]["dailygold"] != "dailyoro:":
    fail("prefijos de las rooms")
print(f"ok  seed.py reproduce vectors.json ({V['days']} fechas x {len(V['seeds'])} rooms x 2 semillas)")

# Valores conocidos (calculados a mano con la definición, no con el código de arriba).
assert S.mix_seed(0) == 0 and S.mix_seed(1) == 0x514E28B7, "MixSeed de 0 y 1 (finalizador de MurmurHash3)"
assert V["seeds"]["dailygold"][0] == 2632944224 and V["seeds"]["dailycintia"][0] == 1090773230, "semilla del 2026-01-01"
assert all(1 <= s <= 0xFFFFFFFF for room in V["seeds"].values() for s in room)
print("ok  valores conocidos")

# 2) seed.mjs
node = shutil.which("node")
if node:
    out = subprocess.run([node, str(SEED / "seed.mjs"), "--check"], capture_output=True, text=True)
    if out.returncode != 0:
        fail(f"seed.mjs: {out.stdout}{out.stderr}")
    print("ok ", out.stdout.strip())
else:
    print("-- sin node: se salta seed.mjs")

# 3) El C de la ROM (la misma cabecera que se copia al juego), con el compilador del sistema.
cc = os.environ.get("CC") or shutil.which("cc") or shutil.which("gcc")
if cc:
    seeds = [s for room in V["seeds"].values() for s in room] + [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF]
    with tempfile.TemporaryDirectory() as d:
        src, exe = Path(d) / "m.c", Path(d) / "m"
        src.write_text('#include <inttypes.h>\n#include <stdio.h>\n#include "daily_seed.h"\n'
                       'int main(void){uint32_t s;while(scanf("%" SCNu32,&s)==1)printf("%" PRIu32 "\\n",DailyMax_MixSeed(s));return 0;}\n')
        subprocess.run([cc, "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "engine" / "overlay" / "include"), str(src), "-o", str(exe)], check=True)
        got = subprocess.run([str(exe)], input="\n".join(map(str, seeds)), capture_output=True, text=True, check=True).stdout.split()
    want = [str(S.mix_seed(s)) for s in seeds]
    if got != want:
        bad = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
        fail(f"DailyMax_MixSeed (C) difiere en la semilla {seeds[bad]}: {got[bad]} y debería ser {want[bad]}")
    print(f"ok  DailyMax_MixSeed (C) igual en {len(seeds)} semillas")
else:
    print("-- sin compilador de C: se salta la comprobación de la cabecera")
