#!/usr/bin/env python3
"""Pruebas del MODO LLORÓN y de que el modo DAILY no ha cambiado (ROM de pruebas + mGBA; Linux/WSL).

uso:  python3 tests/teams/test_modo_lloron.py ROM.gba.gz ELF ARBOL_EXPANSION [--linea-base JSON] [--semillas 1000]
                                               [--solo partida|lote] [--fechas N]

  ROM.gba.gz        web/game/dailymaximo-debug.gba.gz (scripts/build-wsl.ps1 -Debug)
  ELF               pokeemerald-expansion/pokefirered.elf de ese mismo árbol de compilación (para los símbolos)
  ARBOL_EXPANSION   la carpeta pokeemerald-expansion de ese árbol (datos de especies, movimientos y objetos)
  --linea-base      volcado de 60 fechas del daily con la ROM ANTERIOR a los cambios del modo (formato de
                    tests/teams/README o de lloron-trabajo/dump_equipos.py): el daily debe salir IDÉNTICO.

Qué comprueba (cada línea «OK/FALLA» es una invariante; cualquier FALLA hace salir con código 1):

PARTIDA de verdad (una semilla por arranque, ~10 s cada una):
  - Regresión del daily: las fechas de la línea base, idénticas bit a bit (equipo de 6, ficha completa).
  - Byte de modo (offset 22 del bloque de estado): refleja lo inyectado (0 -> 0, 1 -> 1, otro valor -> 0).
  - Semillas: sDaySeed = la inyectada siempre; sTeamSeed = ella en daily y MixSeed(ella ^ 0x4C4C4F52) en llorón.
  - Compañero (AURA/BLASCO) leído de la RAM: el mismo en daily y en llorón, y el que da la semilla del día.
  - Semillas de depuración 900001 (un Magikarp: el generador de llorón no toca ese camino), 900002 y 900003.

LOTE (1000 semillas por modo, 50 por arranque con el mismo DailyMax_GenerateTeam):
  - Daily: IV 25-31, suma de bases >= 2700, EV, movimientos y objetos de siempre.
  - Llorón (1000 semillas): suma de bases >= 2800, IV 31, naturaleza compatible con la categoría buena, >= 2 ataques
    de la categoría buena cuando existen, un STAB de esa categoría cuando existe, garantía de «la otra categoría» /
    «cualquier ataque» cuando no hay ninguno, y objetos según las reglas (Cinta Elegida, Baya Lichi, Baya Yapati).
  - El compañero de cada semilla es el mismo en daily y en llorón.
  - Determinismo: la misma semilla repetida 3 veces da el mismo equipo y el mismo estado final del RNG de equipo
    (mismo número de tiradas, también en la repetición de naturalezas).
  - Ditto, Unown, Wobbuffet y Wynaut: salen en el lote sin error (se muestra cuántas veces).
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))
import locale_guard  # noqa: E402
import rom_dump as R  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("rom")
ap.add_argument("elf")
ap.add_argument("expansion")
ap.add_argument("--linea-base")
ap.add_argument("--semillas", type=int, default=1000)
ap.add_argument("--solo", choices=["partida", "lote"])
ap.add_argument("--fechas", type=int, default=60)
ap.add_argument("--control-negativo", action="store_true",
                help="autoprueba: aplica las comprobaciones de llorón a equipos DAILY; tienen que fallar (salida 0 si fallan)")
args = ap.parse_args()

GAME = Path(args.expansion).resolve()
rd = locale_guard.rd
LLORON_SALT = 0x4C4C4F52
FAILS: list[str] = []
PASSES = 0


def check(ok: bool, what: str, detail: str = "") -> None:
    global PASSES
    if ok:
        PASSES += 1
    else:
        FAILS.append(f"{what} {detail}".strip())
        print(f"   FALLA: {what} {detail}")


def section(name: str) -> None:
    print(f"\n=== {name} ===", flush=True)


# ---- datos del juego (independientes del generador) --------------------------------------------------------------
c_spec = locale_guard.consts(GAME / "include/constants/species.h", "SPECIES_")
c_item = locale_guard.consts(GAME / "include/constants/items.h", "ITEM_")
c_type = locale_guard.consts(GAME / "include/constants/pokemon.h", "TYPE_")


def enum_values(path: Path, prefix: str) -> dict[str, int]:
    vals: dict[str, int] = {}
    cur = -1
    for line in rd(path).splitlines():
        m = re.match(r"\s*(\w+)\s*(?:=\s*([^,/]+?))?\s*,", line)
        if not m:
            continue
        name, expr = m.group(1), m.group(2)
        if expr is None:
            cur += 1
        elif re.fullmatch(r"\d+", expr):
            cur = int(expr)
        elif expr in vals:
            cur = vals[expr]
        else:
            continue
        vals[name] = cur
    return {k: v for k, v in vals.items() if k.startswith(prefix)}


c_move = enum_values(GAME / "include/constants/moves.h", "MOVE_")
spec_name: dict[int, str] = {}
for k, v in c_spec.items():
    spec_name.setdefault(v, k)
for k, v in c_spec.items():
    if not k.endswith("_NORMAL"):
        spec_name[v] = k
move_name: dict[int, str] = {}
for k, v in c_move.items():
    move_name.setdefault(v, k)
item_name: dict[int, str] = {}
for k, v in c_item.items():
    item_name.setdefault(v, k)

team_src = rd(ROOT / "overlay/src/dailymaximo_team.c")
no_comments = re.sub(r"//[^\n]*|/\*.*?\*/", "", team_src, flags=re.S)


def c_list(name: str) -> list[str]:
    m = re.search(name + r"\[[^\]]*\]\s*=\s*\{(.*?)\};", no_comments, re.S)
    return re.findall(r"\b[A-Z][A-Z0-9_]+\b", m.group(1)) if m else []


LEGENDARIES = {c_spec[s] for s in c_list("sLegendaries")}
BATTLE_ITEMS = {c_item[i] for i in c_list("sBattleItems")}
BOOST = {c_type["TYPE_" + m.group(1)]: c_item[m.group(2)]
         for m in re.finditer(r"\[TYPE_(\w+)\]\s*=\s*(ITEM_\w+)", no_comments) if "TYPE_" + m.group(1) in c_type}
PHYSICAL_TYPES = {c_type["TYPE_" + t] for t in
                  ("NORMAL", "FIGHTING", "FLYING", "POISON", "GROUND", "ROCK", "BUG", "GHOST", "STEEL")}  # 3.ª gen
I_CHOICE_BAND, I_LIECHI, I_PETAYA = c_item["ITEM_CHOICE_BAND"], c_item["ITEM_LIECHI_BERRY"], c_item["ITEM_PETAYA_BERRY"]
PRIORITY = [1, 4, 3, 0, 2, 5]  # Atq, AtEsp, Vel, PS, Def, DefEsp (empates de EV)

_REF = json.loads((ROOT / "tests/reference/emerald_learnsets.json").read_text(encoding="utf-8"))
EMERALD = {c_spec[s]: ({c_move[m] for _, m in _REF["nivel"][s]} | {c_move[m] for m in _REF["mt"][s]})
           for s in _REF["mt"] if s in c_spec}


def candidates(species: int) -> set[int]:
    return {m for m in EMERALD.get(species, set()) if 1 <= m <= 354}


def expected_evs(base: list[int], move_types: list[int], powers: list[int]) -> list[int]:
    usable = [True, False, True, True, False, True]
    for t, p in zip(move_types, powers):
        if p <= 1:
            continue
        usable[1 if t in PHYSICAL_TYPES else 4] = True
    order: list[int] = []
    for s in PRIORITY:
        if not usable[s]:
            continue
        j = len(order)
        while j > 0 and base[order[j - 1]] < base[s]:
            j -= 1
        order.insert(j, s)
    evs = [0] * 6
    evs[order[0]] = 252
    evs[order[1]] = 252
    evs[0 if (order[0] != 0 and order[1] != 0) else order[2]] = 6
    return evs


# ---- decodificar un Pokémon del volcado (34 palabras) ------------------------------------------------------------
def mon(d: list[int]) -> dict:
    return {"sp": d[0], "mv": [x for x in d[1:5] if x], "mvall": d[1:5], "mt": d[5:9], "mp": d[9:13], "item": d[13],
            "ev": d[14:20], "iv": d[20:26], "base": d[26:32], "pers": d[32] | (d[33] << 16)}


def good_category(base: list[int]) -> str:
    diff = base[1] - base[4]          # Ataque base - At. Esp. base (orden PS, At, Df, Vel, AtE, DfE)
    if -10 <= diff <= 10:
        return "mixta"
    return "fisica" if diff > 0 else "especial"


def lowers(pers: int, stat: int) -> bool:
    """¿La naturaleza BAJA la estadística? stat: 0 Ataque, 3 At. Esp. (orden de naturalezas de 3.ª gen)."""
    n = pers % 25
    return n % 5 == stat and n // 5 != stat


# ============================================================================================================
rom = R.Rom(args.rom, args.elf)

if args.solo != "lote":
    section("PARTIDA: byte de modo, semillas y compañero")
    d0 = R.daily_seed("2026-12-01")      # BLASCO
    d1 = R.daily_seed("2026-12-05")      # AURA
    for seed in (d0, d1):
        want_partner = R.HOL_CHAR_WALLY if (R.mix_seed(seed) >> 31) else R.HOL_CHAR_MAY
        daily_team = None
        for asked in (0, 1, 2, 255):
            g = rom.dump_game(seed, asked)
            eff = 1 if asked == 1 else 0
            tag = f"semilla {seed} padding[0]={asked}"
            check(g["modo"] == eff, f"byte de modo (offset 22) {tag}", f"= {g['modo']}, esperado {eff}")
            check(g["fase"] == 0 and g["resultado"] == 0, f"fase/resultado intactos {tag}")
            check(g["sDaySeed"] == seed, f"sDaySeed = la inyectada {tag}")
            exp_team = R.mix_seed((seed ^ LLORON_SALT) & 0xFFFFFFFF) if eff else seed
            check(g["sTeamSeed"] == exp_team, f"sTeamSeed {tag}", f"= {g['sTeamSeed']:#x}, esperado {exp_team:#x}")
            check(g["companero"] == want_partner, f"compañero {tag}", f"= {g['companero']}, esperado {want_partner}")
            if asked == 0:
                daily_team = g["equipo"]
            elif eff == 0:
                check(g["equipo"] == daily_team, f"padding[0]={asked} se trata como daily: mismo equipo {tag}")
            else:
                check(g["equipo"] != daily_team, f"el llorón da otro equipo que el daily {tag}")
            print(f"   {tag}: modo {g['modo']}, compañero {g['companero']}, especies {[m[0] for m in g['equipo']]}", flush=True)

    section("PARTIDA: semillas de depuración (900001, 900002, 900003)")
    lose = {}
    for asked in (0, 1):
        g = rom.dump_game(900001, asked, partial=True)
        sp = [m[0] for m in g["equipo"] if m[0]]
        check(sp == [c_spec["SPECIES_MAGIKARP"]], f"900001 modo {asked}: un solo Magikarp", f"{sp}")
        check(g["equipo"][0][1] == c_move["MOVE_SPLASH"], f"900001 modo {asked}: Salpicadura")
        check(g["modo"] == asked, f"900001 byte de modo {asked}")
        lose[asked] = g["equipo"]
    check(lose[0] == lose[1], "900001: el equipo de Magikarp es idéntico en daily y en llorón (el generador no toca ese camino)")
    for seed, name in ((900002, "AURA"), (900003, "BLASCO")):
        want = R.HOL_CHAR_MAY if name == "AURA" else R.HOL_CHAR_WALLY
        for asked in (0, 1):
            g = rom.dump_game(seed, asked)
            check(all(m[0] for m in g["equipo"]), f"{seed} modo {asked}: equipo de 6")
            check(g["companero"] == want, f"{seed} modo {asked}: compañero {name}")
            check(g["modo"] == asked, f"{seed} byte de modo {asked}")

    if args.linea_base:
        section(f"PARTIDA: regresión del daily contra la línea base ({args.fechas} fechas)")
        base = json.loads(Path(args.linea_base).read_text())["equipos"]
        same = 0
        for label in list(base)[:args.fechas]:
            b = base[label]
            g = rom.dump_game(b["semilla"], 0)
            want = [[m["especie"], *m["movimientos"], *m["tipo_mov"], *m["potencia_mov"], m["objeto"], *m["evs"],
                     *m["ivs"], *m["bases"], m["personalidad"] & 0xFFFF, m["personalidad"] >> 16]
                    for m in b["equipo"]]
            ok = g["equipo"] == want and g["archivo_hex"] == b["archivo_hex"]
            same += ok
            check(ok, f"daily {label} idéntico a la línea base")
            check(g["modo"] == 0, f"daily {label}: byte de modo 0")
        print(f"   {same}/{min(args.fechas, len(base))} fechas idénticas a la línea base", flush=True)

# ============================================================================================================
if args.solo != "partida":
    N = args.semillas
    START = 1
    section(f"LOTE: {N} semillas en daily y en llorón")
    daily = rom.batch_many(START, N, 0)
    lloron = rom.batch_many(START, N, 1)
    check(daily["modo"] == 0 and lloron["modo"] == 1, "los lotes se generaron en el modo pedido")
    if args.control_negativo:
        lloron = dict(daily)          # equipos daily pasados por las comprobaciones de llorón
    TYPE_OF, POWER_OF = lloron["tipo_mov"], lloron["potencia_mov"]
    SP_TYPES = lloron["tipos_especie"]
    check(SP_TYPES[c_spec["SPECIES_BULBASAUR"]] == [c_type["TYPE_GRASS"], c_type["TYPE_POISON"]],
          "los tipos de la ROM coinciden con las constantes del árbol")

    def damaging(m: int) -> bool:
        return POWER_OF[m] != 0

    def attack(m: int) -> bool:           # cuenta para la garantía: potencia > 1
        return POWER_OF[m] > 1

    def is_phys(m: int) -> bool:
        return TYPE_OF[m] in PHYSICAL_TYPES

    def stab(sp: int, m: int) -> bool:
        return TYPE_OF[m] in SP_TYPES[sp]

    def common(team: dict, tag: str, errs: list[str]) -> list[dict]:
        mons = [mon(d) for d in team["equipo"]]
        species = [m["sp"] for m in mons]
        if len(set(species)) != 6 or any(not 1 <= s <= 386 for s in species):
            errs.append(f"{tag}: especies no válidas o repetidas {species}")
        if sum(1 for s in species if s in LEGENDARIES) > 1:
            errs.append(f"{tag}: más de un legendario")
        for m in mons:
            name = spec_name.get(m["sp"], "?")[8:]
            cand = candidates(m["sp"])
            if len(m["mv"]) != len(set(m["mv"])):
                errs.append(f"{tag} {name}: movimientos repetidos")
            for x in m["mv"]:
                if x not in cand:
                    errs.append(f"{tag} {name}: {move_name.get(x)} no sale de nivel ni de MT/MO de Esmeralda")
            if len(m["mv"]) != min(4, len(cand)):
                errs.append(f"{tag} {name}: lleva {len(m['mv'])} movimientos y podía llevar {min(4, len(cand))}")
            want = expected_evs(m["base"], m["mt"], m["mp"])
            if m["ev"] != want:
                errs.append(f"{tag} {name}: EV {m['ev']} y la regla da {want}")
            boosters = {BOOST[t] for t, p in zip(m["mt"], m["mp"]) if p > 1 and t in BOOST}
            if m["item"] not in BATTLE_ITEMS and m["item"] not in boosters:
                errs.append(f"{tag} {name}: objeto {item_name.get(m['item'])} fuera de la lista")
        return mons

    # ---- daily (lo de siempre) ----
    errs: list[str] = []
    bst_d = []
    for t in daily["equipos"]:
        tag = f"daily semilla {t['semilla']}"
        mons = common(t, tag, errs)
        bst = sum(sum(m["base"]) for m in mons)
        bst_d.append(bst)
        if bst < 2700:
            errs.append(f"{tag}: suma base {bst} < 2700")
        for m in mons:
            if any(not 25 <= x <= 31 for x in m["iv"]):
                errs.append(f"{tag} {spec_name.get(m['sp'], '?')[8:]}: IV fuera de 25-31 {m['iv']}")
    for e in errs[:10]:
        print("   FALLA:", e)
    check(not errs, f"daily: {len(daily['equipos'])} equipos cumplen sus reglas de siempre", f"({len(errs)} problemas)")
    print(f"   daily: suma de bases mín {min(bst_d)}, mediana {statistics.median(bst_d)}, máx {max(bst_d)}", flush=True)

    # ---- llorón ----
    inv: dict[str, list[str]] = {k: [] for k in (
        "comunes", "suelo 2800", "IV 31", "naturaleza", "2 ataques de la categoría buena", "STAB de la categoría buena",
        "sin categoría buena: STAB de la otra / cualquier ataque", "Cinta Elegida", "Baya Lichi", "Baya Yapati")}
    bst_l = []
    cats = {"fisica": 0, "especial": 0, "mixta": 0}
    seen_special: dict[str, int] = {}
    n_two, n_stab = 0, 0
    for t in lloron["equipos"]:
        tag = f"llorón semilla {t['semilla']}"
        mons = common(t, tag, inv["comunes"])
        bst = sum(sum(m["base"]) for m in mons)
        bst_l.append(bst)
        if bst < 2800:
            inv["suelo 2800"].append(f"{tag}: suma base {bst} < 2800")
        for m in mons:
            sp = m["sp"]
            name = spec_name.get(sp, "?")[8:]
            good = good_category(m["base"])
            cats[good] += 1
            if name in ("DITTO", "UNOWN", "WOBBUFFET", "WYNAUT"):
                seen_special[name] = seen_special.get(name, 0) + 1
            if any(x != 31 for x in m["iv"]):
                inv["IV 31"].append(f"{tag} {name}: IV {m['iv']}")
            if good != "especial" and lowers(m["pers"], 0):
                inv["naturaleza"].append(f"{tag} {name}: baja Ataque siendo {good} (naturaleza {m['pers'] % 25})")
            if good != "fisica" and lowers(m["pers"], 3):
                inv["naturaleza"].append(f"{tag} {name}: baja At. Esp. siendo {good} (naturaleza {m['pers'] % 25})")
            cand = candidates(sp)

            def in_good(x: int) -> bool:
                return attack(x) and (good == "mixta" or (is_phys(x) == (good == "fisica")))

            G = {x for x in cand if in_good(x)}
            GS = {x for x in G if stab(sp, x)}
            carried = m["mv"]
            if len(G) >= 1:
                have = sum(1 for x in carried if x in G)
                if have < min(2, len(G)):
                    inv["2 ataques de la categoría buena"].append(
                        f"{tag} {name} ({good}): lleva {have} de {len(G)} posibles")
                else:
                    n_two += 1
            if GS:
                if not any(x in GS for x in carried):
                    inv["STAB de la categoría buena"].append(f"{tag} {name} ({good}): hay STAB y no lo lleva")
                else:
                    n_stab += 1
            if not G:
                other_stab = {x for x in cand if attack(x) and stab(sp, x)}
                if other_stab:
                    if not any(x in other_stab for x in carried):
                        inv["sin categoría buena: STAB de la otra / cualquier ataque"].append(
                            f"{tag} {name}: sin categoría buena y no lleva un STAB de la otra")
                elif any(damaging(x) for x in cand) and not any(damaging(x) for x in carried):
                    inv["sin categoría buena: STAB de la otra / cualquier ataque"].append(
                        f"{tag} {name}: tiene ataques de daño y no lleva ninguno")
            phys_attacks = sum(1 for x, t, p in zip(m["mvall"], m["mt"], m["mp"]) if x and p > 1 and t in PHYSICAL_TYPES)
            if m["item"] == I_CHOICE_BAND and not (good != "especial" and phys_attacks >= 2):
                inv["Cinta Elegida"].append(f"{tag} {name} ({good}): Cinta Elegida con {phys_attacks} ataques físicos")
            if m["item"] == I_LIECHI and good == "especial":
                inv["Baya Lichi"].append(f"{tag} {name} ({good}): Baya Lichi")
            if m["item"] == I_PETAYA and good == "fisica":
                inv["Baya Yapati"].append(f"{tag} {name} ({good}): Baya Yapati")
    for k, v in inv.items():
        for e in v[:5]:
            print("   FALLA:", e)
        check(not v, f"llorón ({len(lloron['equipos'])} semillas): {k}", f"({len(v)} casos)")
    print(f"   llorón: suma de bases mín {min(bst_l)}, mediana {statistics.median(bst_l)}, máx {max(bst_l)}")
    print(f"   llorón: categorías buenas de los {len(lloron['equipos']) * 6} Pokémon: {cats}")
    print(f"   llorón: {n_two} Pokémon con la garantía de 2 ataques comprobada, {n_stab} con STAB garantizado comprobado")
    print(f"   Ditto/Unown/Wobbuffet/Wynaut en el lote de llorón (sin error): {seen_special}", flush=True)
    missing = {"DITTO", "UNOWN", "WOBBUFFET", "WYNAUT"} - set(seen_special)
    if missing:
        print(f"   AVISO: no han salido en este lote {sorted(missing)}; prueba con más semillas para cubrirlos")

    # ---- compañero igual en los dos modos ----
    same_partner = all(a["semilla"] == b["semilla"] and a["companero"] == b["companero"]
                       for a, b in zip(daily["equipos"], lloron["equipos"]))
    check(same_partner, "el compañero de cada semilla es el mismo en daily y en llorón")
    check(all(t["companero"] == (R.HOL_CHAR_WALLY if (R.mix_seed(t["semilla"]) >> 31) else R.HOL_CHAR_MAY)
              for t in lloron["equipos"]), "el compañero es el que da la semilla del día")

    # ---- determinismo ----
    section("DETERMINISMO: la misma semilla 3 veces")
    runs = [rom.dump_batch(START, R.BATCH_MAX, 1) for _ in range(3)]
    for i in (1, 2):
        check(runs[i]["equipos"] == runs[0]["equipos"],
              f"repetición {i + 1}: mismos equipos y mismo estado final del RNG que la primera")
    check(runs[0]["equipos"] == lloron["equipos"][:R.BATCH_MAX], "y los mismos que en el lote grande")
    finals = {t["rng_final"] for t in runs[0]["equipos"]}
    print(f"   {len(runs[0]['equipos'])} semillas x 3 repeticiones; {len(finals)} estados finales distintos", flush=True)

if args.control_negativo:
    print(f"\ncontrol negativo: {len(FAILS)} comprobaciones han fallado sobre equipos daily (tienen que fallar).")
    sys.exit(0 if FAILS else 1)
print(f"\ntest_modo_lloron: {PASSES} comprobaciones correctas, {len(FAILS)} fallos.")
for f in FAILS:
    print("  -", f)
sys.exit(1 if FAILS else 0)
