#!/usr/bin/env python3
"""Banco dorado de equipos de Daily Gold: el de test_golden.py (mismas 365 fechas x 2 modos que las otras rooms), con la
semilla «dailyoro:AAAA-MM-DD» y sus archivos (tests/golden/gold-<modo>.json).

uso:  python3 tests/teams/test_banco.py ROM ELF [las opciones de test_golden.py]

Además comprueba las reglas en todo el banco: especies 1-386 sin repetir, un legendario como mucho, nivel 100, objeto,
IV y EV. «companero» es siempre el mismo: Gold no tiene compañero.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# mGBA nunca en el escritorio: sin este cambio, si no ve la pantalla virtual, Qt busca la de WSLg en XDG_RUNTIME_DIR.
os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp(prefix="sin-escritorio-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rom_dump as R  # noqa: E402

LEGENDARIES = {144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, *range(377, 387)}


def daily_seed(date: str) -> int:
    """FNV-1a de «dailyoro:AAAA-MM-DD», como el lanzador."""
    h = 0x811C9DC5
    for byte in f"dailyoro:{date}".encode():
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h or 1


R.daily_seed = daily_seed  # test_golden.py pide la semilla a rom_dump: con esto usa la de Gold.
import test_golden as G  # noqa: E402

G.ROOM = "gold"


def rule_errors(entry: dict, mode: str) -> list[str]:
    out = []
    species = [m[0] for m in entry["equipo"]]
    if len(set(species)) != 6 or not all(1 <= s <= 386 for s in species):
        out.append(f"especies {species}")
    if sum(s in LEGENDARIES for s in species) > 1:
        out.append(f"más de un legendario {species}")
    for sp, moves, item, _ability, _nature, ivs, evs, level, _pid in entry["equipo"]:
        if level != 100 or not item or not any(moves) or not all(0 <= m <= 354 for m in moves):
            out.append(f"especie {sp}: nivel {level}, objeto {item}, movimientos {moves}")
        if not all((31 if mode == "lloron" else 25) <= iv <= 31 for iv in ivs) or sum(evs) > 510 or max(evs) > 252:
            out.append(f"especie {sp}: IV {ivs}, EV {evs}")
    return out


def main() -> int:
    code = G.main()
    bad = 0
    for mode in G.MODES:
        for entry in json.loads(G.golden_path(mode).read_text(encoding="utf-8"))["fechas"]:
            for problem in rule_errors(entry, mode):
                print(f"FALLA [{mode}] {entry['fecha']}: {problem}")
                bad += 1
    print("reglas de los equipos del banco:", "FALLA" if bad else "OK")
    return 1 if code or bad else 0


if __name__ == "__main__":
    sys.exit(main())
