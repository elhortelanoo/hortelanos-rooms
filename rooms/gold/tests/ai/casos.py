#!/usr/bin/env python3
"""Genera situaciones de combate para comparar la IA de GOLD con la del original: una parte fija (las de tests/gold-ai.mjs
de Daily Gold, los cambios de Pokémon y la elección tras una derrota) y otra al azar, siempre con el equipo de GOLD. Cada situación sale dos veces, con los números internos de cada juego.

uso:  python3 casos.py ROM_ORIGINAL ELF_ORIGINAL ARBOL_POKEFIRERED ARBOL_EXPANSION [--azar 900]

Escribe casos.json.gz: las situaciones para el motor y lo que decide en ellas la ROM original. Solo hace falta para
rehacerlas (necesita Daily Gold 0.1.18 y su árbol compilado, para los símbolos); la prueba de la CI es test_ia.py."""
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
SEEDS = [random.Random(i).getrandbits(32) for i in range(12)]
STATUS1 = [1, 3, 8, 16, 32, 64, 128, 128 | 0x300]
STATUS2 = [3, 1 << 28, 1 << 26, 1 << 20, 1 << 29, 1 << 16, 1 << 27, 1 << 24, 1 << 31, 3 << 13]
STATUS3 = [1 << 2, 1 << 5, 1 << 8, 1 << 9, 1 << 10, 1 << 11, 1 << 13, 1 << 16, 1 << 17]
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




def read_gold(party: Path) -> list[tuple[str, str, str]]:
    team, mon = [], None
    for line in party.read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^(\w[\w -]*?)(?: \([MF]\))? @ (.+)$", line):
            mon = [m[1], m[2], []]
            team.append(mon)
        elif mon and (m := re.match(r"^- (.+)$", line)):
            mon[2].append(m[1])
    code = lambda s: s.strip().upper().replace(" ", "_").replace("-", "_").replace("FEINT_ATTACK", "FAINT_ATTACK")
    assert len(team) == 6
    return [(code(s), code(i), " ".join(code(x) for x in mv)) for s, i, mv in team]


class Case:
    def __init__(self, player, foe, **kw):
        self.player, self.foe = player, foe
        self.f = dict(seed=1, status2=[0, 0], status3=[0, 0], side=[0, 0], lastMoves=[0, 0], disabled=[0, 0], encored=[0, 0],
                      usedItem=["NONE", "NONE"], usedMoves=[0] * 8, lastLanded=0, currentMove=0, turnRandom=0xFFFF,
                      stages=[[6] * 8, [6] * 8], firstTurn=[0, 0], stockpile=[0, 0], protectUses=[0, 0], taunt=[0, 0],
                      flashFire=[0, 0], playerActive=0, foeActive=0, weather=0, turn=3, perishTimer=0, lastHitBy=0,
                      seenAbility=0, seenItem=0, wish=0)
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
                         f["weather"], f["turn"], f["perishTimer"], f["lastHitBy"], f["seenAbility"], f["seenItem"], f["wish"])


def random_case(r: random.Random, species: list[str], moves: list[str], gold: list) -> Case:
    maybe = lambda p, options, default=0: r.choice(options) if r.random() < p else default

    def mon(known=None) -> Mon:
        if known:
            name, item, mv = known
            mv = mv.split()
        else:
            name, item, mv = r.choice(species), r.choice(ITEMS), r.sample(moves, r.choice((4, 4, 4, 3, 2)))
        return Mon(name, mv, item, r.choice((100, 100, 100, r.randint(1, 99), r.randint(1, 40))), maybe(.25, STATUS1),
                   r.randint(0, 1), r.getrandbits(32), [r.randint(1, 20)] + [maybe(.05, [0], 10) for _ in range(3)])

    foe = [mon(x) for x in gold]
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
                seenAbility=maybe(.4, list(range(1, 76))), seenItem=r.choice(SEEN_ITEMS), wish=maybe(.2, [1, 2]))


def fixed_cases(gold: list) -> dict[str, list[Case]]:
    """Cada situación, con 12 tiradas de azar."""
    G = {name: Mon(name, mv.split(), item) for name, item, mv in gold}
    team = lambda *names: [G[n] for n in names] + [m for n, m in G.items() if n not in names]
    out: dict[str, list[Case]] = {}

    def add(name, player, foe, **kw):
        out[name] = [Case([player], foe, seed=s, **kw) for s in SEEDS]

    def duel(label, boss, target, moves="GROWL", hp=100, status=0, own_hp=100, no_pp=(), ability=0, **kw):
        mon = Mon(boss, G[boss].moves, G[boss].item, own_hp, pp=[0 if i in no_pp else 10 for i in range(4)])
        add(f"{boss}: {label}", Mon(target, moves.split(), hp=hp, status=status, ability=ability), [mon, *team(boss)[1:]], **kw)

    both = lambda mine, his: [[6, *mine, *[6] * (7 - len(mine))], [6, *his, *[6] * (7 - len(his))]]
    evasive = [[6, 6, 6, 6, 6, 6, 6, 12], [6] * 8]
    # Inmunidades, también cuando el objetivo tiene 1 PS (hp=1: 1 %).
    for hp in (100, 1):
        for boss, target in (("HO_OH", "GENGAR"), ("HO_OH", "FLYGON"), ("HO_OH", "NINETALES"), ("GYARADOS", "GENGAR"), ("GYARADOS", "VAPOREON"),
                             ("GYARADOS", "SHEDINJA"), ("AMPHAROS", "JOLTEON"), ("AMPHAROS", "DUGTRIO"), ("AMPHAROS", "LANTURN"),
                             ("HERACROSS", "GENGAR"), ("HERACROSS", "SHEDINJA"), ("TYPHLOSION", "NINETALES"), ("TYPHLOSION", "HOUNDOOM"),
                             ("TYPHLOSION", "SNORLAX"), ("UMBREON", "SHEDINJA"), ("UMBREON", "BLISSEY")):
            duel(f"ante {target} con {hp} %", boss, target, hp=hp)
            duel(f"ante {target} con {hp} %, sin el primer ataque", boss, target, hp=hp, no_pp=(0,))
    duel("ante Ninetales congelado", "TYPHLOSION", "NINETALES", status=32)
    for hp in (60, 45, 30, 20, 5):
        duel(f"Estallido con {hp} % de PS", "TYPHLOSION", "SNORLAX", own_hp=hp)
    for hp in (15, 20, 25, 30, 35):
        duel(f"Paranormal ante Muk minimizado, {hp} %", "TYPHLOSION", "MUK", hp=hp, own_hp=20, status3=[1 << 8, 0])
        duel(f"Paranormal ante Muk, {hp} %", "TYPHLOSION", "MUK", hp=hp, own_hp=20)
    # Danza Dragón y Danza Espada.
    for label, his in (("sin subir", [6]), ("subida", [8]), ("al máximo", [12]), ("con la Velocidad al máximo", [12, 6, 12])):
        for boss in ("GYARADOS", "HERACROSS"):
            duel(f"ataque {label}", boss, "SNORLAX", stages=both([], his))
            duel(f"ataque {label}, ante un golpe mortal", boss, "ALAKAZAM", "PSYCHIC THUNDERBOLT FIRE_PUNCH", stages=both([], his), own_hp=40)
    duel("con poca vida", "GYARADOS", "SNORLAX", own_hp=20)
    duel("ante un Rayo mortal", "GYARADOS", "JOLTEON", "THUNDERBOLT")
    duel("ataque seguro para rematar", "HERACROSS", "SNORLAX", hp=1, no_pp=(0,))
    for side, label in ((0, "sin pantallas"), (1, "Reflejo"), (2, "Pantalla de Luz"), (3, "las dos pantallas")):
        for hp in (100, 60, 40):
            duel(f"Demolición con {label}, {hp} %", "HERACROSS", "BLISSEY", hp=hp, no_pp=(0,), side=[side, 0])
    # Onda Trueno, Pantalla de Luz y Tóxico.
    for boss in ("AMPHAROS", "UMBREON"):
        for label, kw in (("nada", {}), ("Velo Sagrado", dict(side=[32, 0])), ("Sustituto", dict(status2=[1 << 24, 0])),
                          ("ya envenenado", dict(status=128)), ("ya paralizado", dict(status=64)), ("Mofa", dict(taunt=[0, 2])),
                          ("Tóxico anulado", dict(disabled=[0, "TOXIC"])), ("Onda Trueno anulada", dict(disabled=[0, "THUNDER_WAVE"]))):
            duel(f"contra el estado: {label}", boss, "BLISSEY", **kw)
        for target in ("DITTO", "STEELIX", "MUK", "SNORLAX", "GOLEM"):
            duel(f"contra el estado: {target}", boss, target)
    for last in ("PSYCHIC", "EARTHQUAKE", "GROWL", "HIDDEN_POWER", 0, 0xFFFF):
        for hp in (100, 40):
            duel(f"Pantalla de Luz tras {last}, {hp} % de PS", "AMPHAROS", "GYARADOS", own_hp=hp, lastMoves=[last, 0])
    duel("Pantalla de Luz ya puesta", "AMPHAROS", "BLISSEY", side=[0, 2])
    # Deseo y Protección.
    for wish in (0, 1, 2):
        for hp in (100, 70, 50, 20):
            for uses in (0, 1, 2):
                duel(f"Deseo {wish}, {hp} % de PS, Protección {uses}", "UMBREON", "BLISSEY", status=128, own_hp=hp, wish=wish, protectUses=[0, uses])
    duel("rematar antes que Deseo", "UMBREON", "BLISSEY", hp=1, status=128, own_hp=20)
    for last in ("RECOVER", "LOCK_ON", "TACKLE", 0, 0xFFFF):
        duel(f"Protección tras {last}", "UMBREON", "BLISSEY", status=128, lastMoves=[last, 0])
    duel("historial no válido", "UMBREON", "BLISSEY", status=128, usedMoves=[0xFFFF] * 8)
    for used in ("SNATCH", "RECOVER", "DEFENSE_CURL"):
        for boss in ("HO_OH", "UMBREON"):
            duel(f"ha visto {used}", boss, "BLISSEY", own_hp=40, status=128, usedMoves=["TACKLE", used, *[0] * 6])
    # Recuperación y evasión.
    for hp in (100, 90, 70, 45, 20):
        duel(f"Recuperación con {hp} %, más rápido", "HO_OH", "SNORLAX", own_hp=hp)
        duel(f"Recuperación con {hp} %, más lento", "HO_OH", "GENGAR", own_hp=hp)
    for boss in ("HO_OH", "UMBREON"):
        duel("evasión al máximo", boss, "SNORLAX", stages=evasive)
        duel("evasión al máximo y 5 %", boss, "SNORLAX", hp=5, stages=evasive)
    # Cambios de Pokémon (Gold no los tocó) y a quién saca tras una derrota.
    for active, foe, move in (("GYARADOS", "JOLTEON", "THUNDERBOLT"), ("HERACROSS", "ARCANINE", "FLAMETHROWER"), ("AMPHAROS", "GOLEM", "EARTHQUAKE"),
                              ("UMBREON", "MACHAMP", "CROSS_CHOP"), ("HO_OH", "STARMIE", "SURF"), ("TYPHLOSION", "VAPOREON", "SURF")):
        add(f"cambio: {active} ante {move}", Mon(foe, [move]), team(active), lastLanded=move)
        add(f"cambio: {active}, canto mortal", Mon("BLISSEY", ["GROWL"]), team(active), status3=[0, 1 << 5])
        add(f"cambio: {active} ante Superguarda", Mon("SHEDINJA", ["SHADOW_BALL"]), team(active))
    for foe in ("VAPOREON", "ARCANINE", "MACHAMP", "GOLEM", "ZAPDOS", "ALAKAZAM", "TYRANITAR", "BLISSEY", "SALAMENCE", "METAGROSS"):
        for fallen in ("GYARADOS", "UMBREON", "TYPHLOSION"):
            out[f"tras caer {fallen} ante {foe}"] = [Case([Mon(foe, ["TACKLE", "SURF"])], team(fallen), seed=5, currentMove=m)
                                                     for m in ("TACKLE", "SURF", "ERUPTION", "BRICK_BREAK")]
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
    gold = read_gold(here.parents[1] / "overlay/data/dailymax_rivals.party")
    # Deoxys tiene la forma Ataque en Rojo Fuego y la Normal en el motor: son otros datos, no otra IA.
    r, pool = random.Random("gold"), [s for s in species if s != "DEOXYS"]
    cases = [(name, c) for name, group in fixed_cases(gold).items() for c in group]
    cases += [("al azar", random_case(r, pool, moves, gold)) for _ in range(args.azar)]
    symbols = ["SPECIES_NONE", *("SPECIES_" + s for s in species)]
    symbols += ["ITEM_" + i for i in dict.fromkeys([*ITEMS, *(m[1] for m in gold)])]
    ids = ["MOVE_NONE", *("MOVE_" + m for m in moves)]  # Los números de los 354 ataques son los mismos en los dos juegos.
    old = values(args.pokefirered, symbols + ids, KINDS["original"][1], prefix)
    new = {**old, **values(args.expansion, symbols, KINDS["motor"][1], prefix)}
    want = solve(args.rom, args.elf, args.pokefirered, "original", [c.pack(old) for _, c in cases], seconds=3600)
    data = {"nombres": [n for n, _ in cases], "casos": base64.b64encode(b"".join(c.pack(new) for _, c in cases)).decode(), "original": want}
    (here / "casos.json.gz").write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode(), mtime=0))
    print(f"{len(cases)} situaciones")


if __name__ == "__main__":
    main()
