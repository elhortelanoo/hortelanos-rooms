#!/usr/bin/env python3
"""Comprueba de forma INDEPENDIENTE las reglas del equipo del jugador sobre equipos generados por el juego.

  PATH=.toolchain/arm-none-eabi/bin:$PATH python3 tests/teams/verify_teams.py equipos.txt [pokeemerald-expansion]
      [--show N]          imprime los N primeros equipos
      [--sample]          el archivo es una muestra grande: exige además proporciones y variedad esperadas

`equipos.txt` lo crea tests/teams/dump_teams.py (equipos que devuelve el propio juego). Este script NO usa el código
del generador: las reglas están escritas aquí y los datos salen de la referencia de Platino
(tests/reference/platinum_learnsets.json), de las habilidades de Platino y de la ROM compilada (que antes se coteja).

  1. 6 especies distintas de 1-493; como máximo 1 de los 34 legendarios.
  2. Suma de estadísticas base >= 2700 (salvo que la réplica agote los 1000 intentos).
  3. Las seis especies, en orden, son las de la réplica tools/simulate_bst.py para esa semilla.
  4. Nivel 100, PS al máximo, habilidad de la especie en Platino.
  5. Movimientos: min(4, posibles) DISTINTOS, todos de la lista por nivel o MT/MO de su propia especie en Platino, con
     PP, y al menos uno de daño si la especie tiene alguno.
  6. IV de 25 a 31.
  7. EV 252 / 252 / 6 en las dos mejores estadísticas ÚTILES (Ataque y At. Esp. solo cuentan si algún movimiento los
     usa, según su CATEGORÍA) y los 6 restantes en PS (o en la tercera mejor si PS ya es una de las dos).
  8. Objeto: uno de los 24 fijos, el potenciador del tipo de uno de sus ataques, Cinta Fuerte si tiene algún ataque
     físico o Gafas Especiales si tiene alguno especial. Nunca otro.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
import engine_data  # noqa: E402
import simulate_bst  # noqa: E402

MIN_BST = 2700
LEGENDARIES = set(simulate_bst.LEGENDARIES_GEN3) | set(range(480, 489)) | set(range(490, 494))
FIXED_ITEMS = """LEFTOVERS SHELL_BELL CHOICE_BAND QUICK_CLAW KINGS_ROCK SCOPE_LENS BRIGHT_POWDER FOCUS_BAND WHITE_HERB
MENTAL_HERB LUM_BERRY SITRUS_BERRY CHESTO_BERRY LIECHI_BERRY SALAC_BERRY PETAYA_BERRY LIFE_ORB CHOICE_SPECS
CHOICE_SCARF FOCUS_SASH EXPERT_BELT WIDE_LENS RAZOR_CLAW CUSTAP_BERRY""".split()
TYPE_ITEMS = {"NORMAL": "SILK_SCARF", "FIGHTING": "BLACK_BELT", "FLYING": "SHARP_BEAK", "POISON": "POISON_BARB",
              "GROUND": "SOFT_SAND", "ROCK": "HARD_STONE", "BUG": "SILVER_POWDER", "GHOST": "SPELL_TAG",
              "STEEL": "METAL_COAT", "FIRE": "CHARCOAL", "WATER": "MYSTIC_WATER", "GRASS": "MIRACLE_SEED",
              "ELECTRIC": "MAGNET", "PSYCHIC": "TWISTED_SPOON", "ICE": "NEVER_MELT_ICE", "DRAGON": "DRAGON_FANG",
              "DARK": "BLACK_GLASSES"}
# Movimientos de daño cuyo daño NO depende del Ataque ni del At. Esp. de quien los usa.
NO_STAT = {f"MOVE_{m}" for m in """GUILLOTINE HORN_DRILL FISSURE SHEER_COLD SONIC_BOOM DRAGON_RAGE SEISMIC_TOSS
NIGHT_SHADE PSYWAVE SUPER_FANG ENDEAVOR BIDE COUNTER MIRROR_COAT METAL_BURST BEAT_UP""".split()}
# Atacan, pero no con el tipo de sus datos: no piden potenciador.
NO_TYPE_BOOST = {"MOVE_HIDDEN_POWER", "MOVE_NATURAL_GIFT"}
# Es de estado, pero llama a un ataque: cuenta como movimiento de daño.
CALLS_ATTACK = {"MOVE_NATURE_POWER"}
HP, ATK, DEF, SPE, SPA, SPD = range(6)
PRIORITY = [ATK, SPA, SPE, HP, DEF, SPD]  # desempates

LINE = re.compile(r"DMT (-?\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+) M ([\d ]+) P ([\d ]+) I ([\d ]+) E ([\d ]+) Z")


def read_dump(path: Path) -> dict[int, list[dict]]:
    teams: dict[int, dict[int, dict]] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        m = LINE.fullmatch(line.strip())
        if not m:
            raise SystemExit(f"verify_teams: línea {number} ilegible: {line[:80]}")
        seed, slot, species, ability, item, level, hp, maxhp = (int(x) for x in m.groups()[:8])
        moves, pp, iv, ev = ([int(x) for x in m.group(i).split()] for i in range(9, 13))
        if [len(moves), len(pp), len(iv), len(ev)] != [4, 4, 6, 6]:
            raise SystemExit(f"verify_teams: línea {number} incompleta")
        team = teams.setdefault(seed & 0xFFFFFFFF, {})
        if slot in team:
            raise SystemExit(f"verify_teams: línea {number}: hueco repetido")
        team[slot] = {"species": species, "ability": ability, "item": item, "level": level, "hp": hp,
                      "maxhp": maxhp, "moves": moves, "pp": pp, "iv": iv, "ev": ev}
    return {seed: [mons.get(i) for i in range(6)] for seed, mons in teams.items()}


class Data:
    def __init__(self, game: Path):
        self.ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))
        self.species = {row["id"]: (name, row) for name, row in self.ref["especies"].items()}
        self.move = {row["id"]: (name, row) for name, row in self.ref["movimientos"].items()}
        self.machines = {code: self.ref["movimientos"][name]["id"] for code, name in self.ref["maquinas"].items()}
        abilities = json.loads((ROOT / "data/gen4/species_abilities.json").read_text(encoding="utf-8"))["species"]
        self.abilities = {int(k): set(v["abilities"]) - {0} for k, v in abilities.items()}
        c = engine_data.constants(game)
        self.item = {name: c["items"][f"ITEM_{name}"] for name in
                     FIXED_ITEMS + list(TYPE_ITEMS.values()) + ["MUSCLE_BAND", "WISE_GLASSES", "GRISEOUS_ORB"]}
        self.item_name: dict[int, str] = {}
        for name, value in c["items"].items():
            self.item_name.setdefault(value, name[5:])
        self.bst, self.eligible = simulate_bst.engine_stats(game)
        self.rules = simulate_bst.Rules(self.bst, self.eligible, 493, simulate_bst.LEGENDARIES_GEN4, MIN_BST)

    def candidates(self, species: int) -> set[int]:
        row = self.species[species][1]
        return ({self.ref["movimientos"][m]["id"] for _, m in row["nivel"]}
                | {self.machines[code] for code in row["mt"]})

    def damaging(self, move: int) -> bool:
        name, row = self.move[move]
        return row["clase"] != "STATUS" or name in CALLS_ATTACK

    def attack_class(self, move: int) -> str | None:
        """PHYSICAL / SPECIAL si el movimiento usa esa estadística; None si no usa ninguna."""
        name, row = self.move[move]
        return None if row["clase"] == "STATUS" or name in NO_STAT else row["clase"]


def expected_evs(base: list[int], classes: set[str]) -> list[int]:
    usable = {HP, DEF, SPE, SPD}
    if "PHYSICAL" in classes:
        usable.add(ATK)
    if "SPECIAL" in classes:
        usable.add(SPA)
    order = sorted((s for s in PRIORITY if s in usable), key=lambda s: -base[s])  # sorted es estable
    evs = [0] * 6
    evs[order[0]] = evs[order[1]] = 252
    evs[HP if HP not in order[:2] else order[2]] = 6
    return evs


def check_team(data: Data, seed: int, mons: list[dict]) -> list[str]:
    errs: list[str] = []
    if any(m is None for m in mons):
        return ["faltan Pokémon en el volcado"]
    species = [m["species"] for m in mons]
    if len(set(species)) != 6 or any(s not in data.species for s in species):
        return [f"especies no válidas o repetidas {species}"]
    legends = [s for s in species if s in LEGENDARIES]
    if len(legends) > 1:
        errs.append(f"{len(legends)} legendarios: {legends}")
    expected, _, exhausted = simulate_bst.pick_team(seed, data.rules)
    if species != expected:
        errs.append(f"especies {species} y la réplica da {expected}")
    total = sum(sum(data.species[s][1]["base"]) for s in species)
    if total < MIN_BST and not exhausted:
        errs.append(f"suma base {total} < {MIN_BST}")

    for m in mons:
        sid = m["species"]
        name, row = data.species[sid]
        name = name[8:]
        used = [x for x in m["moves"] if x]
        cand = data.candidates(sid)
        if m["level"] != 100 or m["hp"] != m["maxhp"] or not m["maxhp"]:
            errs.append(f"{name}: nivel {m['level']}, PS {m['hp']}/{m['maxhp']}")
        if m["ability"] not in data.abilities[sid]:
            errs.append(f"{name}: habilidad {m['ability']} que no es suya ({sorted(data.abilities[sid])})")
        if len(used) != len(set(used)):
            errs.append(f"{name}: movimientos repetidos {used}")
        if len(used) != min(4, len(cand)) or m["moves"][:len(used)] != used:
            errs.append(f"{name}: lleva {len(used)} movimientos y debía llevar {min(4, len(cand))}")
        bad = [x for x in used if x not in cand]
        for x in bad:
            errs.append(f"{name}: {data.move.get(x, (x,))[0]} no sale de su lista por nivel ni de sus MT/MO")
        if any(m["pp"][i] == 0 for i, x in enumerate(m["moves"]) if x):
            errs.append(f"{name}: un movimiento sin PP")
        if any(x not in data.move for x in used):
            continue
        if used and not any(map(data.damaging, used)) and any(map(data.damaging, cand)):
            errs.append(f"{name}: ningún movimiento de daño y su especie tiene")
        if any(not 25 <= x <= 31 for x in m["iv"]):
            errs.append(f"{name}: IV fuera de 25-31 {m['iv']}")
        classes = {data.attack_class(x) for x in used} - {None}
        want = expected_evs(row["base"], classes)
        if m["ev"] != want:
            errs.append(f"{name}: EV {m['ev']} y la regla da {want}")
        allowed = {data.item[i] for i in FIXED_ITEMS}
        if not any(map(data.damaging, used)):
            allowed.discard(data.item["CHOICE_SCARF"])  # sin ataque de daño no puede llevar el Pañuelo Elección
        for x in used:
            move_name, move = data.move[x]
            if data.attack_class(x) and move_name not in NO_TYPE_BOOST and move["tipo"] in TYPE_ITEMS:
                allowed.add(data.item[TYPE_ITEMS[move["tipo"]]])
        if "PHYSICAL" in classes:
            allowed.add(data.item["MUSCLE_BAND"])
        if "SPECIAL" in classes:
            allowed.add(data.item["WISE_GLASSES"])
        if m["item"] not in allowed:
            errs.append(f"{name}: objeto {data.item_name.get(m['item'], m['item'])} no permitido")
    return errs


def check_sample(data: Data, teams: dict) -> list[str]:
    """Con una muestra grande: que lo nuevo salga de verdad y en las proporciones esperadas."""
    errs = []
    n = len(teams)
    mons = [m for team in teams.values() for m in team if m]
    items = collections.Counter(m["item"] for m in mons)
    species = collections.Counter(m["species"] for m in mons)
    moves = {x for m in mons for x in m["moves"] if x}
    with_legend = sum(1 for team in teams.values() if any(m and m["species"] in LEGENDARIES for m in team))
    share = with_legend / n
    margin = 4 * (0.125 * 0.875 / n) ** 0.5
    if abs(share - 0.125) > margin:
        errs.append(f"equipos con legendario: {share:.2%} (se esperaba 12,5 % ± {margin:.2%})")
    for name in FIXED_ITEMS + list(TYPE_ITEMS.values()) + ["MUSCLE_BAND", "WISE_GLASSES"]:
        if not items[data.item[name]]:
            errs.append(f"{name} no ha salido ni una vez")
    if items[data.item["GRISEOUS_ORB"]]:
        errs.append("ha salido Griseosfera")
    gen4 = sum(v for k, v in species.items() if k >= 387) / len(mons)
    if not 0.12 < gen4 < 0.32:
        errs.append(f"huecos de 4.ª: {gen4:.2%}")
    if len(species) < 450 and n >= 1000:
        errs.append(f"solo han salido {len(species)} especies distintas")
    if not any(x >= 355 for x in moves):
        errs.append("no ha salido ningún movimiento de 4.ª")
    print(f"muestra: {with_legend} equipos con legendario ({share:.2%}); {len(species)} especies y {len(moves)} "
          f"movimientos distintos; {gen4:.2%} de huecos de 4.ª; "
          f"{sum(1 for i in items if items[i])} objetos distintos")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", type=Path)
    ap.add_argument("tree", type=Path, nargs="?", default=ROOT / "pokeemerald-expansion")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--sample", action="store_true")
    args = ap.parse_args()
    data = Data(args.tree.resolve())
    teams = read_dump(args.dump)
    if not teams:
        raise SystemExit("verify_teams: no hay equipos en el archivo")
    problems = []
    for number, (seed, mons) in enumerate(teams.items()):
        errs = check_team(data, seed, mons)
        problems += [f"semilla {seed}: {e}" for e in errs]
        if number < args.show:
            print(f"=== semilla {seed}: {'FALLA' if errs else 'OK'} ===")
            for m in filter(None, mons):
                names = ", ".join(data.move[x][0][5:] for x in m["moves"] if x in data.move)
                print(f"  {data.species[m['species']][0][8:]:<12} {names:<62} @ "
                      f"{data.item_name.get(m['item'], '?'):<14} EV {m['ev']}  IV {m['iv']}")
    if args.sample:
        problems += check_sample(data, teams)
    for p in problems[:40]:
        print("  !!", p)
    print(f"verify_teams: {len(teams)} equipos revisados, {len(problems)} problemas.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
