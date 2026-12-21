#!/usr/bin/env python3
"""Pide al PROPIO JUEGO los equipos de muchas semillas y los guarda en texto para tests/teams/verify_teams.py.

Escribe una prueba temporal en el árbol de la expansion que llama a DailyMax_GenerateTeam con cada semilla, la ejecuta
con el emulador sin pantalla del sistema de pruebas (make check) y recoge lo que imprime. La prueba temporal se borra
al terminar. Usa el mismo código del generador que la ROM (compilado para la ROM de pruebas del motor).

  python3 tests/teams/dump_teams.py --days 2000 -o equipos.txt            semillas diarias desde --since
  python3 tests/teams/dump_teams.py --seeds 1,2,900100 -o equipos.txt     semillas concretas
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "pokeemerald-expansion"
sys.path.insert(0, str(ROOT / "tools"))
from simulate_bst import daily_seed  # noqa: E402

TEMPLATE = """// TEMPORAL: lo escribe y lo borra tests/teams/dump_teams.py.
#include "global.h"
#include "test/test.h"
#include "dailymaximo.h"
#include "pokemon.h"

static const u32 sDumpSeeds[] = {
%(seeds)s
};

static void DumpSeeds(u32 first, u32 count)
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    u32 n, i;

    for (n = first; n < first + count && n < ARRAY_COUNT(sDumpSeeds); n++)
    {
        u32 rng = sDumpSeeds[n];

        DailyMax_GenerateTeam(party, &rng);
        for (i = 0; i < PARTY_SIZE; i++)
        {
            struct Pokemon *m = &party[i];

            Test_MgbaPrintf("DMT %%d %%d %%d %%d %%d %%d %%d %%d M %%d %%d %%d %%d P %%d %%d %%d %%d I %%d %%d %%d %%d %%d %%d E %%d %%d %%d %%d %%d %%d Z",
                (int)sDumpSeeds[n], i, GetMonData(m, MON_DATA_SPECIES), GetMonAbility(m),
                GetMonData(m, MON_DATA_HELD_ITEM), GetMonData(m, MON_DATA_LEVEL), GetMonData(m, MON_DATA_HP),
                GetMonData(m, MON_DATA_MAX_HP),
                GetMonData(m, MON_DATA_MOVE1), GetMonData(m, MON_DATA_MOVE2), GetMonData(m, MON_DATA_MOVE3),
                GetMonData(m, MON_DATA_MOVE4),
                GetMonData(m, MON_DATA_PP1), GetMonData(m, MON_DATA_PP2), GetMonData(m, MON_DATA_PP3),
                GetMonData(m, MON_DATA_PP4),
                GetMonData(m, MON_DATA_HP_IV), GetMonData(m, MON_DATA_ATK_IV), GetMonData(m, MON_DATA_DEF_IV),
                GetMonData(m, MON_DATA_SPEED_IV), GetMonData(m, MON_DATA_SPATK_IV), GetMonData(m, MON_DATA_SPDEF_IV),
                GetMonData(m, MON_DATA_HP_EV), GetMonData(m, MON_DATA_ATK_EV), GetMonData(m, MON_DATA_DEF_EV),
                GetMonData(m, MON_DATA_SPEED_EV), GetMonData(m, MON_DATA_SPATK_EV), GetMonData(m, MON_DATA_SPDEF_EV));
        }
    }
}
%(tests)s
"""
PER_TEST = 10


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", help="lista separada por comas")
    ap.add_argument("--days", type=int, default=0, help="nº de semillas diarias consecutivas")
    ap.add_argument("--since", type=date.fromisoformat, default=date(2026, 12, 1))
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--log", type=Path, help="guarda la salida completa de la compilación y las pruebas")
    args = ap.parse_args()
    seeds = [int(s) & 0xFFFFFFFF for s in args.seeds.split(",")] if args.seeds else []
    seeds += [daily_seed(args.since + timedelta(days=i)) for i in range(args.days)]
    if not seeds:
        ap.error("indica --seeds o --days")

    rows = "\n".join("    " + " ".join(f"{s}u," for s in seeds[i:i + 6]) for i in range(0, len(seeds), 6))
    tests = "\n".join(f'TEST("DailyCintia dump {n:04d}")\n{{\n    DumpSeeds({n * PER_TEST}, {PER_TEST});\n}}'
                      for n in range((len(seeds) + PER_TEST - 1) // PER_TEST))
    source = GAME / "test/zz_dailycintia_dump.c"
    source.write_text(TEMPLATE % {"seeds": rows, "tests": tests}, encoding="utf-8")
    try:
        for name in ("pokefirered-test.elf", "pokefirered-test-headless.elf"):
            (GAME / name).unlink(missing_ok=True)
        run = subprocess.run(["bash", str(ROOT / "scripts/build.sh"), "check", "TESTS=DailyCintia dump"],
                             capture_output=True, text=True, errors="replace")
    finally:
        source.unlink(missing_ok=True)
        for name in ("pokefirered-test.elf", "pokefirered-test-headless.elf"):
            (GAME / name).unlink(missing_ok=True)
    output = run.stdout + run.stderr
    if args.log:
        args.log.write_text(output, encoding="utf-8")
    lines = sorted(set(re.findall(r"DMT [-\d MPIE]+ Z", output)))
    got = {int(line.split()[1]) & 0xFFFFFFFF for line in lines}
    missing = [s for s in seeds if s not in got]
    if run.returncode or missing or len(lines) != 6 * len(set(seeds)):
        sys.stderr.write(output[-4000:])
        raise SystemExit(f"dump_teams: rc={run.returncode}, {len(lines)} líneas, faltan {len(missing)} semillas")
    order = {s: i for i, s in enumerate(seeds)}
    lines.sort(key=lambda line: (order[int(line.split()[1]) & 0xFFFFFFFF], int(line.split()[2])))
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"dump_teams: {len(set(seeds))} equipos del juego en {args.output}")


if __name__ == "__main__":
    main()
