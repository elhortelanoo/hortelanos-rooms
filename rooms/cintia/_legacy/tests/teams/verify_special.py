#!/usr/bin/env python3
"""Comprueba el equipo del evento especial TAL COMO ENTRA EN COMBATE (volcado de la ROM de pruebas) contra el encargo.

  python3 tests/teams/verify_special.py ARBOL volcado.json

`volcado.json` es el DAILYMAX-FOES-V1 (gDailyMaxFoeDump) que se lee de la memoria del emulador, con la ROM de pruebas y la
semilla 900003, justo al empezar el combate (JSON: seed, trainerId, count, mons[...]).
El encargo está transcrito aquí aparte del .party (nombres de la expansion en inglés; nivel 100, IV 31 y EV en el orden
PS/At/Df/AtE/DfE/Vel). Se comprueba: orden de salida, objeto, habilidad, naturaleza, movimientos, EV, IV, nivel,
estadísticas (con las bases del motor) y el id del entrenador.
"""
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import locale_guard as lg  # noqa: E402

G = pathlib.Path(sys.argv[1])
dump = json.loads(pathlib.Path(sys.argv[2]).read_text())
# (especie, objeto, habilidad, naturaleza, EV PS/At/Df/AtE/DfE/Vel, movimientos, género del volcado: 254 hembra, 0 macho, 255 sin género)
SET = [
    ("SPIRITOMB", "LEFTOVERS", "PRESSURE", "CALM", (252, 0, 140, 0, 116, 0), "DARK_PULSE WILL_O_WISP REST SLEEP_TALK", 254),
    ("DIALGA_ORIGIN", "ADAMANT_CRYSTAL", "PRESSURE", "MILD", (144, 0, 0, 252, 0, 112), "ROAR_OF_TIME STEALTH_ROCK FIRE_BLAST EARTH_POWER", 255),
    ("PALKIA_ORIGIN", "LUSTROUS_GLOBE", "PRESSURE", "TIMID", (0, 4, 0, 252, 0, 252), "SPACIAL_REND SURF THUNDER AURA_SPHERE", 255),
    ("TOGEKISS", "LUM_BERRY", "SERENE_GRACE", "TIMID", (0, 0, 0, 252, 4, 252), "AIR_SLASH AURA_SPHERE FIRE_BLAST THUNDER_WAVE", 0),
    ("GARCHOMP", "HABAN_BERRY", "SAND_VEIL", "JOLLY", (4, 252, 0, 0, 0, 252), "SWORDS_DANCE DRAGON_CLAW EARTHQUAKE FIRE_FANG", 254),
    ("GIRATINA_ORIGIN", "GRISEOUS_ORB", "LEVITATE", "ADAMANT", (84, 216, 0, 0, 96, 112), "SHADOW_FORCE SHADOW_SNEAK EARTHQUAKE WILL_O_WISP", 255),
]
NATURE_MOD = {"CALM": (4, 1), "MILD": (3, 2), "TIMID": (5, 1), "JOLLY": (5, 3), "ADAMANT": (1, 3)}  # (sube, baja) en orden PS/At/Df/AtE/DfE/Vel


def ids(path, prefix):
    return lg.enum_consts(G / "include/constants" / path, prefix)


species, moves, abilities = ids("species.h", "SPECIES_"), ids("moves.h", "MOVE_"), ids("abilities.h", "ABILITY_")
items, natures = lg.consts(G / "include/constants/items.h", "ITEM_"), lg.consts(G / "include/constants/pokemon.h", "NATURE_")
text = "".join((G / f"src/data/pokemon/species_info/gen_{n}_families.h").read_text(encoding="utf-8") for n in range(1, 5))


def base(name):
    m = re.search(r"\[SPECIES_%s\] =\s*\{(.*?)\.types" % name, text, re.S)
    b = {k: int(v) for k, v in re.findall(r"\.base(\w+)\s*=\s*(\d+)", m.group(1))}
    return [b["HP"], b["Attack"], b["Defense"], b["SpAttack"], b["SpDefense"], b["Speed"]]


bad = 0
print(f"semilla {dump['seed']}, trainerId {dump['trainerId']} (esperado 639), {dump['count']} Pokémon")
bad += dump["trainerId"] != 639 or dump["count"] != 6
for n, (sp, item, ab, nat, ev, mv, gender) in enumerate(SET):
    got = dump["mons"][n]
    errs = []
    if got["species"] != species["SPECIES_" + sp]:
        errs.append(f"especie {got['species']}")
    if got["item"] != items["ITEM_" + item]:
        errs.append(f"objeto {got['item']}")
    if got["ability"] != abilities["ABILITY_" + ab]:
        errs.append(f"habilidad {got['ability']}")
    if got["nature"] != natures["NATURE_" + nat]:
        errs.append(f"naturaleza {got['nature']}")
    if got["moves"] != [moves["MOVE_" + m] for m in mv.split()]:
        errs.append(f"movimientos {got['moves']}")
    engine_ev = [ev[0], ev[1], ev[2], ev[5], ev[3], ev[4]]       # motor: PS, At, Df, Vel, AtE, DfE
    if got["evs"] != engine_ev:
        errs.append(f"EV {got['evs']}")
    if got["ivs"] != [31] * 6 or got["level"] != 100:
        errs.append(f"IV {got['ivs']} nivel {got['level']}")
    if got["gender"] != gender:
        errs.append(f"género {got['gender']}")
    b = base(sp)                                                 # PS, At, Df, AtE, DfE, Vel
    up, down = NATURE_MOD[nat]
    want = []
    for i in range(6):
        core = 2 * b[i] + 31 + ev[i] // 4
        v = core + 110 if i == 0 else core + 5
        if i == up:
            v = v * 110 // 100
        if i == down:
            v = v * 90 // 100
        want.append(v)
    engine_stats = [want[0], want[1], want[2], want[5], want[3], want[4]]
    if got["stats"] != engine_stats:
        errs.append(f"estadísticas {got['stats']} calculadas {engine_stats}")
    bad += bool(errs)
    print(f"  {'OK ' if not errs else 'MAL'} {n + 1} {sp:16} @ {item:16} {ab:13} {nat:8} EV {'/'.join(map(str, ev))} "
          f"PS {got['stats'][0]} At {got['stats'][1]} Df {got['stats'][2]} AtE {got['stats'][4]} DfE {got['stats'][5]} Vel {got['stats'][3]} {errs or ''}")
print("diferencias:", bad)
sys.exit(bool(bad))
