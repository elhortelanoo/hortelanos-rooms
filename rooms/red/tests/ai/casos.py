#!/usr/bin/env python3
"""Genera situaciones de combate para comparar la IA de RED con la del original: una parte fija (cada motivo de cambio
y la elección tras una derrota) y otra al azar. Cada situación sale dos veces, con los números internos de cada juego.

uso:  python3 casos.py ROM_ORIGINAL ELF_ORIGINAL ARBOL_POKEFIRERED ARBOL_EXPANSION [--azar 900]

Escribe casos.json.gz: las situaciones para el motor y lo que decide en ellas la ROM original. Solo hace falta para
rehacerlas (necesita Daily Red 0.2.3 y su árbol compilado, para los símbolos); la prueba de la CI es test_ia.py."""
from __future__ import annotations

import argparse
import base64
import gzip
import json
import random
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from sonda import CASE, FLAGS, KINDS, MON, solve

HEADERS = ("abilities", "items", "moves", "species")
ITEMS = """NONE LEFTOVERS CHOICE_BAND QUICK_CLAW BRIGHT_POWDER LIGHT_BALL THICK_CLUB MACHO_BRACE LUM_BERRY CHESTO_BERRY
SITRUS_BERRY FIGY_BERRY MYSTIC_WATER CHARCOAL MAGNET MIRACLE_SEED TWISTED_SPOON SOFT_SAND HARD_STONE SILK_SCARF
DRAGON_FANG BLACK_BELT FOCUS_BAND SCOPE_LENS SHELL_BELL KINGS_ROCK WHITE_HERB STARF_BERRY SEA_INCENSE LAX_INCENSE""".split()
SEEN_ITEMS = [0, 0, 0, 1, 3, 9, 12, 22, 24, 29, 43, 45, 65]
SEEDS = [random.Random(i).getrandbits(32) for i in range(24)]
STATUS1 = [1, 3, 8, 16, 32, 64, 128, 128 | 0x300]
STATUS2 = [3, 1 << 28, 1 << 26, 1 << 20, 1 << 29, 1 << 16, 1 << 27, 1 << 24, 1 << 31, 3 << 13]
STATUS3 = [1 << 2, 1 << 5, 1 << 9, 1 << 10, 1 << 11, 1 << 13, 1 << 16, 1 << 17]
SIDE = [1, 2, 1 << 4, 1 << 5, 1 << 6, 1 << 8]
ABSENT = {"UNOWN"}  # Sus letras son especies distintas en cada motor y no están en ningún equipo con más de un ataque.


def values(game: str, names: list[str], defines: list[str], prefix: str) -> dict[str, int]:
    code = '#include "global.h"\n' + "".join(f'#include "constants/{h}.h"\n' for h in HEADERS)
    code += "const unsigned int v[] = {" + ",".join(names) + "};\n"
    with tempfile.TemporaryDirectory() as tmp:
        c, o, b = (str(Path(tmp) / n) for n in ("v.c", "v.o", "v.bin"))
        Path(c).write_text(code)
        subprocess.run([prefix + "gcc", *FLAGS, *defines, "-c", c, "-o", o], check=True, cwd=game)
        subprocess.run([prefix + "objcopy", "-O", "binary", "-j", ".rodata", o, b], check=True)
        return dict(zip(names, struct.unpack(f"<{len(names)}I", Path(b).read_bytes())))


class Mon:
    def __init__(self, species="NONE", moves=(), item="NONE", hp=100, status=0, ability=0, personality=0, pp=(10, 10, 10, 10)):
        self.species, self.moves, self.item, self.hp = species, list(moves), item, hp
        self.status, self.ability, self.personality, self.pp = status, ability, personality, list(pp)




def read_red(party: Path) -> list[tuple[str, str, str]]:
    team, mon = [], None
    for line in party.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^(\w[\w ]*?) \([MF]\) @ (.+)$", line):
            mon = [m[1], m[2], []]
            team.append(mon)
        elif mon and (m := re.match(r"^- (.+)$", line)):
            mon[2].append(m[1])
    code = lambda s: s.strip().upper().replace(" ", "_").replace("-", "_")
    return [(code(s), code(i), " ".join(code(x) for x in mv)) for s, i, mv in team]


class Case:
    def __init__(self, player, foe, **kw):
        self.player, self.foe = player, foe
        self.f = dict(seed=1, status2=[0, 0], status3=[0, 0], side=[0, 0], lastMoves=[0, 0], disabled=[0, 0], encored=[0, 0],
                      usedItem=["NONE", "NONE"], usedMoves=[0] * 8, lastLanded=0, currentMove=0, turnRandom=0xFFFF,
                      stages=[[6] * 8, [6] * 8], firstTurn=[0, 0], stockpile=[0, 0], protectUses=[0, 0], taunt=[0, 0],
                      flashFire=[0, 0], playerActive=0, foeActive=0, weather=0, turn=3, perishTimer=0, lastHitBy=0,
                      seenAbility=0, seenItem=0)
        assert set(kw) <= set(self.f), kw
        self.f.update(kw)

    def pack(self, v: dict[str, int]) -> bytes:
        def mv(x):
            return x if isinstance(x, int) else v["MOVE_" + x]

        def mon(m: Mon) -> bytes:
            moves = [mv(x) for x in m.moves] + [0] * (4 - len(m.moves))
            pp = [p if x else 0 for x, p in zip(moves, m.pp)]
            return MON.pack(m.personality, m.status, v["SPECIES_" + m.species], v["ITEM_" + m.item], *moves, *pp, m.hp, m.ability)

        f = self.f
        mons = [*self.player, *[Mon()] * (3 - len(self.player)), *self.foe, *[Mon()] * (6 - len(self.foe))]
        return CASE.pack(b"".join(mon(m) for m in mons), f["seed"], *f["status2"], *f["status3"], *f["side"],
                         *map(mv, f["lastMoves"]), *map(mv, f["disabled"]), *map(mv, f["encored"]),
                         *(v["ITEM_" + i] for i in f["usedItem"]), *map(mv, f["usedMoves"]), mv(f["lastLanded"]),
                         mv(f["currentMove"]), f["turnRandom"], *f["stages"][0], *f["stages"][1], *f["firstTurn"],
                         *f["stockpile"], *f["protectUses"], *f["taunt"], *f["flashFire"], f["playerActive"], f["foeActive"],
                         f["weather"], f["turn"], f["perishTimer"], f["lastHitBy"], f["seenAbility"], f["seenItem"])


def random_case(r: random.Random, species: list[str], moves: list[str], red: list) -> Case:
    maybe = lambda p, options, default=0: r.choice(options) if r.random() < p else default

    def mon(known=None) -> Mon:
        if known:
            name, item, mv = known
            mv = mv.split()
        else:
            name, item, mv = r.choice(species), r.choice(ITEMS), r.sample(moves, r.choice((4, 4, 4, 3, 2)))
        return Mon(name, mv, item, r.choice((100, 100, 100, r.randint(1, 99), r.randint(1, 40))), maybe(.25, STATUS1),
                   r.randint(0, 1), r.getrandbits(32), [r.randint(1, 20)] + [maybe(.05, [0], 10) for _ in range(3)])

    foe = [mon(x) for x in red] if r.random() < .5 else [mon() for _ in range(r.randint(1, 6))]
    r.shuffle(foe)
    active = r.randrange(len(foe))
    for i, m in enumerate(foe):
        if i != active and r.random() < .3:
            m.hp = 0
    player = [mon() for _ in range(3)]
    mine, his = player[0].moves, foe[active].moves
    flags = lambda p, options: sum({r.choice(options) for _ in range(r.randint(1, 2))}) if r.random() < p else 0
    landed = r.choice((r.choice(mine), r.choice(mine), r.choice(moves), 0, 0xFFFF))
    stages = lambda: [6] + [r.choice((6, 6, 6, 6, r.randint(0, 12), r.randint(5, 8))) for _ in range(7)]
    return Case(player, foe, seed=r.getrandbits(32), status2=[flags(.3, STATUS2), flags(.3, STATUS2)],
                status3=[flags(.25, STATUS3), flags(.25, STATUS3)], side=[flags(.2, SIDE), flags(.2, SIDE)],
                lastMoves=[r.choice((r.choice(mine), r.choice(mine), 0, 0xFFFF)), r.choice((r.choice(his), 0, 0xFFFF))],
                disabled=[maybe(.05, mine), maybe(.05, his)], encored=[maybe(.05, mine), maybe(.05, his)],
                usedItem=[maybe(.2, ITEMS, "NONE"), maybe(.2, ITEMS, "NONE")],
                usedMoves=[r.choice(mine) if i < r.randint(0, 8) else 0 for i in range(8)], lastLanded=landed,
                currentMove=r.choice((r.choice(mine), r.choice(his), r.choice(moves))), turnRandom=r.getrandbits(16),
                stages=[stages(), stages()], firstTurn=[r.choice((0, 0, 2)), r.choice((0, 0, 2))],
                stockpile=[r.choice((0, 0, r.randint(0, 3))) for _ in range(2)],
                protectUses=[r.choice((0, 0, r.randint(0, 3))) for _ in range(2)], taunt=[maybe(.05, [1, 2]), maybe(.05, [1, 2])],
                flashFire=[maybe(.05, [1]), maybe(.05, [1])], foeActive=active, weather=maybe(.3, [1, 2, 3, 4]),
                turn=r.choice((0, 1, 2, 5, 20)), perishTimer=r.randint(0, 3), lastHitBy=0 if landed else r.choice((0, 0xFF)),
                seenAbility=maybe(.4, list(range(1, 76))), seenItem=r.choice(SEEN_ITEMS))


def fixed_cases(red: list) -> dict[str, list[Case]]:
    """Cada motivo, con 24 tiradas de azar. Los comentarios dicen lo que se espera del original."""
    R = {name: Mon(name, mv.split(), item) for name, item, mv in red}
    team = lambda *names: [R[n] for n in names] + [m for n, m in R.items() if n not in names]
    dead = lambda *names: [m if m.species in names else Mon(m.species, m.moves, m.item, hp=0) for m in team(*names)]
    neutral = ["TACKLE", "GROWL"]
    blissey = Mon("BLISSEY", ["SEISMIC_TOSS", "SOFT_BOILED"])
    out: dict[str, list[Case]] = {}

    def add(name, player, foe, **kw):
        out[name] = [Case([player], foe, seed=s, **kw) for s in SEEDS]

    vaporeon = Mon("VAPOREON", ["SURF", "ICE_BEAM"])
    add("canto mortal, último turno", blissey, team("SNORLAX"), status3=[0, 1 << 5], perishTimer=0)
    add("canto mortal, queda un turno", blissey, team("SNORLAX"), status3=[0, 1 << 5], perishTimer=1)
    add("superguarda sin ataque eficaz", Mon("SHEDINJA", ["SHADOW_BALL"]), team("BLASTOISE"))
    add("superguarda con ataque eficaz", Mon("SHEDINJA", ["SHADOW_BALL"]), team("CHARIZARD"))
    add("compañero que absorbe agua", Mon("STARMIE", ["SURF"]), [Mon("GOLEM", neutral), vaporeon, R["SNORLAX"]], lastLanded="SURF")
    add("compañero que absorbe fuego", Mon("ARCANINE", ["FLAMETHROWER"]), [Mon("SCIZOR", neutral), Mon("FLAREON", ["TACKLE"])], lastLanded="FLAMETHROWER")
    add("compañero que absorbe electricidad", Mon("ZAPDOS", ["THUNDERBOLT"]), [Mon("GYARADOS", neutral), Mon("JOLTEON", ["TACKLE"])], lastLanded="THUNDERBOLT")
    natural = Mon("STARMIE", ["TACKLE"], status=3, ability=1)
    add("cura natural dormido", blissey, [natural, R["SNORLAX"], R["ESPEON"]])
    add("cura natural dormido, tras un ataque", Mon("MACHAMP", ["CROSS_CHOP"]), [natural, R["CHARIZARD"], R["ESPEON"]], lastLanded="CROSS_CHOP")
    add("cura natural con poca vida", blissey, [Mon("STARMIE", ["TACKLE"], status=3, ability=1, hp=30), R["SNORLAX"]])
    add("compañero inmune con ataque eficaz", Mon("GOLEM", ["EARTHQUAKE"]), [Mon("RAICHU", neutral), Mon("PIDGEOT", ["STEEL_WING"]), R["SNORLAX"]], lastLanded="EARTHQUAKE")
    add("compañero que resiste con ataque eficaz", vaporeon, [Mon("GOLEM", neutral), R["VENUSAUR"], R["SNORLAX"]], lastLanded="SURF")
    add("equipo de RED, Charizard ante Surf", vaporeon, team("CHARIZARD"), lastLanded="SURF")
    add("equipo de RED, Venusaur ante Lanzallamas", Mon("ARCANINE", ["FLAMETHROWER"]), team("VENUSAUR"), lastLanded="FLAMETHROWER")
    add("equipo de RED, Snorlax ante Tajo Cruzado", Mon("MACHAMP", ["CROSS_CHOP"]), team("SNORLAX"), lastLanded="CROSS_CHOP")
    resist = dict(lastLanded="SURF")
    pair = [Mon("GOLEM", neutral), R["VENUSAUR"], R["SNORLAX"]]
    add("no cambia: ya tiene ataque eficaz", vaporeon, [Mon("GOLEM", ["MEGA_DRAIN"]), R["VENUSAUR"]], **resist)
    add("no cambia: características subidas", vaporeon, pair, stages=[[6] * 8, [6, 10, 6, 6, 6, 6, 6, 6]], **resist)
    add("no cambia: atrapado", vaporeon, pair, status2=[0, 1 << 26], **resist)
    add("no cambia: Arraigo", vaporeon, pair, status3=[0, 1 << 10], **resist)
    add("no cambia: Sombra Trampa", Mon("WOBBUFFET", ["COUNTER"]), pair, **resist)
    add("no cambia: Trampa Arena", Mon("DUGTRIO", ["EARTHQUAKE"], ability=1), pair, **resist)
    add("no cambia: Imán ante acero", Mon("MAGNETON", ["THUNDERBOLT"]), [Mon("STEELIX", neutral), R["VENUSAUR"], R["SNORLAX"]], **resist)
    add("no cambia: no le quedan compañeros", vaporeon, dead("BLASTOISE"), **resist)
    for foe in ("VAPOREON", "ARCANINE", "MACHAMP", "GOLEM", "ZAPDOS", "ALAKAZAM", "TYRANITAR", "BLISSEY", "SALAMENCE", "METAGROSS"):
        for fallen in ("PIKACHU", "SNORLAX", "BLASTOISE"):
            out[f"tras caer {fallen} ante {foe}"] = [Case([Mon(foe, ["TACKLE", "SURF"])], team(fallen), seed=5, currentMove=m)
                                                     for m in ("TACKLE", "SURF")]
    add("tras una derrota, sin ataques eficaces", Mon("SABLEYE", ["SHADOW_BALL"]), team("SNORLAX"), currentMove="SHADOW_BALL")
    add("tras una derrota, solo ataques de estado", Mon("SABLEYE", ["SHADOW_BALL"]), [Mon("SNORLAX", ["REST"]), Mon("VENUSAUR", ["TOXIC"]), Mon("PIKACHU", ["GROWL"])], currentMove="SHADOW_BALL")
    return out


def names(game: str) -> tuple[list[str], list[str]]:
    """Especies y movimientos de 3.ª gen, por su nombre en pokefirered."""
    read = lambda f: re.findall(r"#define (?:SPECIES|MOVE)_(\w+)\s+(\d+)\b", Path(game, "include/constants", f).read_text())
    species = [n for n, i in read("species.h") if (1 <= int(i) <= 251 or 277 <= int(i) <= 411) and n not in ABSENT and not n.startswith("OLD_UNOWN")]
    moves = [n for n, i in read("moves.h") if 1 <= int(i) <= 354 and n != "STRUGGLE"]
    assert len(species) == 385 and len(moves) == 353, (len(species), len(moves))
    return species, moves


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("rom", "elf", "pokefirered", "expansion"):
        ap.add_argument(a)
    ap.add_argument("--azar", type=int, default=900)
    args = ap.parse_args()
    here, prefix = Path(__file__).resolve().parent, "arm-none-eabi-"
    species, moves = names(args.pokefirered)
    red = read_red(here.parents[1] / "overlay/data/dailymax_rivals.party")
    # Deoxys tiene la forma Ataque en Rojo Fuego y la Normal en el motor: son otros datos, no otra IA.
    r, pool = random.Random("red"), [s for s in species if s != "DEOXYS"]
    cases = [(name, c) for name, group in fixed_cases(red).items() for c in group]
    cases += [("al azar", random_case(r, pool, moves, red)) for _ in range(args.azar)]
    symbols = ["SPECIES_NONE", *("SPECIES_" + s for s in species)]
    symbols += ["ITEM_" + i for i in dict.fromkeys([*ITEMS, *(m[1] for m in red)])]
    ids = ["MOVE_NONE", *("MOVE_" + m for m in moves)]  # Los números de los 354 ataques son los mismos en los dos juegos.
    old = values(args.pokefirered, symbols + ids, KINDS["original"][1], prefix)
    new = {**old, **values(args.expansion, symbols, KINDS["motor"][1], prefix)}
    want = solve(args.rom, args.elf, args.pokefirered, "original", [c.pack(old) for _, c in cases], seconds=3600)
    data = {"nombres": [n for n, _ in cases], "casos": base64.b64encode(b"".join(c.pack(new) for _, c in cases)).decode(), "original": want}
    (here / "casos.json.gz").write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode(), mtime=0))
    print(f"{len(cases)} situaciones")


if __name__ == "__main__":
    main()
