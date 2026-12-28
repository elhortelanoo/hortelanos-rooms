#!/usr/bin/env python3
"""Daily Red: 20 fechas por modo leídas DOS veces de la ROM de pruebas; las dos lecturas tienen que ser idénticas.

uso:  python3 tests/teams/test_fechas.py ROM ELF [--modo daily|lloron] [--parte I/N] [--con-partida K] [--salida F.json]

Todavía no hay banco dorado de Red (lo decide Javier): esto solo demuestra que el equipo depende únicamente de la fecha y
del modo. Fechas y formato son los de test_golden.py (la muestra fija de la CI), con la semilla «dailyred:AAAA-MM-DD».
Además comprueba las reglas de cada equipo: especies 1-386 sin repetir, legendarios ≤ 1, nivel 100, objeto, IV y EV.
  --parte I/N      solo las fechas de esa parte (para repartir el trabajo)
  --con-partida K  K fechas arrancando la partida de verdad: mismo equipo que el lote
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

# mGBA nunca en el escritorio: sin este cambio, si no ve la pantalla virtual, Qt busca la de WSLg en XDG_RUNTIME_DIR.
os.environ["XDG_RUNTIME_DIR"] = tempfile.mkdtemp(prefix="sin-escritorio-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rom_dump as R  # noqa: E402

PREFIX = "dailyred:"
LEGENDARIES = {144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, *range(377, 387)}


def daily_seed(date: str) -> int:
    """FNV-1a de «dailyred:AAAA-MM-DD», como el lanzador."""
    h = 0x811C9DC5
    for byte in f"{PREFIX}{date}".encode():
        h = ((h ^ byte) * 0x01000193) & 0xFFFFFFFF
    return h or 1


R.daily_seed = daily_seed  # test_golden.py pide la semilla a rom_dump: con esto usa la de Red
import test_golden as G  # noqa: E402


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
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("elf")
    ap.add_argument("--modo", choices=list(G.MODES))
    ap.add_argument("--parte", default="1/1")
    ap.add_argument("--con-partida", type=int, default=0)
    ap.add_argument("--salida")
    args = ap.parse_args()
    part, parts = map(int, args.parte.split("/"))

    rom = R.Rom(args.rom, args.elf)
    all_days = G.dates(G.DAYS)
    days = [all_days[i] for i in G.pick_sample({"fechas": all_days})][part - 1::parts]
    bad, result = 0, {}
    for name, mode in G.MODES.items():
        if args.modo and name != args.modo:
            continue
        first, second = ([G.read_day(rom, d, mode) for d in days] for _ in range(2))
        for a, b in zip(first, second):
            problems = [] if a == b else ["las dos lecturas son distintas"]
            problems += rule_errors(a, name)
            for p in problems:
                print(f"FALLA [{name}] {a['fecha']}: {p}")
            bad += bool(problems)
        for date in days[:args.con_partida]:
            g = rom.dump_game(daily_seed(date), mode)
            if G.entry(date, g) != first[days.index(date)]:
                print(f"FALLA [{name}] {date}: la partida de verdad no da lo mismo que el lote")
                bad += 1
            else:
                print(f"[{name}] {date}: la partida de verdad da lo mismo que el lote")
        result[name] = first
        print(f"[{name}] {len(days)} fechas x 2 lecturas", flush=True)
    if args.salida:
        Path(args.salida).write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")
    print("test_fechas (red):", "FALLA" if bad else "OK, las dos lecturas son idénticas")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
