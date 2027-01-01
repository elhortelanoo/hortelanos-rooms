#!/usr/bin/env python3
"""Reglas del equipo del jugador en los días de evento, sobre el banco dorado (sin emulador).

  python3 tests/teams/check_event_days.py pokeemerald-expansion

El banco lo escribe la ROM (test_golden.py). Aquí las reglas están escritas aparte, sin el código del generador:
  1. Los días de evento del banco son los de overlay/include/dailymax_seed.h.
  2. Salvo el 1 de enero de 2027, llevan un Arceus en el hueco del Pokémon con más suma de estadísticas base (el primero si
     empatan) y los otros cinco son los que tocaban ese día según tools/simulate_bst.py.
  3. Ese Arceus lleva cuatro movimientos distintos de su lista de Platino, al menos uno de daño (en llorón, dos ataques), una
     de las 16 tablas, Multitipo, nivel 100 e IV del modo.
  4. Ningún otro Pokémon del banco lleva una tabla.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import rom_dump as R  # noqa: E402
import verify_teams as V  # noqa: E402

ARCEUS = 493
LLORON_SALT_LINE = "DAILYMAX_LLORON_SEED_SALT"
FIRST = "2027-01-01"   # se jugó antes de que existiera esta regla


def main() -> int:
    game = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "pokeemerald-expansion").resolve()
    data = V.Data(game)
    import engine_data
    items = engine_data.constants(game)["items"]
    plates = {n for k, n in items.items() if k.endswith("_PLATE") and k != "ITEM_PIXIE_PLATE"}
    assert len(plates) == 16, plates
    salt = next(int(w.rstrip("uU"), 0) for f in (ROOT / "overlay/include", game / "include") for p in f.rglob("dailymaximo.h")
                for line in p.read_text(encoding="utf-8").splitlines() if line.startswith("#define " + LLORON_SALT_LINE)
                for w in [line.split()[2]])
    errs: list[str] = []
    checked = 0
    for mode in ("daily", "lloron"):
        days = json.loads((ROOT / f"tests/golden/cintia-{mode}.json").read_text(encoding="utf-8"))["fechas"]
        seeds = {d["fecha"]: R.daily_seed(d["fecha"]) for d in days}
        want = R.seed_decisions(list(seeds.values()))
        rules = data.rules if mode == "daily" else V.simulate_bst.Rules(data.bst, data.eligible, 493,
                                                                         V.simulate_bst.LEGENDARIES_GEN4, 2800)
        for d in days:
            tag = f"{mode} {d['fecha']}"
            seed = seeds[d["fecha"]]
            event = want[seed]["especial"]
            if bool(d["decision"][1]) != event:
                errs.append(f"{tag}: el banco dice evento={d['decision'][1]} y dailymax_seed.h {event}")
            species = [m[0] for m in d["equipo"]]
            base, _, _ = V.simulate_bst.pick_team(seed if mode == "daily" else R.mix_seed(seed ^ salt), rules)
            slot = None
            if event and d["fecha"] != FIRST:
                totals = [data.bst[s] for s in base]
                slot = totals.index(max(totals))
                base = base[:slot] + [ARCEUS] + base[slot + 1:]
                checked += 1
            if species != base:
                errs.append(f"{tag}: especies {species} y debían ser {base}")
                continue
            for i, (sp, moves, item, ability, _, iv, ev, level, _) in enumerate(d["equipo"]):
                if i != slot:
                    if item in plates:
                        errs.append(f"{tag}: el Pokémon {i + 1} lleva una tabla")
                    continue
                attacks = [m for m in moves if data.attack_class(m)]
                classes = {data.attack_class(m) for m in moves} - {None}
                if len(set(moves)) != 4 or not set(moves) <= data.candidates(ARCEUS):
                    errs.append(f"{tag}: movimientos de Arceus {moves}")
                if not any(map(data.damaging, moves)) or (mode == "lloron" and len(attacks) < 2):
                    errs.append(f"{tag}: a Arceus le faltan ataques {moves}")
                if item not in plates or ability not in data.abilities[ARCEUS] or level != 100:
                    errs.append(f"{tag}: Arceus con objeto {item}, habilidad {ability}, nivel {level}")
                if any(not (25 if mode == "daily" else 31) <= x <= 31 for x in iv) or ev != V.expected_evs([120] * 6, classes):
                    errs.append(f"{tag}: Arceus con IV {iv} y EV {ev}")
    for e in errs[:40]:
        print("  !!", e)
    print(f"check_event_days: {checked} equipos con Arceus revisados, {len(errs)} problemas.")
    return 1 if errs or not checked else 0


if __name__ == "__main__":
    sys.exit(main())
