#!/usr/bin/env python3
"""La IA de GOLD decide lo mismo que la de Daily Gold 0.1.18 (Rojo Fuego): cuándo cambia y a quién, qué ataque usa y a
quién saca tras una derrota.

uso:  python3 tests/ai/test_ia.py ROM ELF --expansion pokeemerald-expansion

casos.json.gz trae las situaciones (casos.py) y lo que decidió en ellas la ROM original, con el mismo azar. Aquí la ROM
nueva resuelve las mismas (sonda.py) y tiene que coincidir todo, incluidas las puntuaciones de los ataques y los números
al azar que gasta. Usa mGBA sin ventana, como test_golden.py.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import sys
from pathlib import Path

import sonda

HERE = Path(__file__).resolve().parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("elf")
    ap.add_argument("--expansion", required=True)
    args = ap.parse_args()

    data = json.loads(gzip.decompress((HERE / "casos.json.gz").read_bytes()))
    names, blob = data["nombres"], base64.b64decode(data["casos"])
    want = [tuple(r) for r in data["original"]]
    cases = [blob[i:i + sonda.CASE.size] for i in range(0, len(blob), sonda.CASE.size)]
    assert len(names) == len(cases) == len(want)
    got = sonda.solve(args.rom, args.elf, args.expansion, "motor", cases)
    count = len(got)
    bad = [i for i in range(count) if got[i] != want[i]]
    for i in bad[:20]:
        print(f"FALLA {names[i]} (caso {i}): original {want[i]}, ahora {got[i]}")
    switches = sum(r[0] != 6 for r in want)
    print(f"test_ia: {count - len(bad)}/{count} situaciones iguales al original ({switches} con cambio de Pokémon)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
