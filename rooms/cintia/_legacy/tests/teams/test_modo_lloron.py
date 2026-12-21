#!/usr/bin/env python3
"""Pruebas del MODO LLORÓN y de que el modo DAILY no ha cambiado (ROM de pruebas + mGBA; Linux/WSL).

uso:  python3 tests/teams/test_modo_lloron.py ROM.gba.gz ELF ARBOL_EXPANSION [--linea-base JSON] [--semillas 1000]
                                               [--solo partida|lote] [--fechas N] [--control-negativo]

  ROM.gba.gz        web/game/dailymaximo-debug.gba.gz (scripts/build-wsl.ps1 -Debug)
  ELF               pokeemerald-expansion/pokefirered.elf de ese mismo árbol de compilación (para los símbolos)
  ARBOL_EXPANSION   la carpeta pokeemerald-expansion de ese árbol (constantes de objetos, movimientos y especies)
  --linea-base      volcado de 60 fechas del daily con la ROM ANTERIOR a los cambios del modo: el daily debe salir
                    IDÉNTICO (equipo de 6 con ficha completa y registro del archivo).

Qué comprueba (cada línea «OK/FALLA» es una invariante; cualquier FALLA hace salir con código 1):

PARTIDA de verdad (una semilla por arranque, ~10 s cada una):
  - Regresión del daily: las fechas de la línea base, idénticas bit a bit, con el equipo de CINTIA y la decisión
    interna (día de evento) iguales a los de dailymax_seed.h (el código real, compilado con gcc).
  - Byte de modo (offset 22 del bloque de estado): refleja lo inyectado (0 -> 0, 1 -> 1, otro valor -> 0).
  - Semillas: sDaySeed = la inyectada siempre; sTeamSeed = ella en daily y MixSeed(ella ^ 0x4C4C4F52) en llorón.
  - El equipo de CINTIA (de los 3) y la decisión interna que calcula la ROM son los mismos en daily y en llorón.
  - Semillas de depuración 900001-900004 en los dos modos.

LOTE (1000 semillas por modo, 50 por arranque con el mismo DailyMax_GenerateTeam):
  - Daily: especies como la réplica tools/simulate_bst.py, suma de bases >= 2700, IV 25-31 y reglas de siempre.
  - Llorón: suma de bases >= 2800, IV 31, naturaleza que no baja la estadística buena, >= 2 ataques de la categoría
    buena cuando existen, STAB de esa categoría cuando existe, garantía de «STAB de la otra categoría» / «cualquier
    ataque» cuando no hay ninguno, y los objetos según las reglas (Cinta Elegida, Gafas Elección, Pañuelo Elección,
    Baya Lichi, Baya Yapati, Cinta Fuerte, Gafas Especiales; Hierba Blanca y Hierba Mental se quedan).
  - El equipo de CINTIA, sus 3 equipos y la decisión interna de cada semilla: iguales en daily y en llorón.
  - Determinismo: la misma semilla repetida 3 veces da el mismo equipo y el mismo estado final del RNG de equipo.
  - Ditto, Unown, Wobbuffet y Wynaut (sin ataques útiles): salen en el lote sin error.
  - Control negativo (--control-negativo): las comprobaciones de llorón aplicadas a equipos DAILY tienen que fallar.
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
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import rom_dump as R  # noqa: E402
import simulate_bst  # noqa: E402
import verify_teams as V  # noqa: E402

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


# ---- datos del juego (independientes del generador: Platino + el árbol de la expansion) --------------------------------
data = V.Data(GAME)
c_move = {name: row["id"] for name, row in data.ref["movimientos"].items()}
move_name = {v: k for k, v in c_move.items()}
c_species = {name: row["id"] for name, row in data.ref["especies"].items()}
spec_name = {v: k for k, v in c_species.items()}
I = data.item                        # nombre sin "ITEM_" -> id
HP, ATK, DEF, SPE, SPA, SPD = V.HP, V.ATK, V.DEF, V.SPE, V.SPA, V.SPD
LEGENDARIES = V.LEGENDARIES
MAGIKARP = c_species["SPECIES_MAGIKARP"]
SPLASH = c_move["MOVE_SPLASH"]

# Id de entrenador de cada uno de los 3 equipos de CINTIA (constantes de la expansion).
_opp = (GAME / "include/constants/opponents_frlg.h").read_text(encoding="utf-8", errors="replace")
RIVAL_IDS = [int(re.search(rf"#define\s+{n}\s+(\d+)", _opp).group(1))
             for n in ("TRAINER_HOL_CYNTHIA", "TRAINER_HOL_CYNTHIA_2", "TRAINER_HOL_CYNTHIA_3")]


# ---- decodificar un Pokémon del volcado (34 palabras) ------------------------------------------------------------
def mon(d: list[int]) -> dict:
    return {"sp": d[0], "mv": [x for x in d[1:5] if x], "mvall": d[1:5], "mt": d[5:9], "mp": d[9:13], "item": d[13],
            "ev": d[14:20], "iv": d[20:26], "base": d[26:32], "pers": d[32] | (d[33] << 16)}


MIXED_GAP = 10


def good_category(base: list[int]) -> str:
    """Ataque base frente a At. Esp. base; mixta si la diferencia es <= 10."""
    diff = base[ATK] - base[SPA]
    if -MIXED_GAP <= diff <= MIXED_GAP:
        return "mixta"
    return "fisica" if diff > 0 else "especial"


def lowers(pers: int, stat: int) -> bool:
    """¿La naturaleza BAJA la estadística? stat: 0 Ataque, 3 At. Esp. (orden de las naturalezas: Atq, Def, Vel, AtEsp,
    DefEsp; sube n // 5 y baja n % 5, y si son iguales es neutra)."""
    n = pers % 25
    return n % 5 == stat and n // 5 != stat


# ---- clasificación de movimientos con los datos de Platino (no con el código del generador) -------------------------
def cls(m: int) -> str | None:
    """PHYSICAL / SPECIAL si el movimiento usa esa estadística (la categoría la da el movimiento)."""
    return data.attack_class(m)


def is_ng(m: int) -> bool:
    return move_name.get(m) == "MOVE_NATURAL_GIFT"


def is_hp_or_ng(m: int) -> bool:
    return move_name.get(m) in V.NO_TYPE_BOOST


def guarantee_attack(m: int) -> bool:
    """Ataque que usa la estadística, sin Poder Oculto ni Don Natural (la garantía, el Pañuelo y la Cinta/Gafas de
    potencia)."""
    return cls(m) is not None and not is_hp_or_ng(m)


def count_class(moves: list[int], category: str) -> int:
    """Ataques de una categoría para la Cinta Elegida / Gafas Elección: cuenta Poder Oculto (por su categoría) y NO Don
    Natural (con un objeto Elección no lleva baya y falla)."""
    return sum(1 for m in moves if m and cls(m) == category and not is_ng(m))


def in_good(m: int, good: str) -> bool:
    if not guarantee_attack(m):
        return False
    return good == "mixta" or cls(m) == ("PHYSICAL" if good == "fisica" else "SPECIAL")


# ============================================================================================================
rom = R.Rom(args.rom, args.elf)

if args.solo != "lote":
    section("PARTIDA: byte de modo, semillas, rival y decisión interna")
    for date in ("2026-12-01", "2026-12-05"):
        seed = R.daily_seed(date)
        want_dec = R.seed_decisions([seed])[seed]
        ref = rom.dump_game(seed, 0)
        for asked in (0, 1, 2, 255):
            g = rom.dump_game(seed, asked)
            eff = 1 if asked == 1 else 0
            tag = f"{date} padding[0]={asked}"
            check(g["modo"] == eff, f"byte de modo (offset 22) {tag}", f"= {g['modo']}, esperado {eff}")
            check(g["fase"] == 0 and g["resultado"] == 0, f"fase/resultado intactos {tag}")
            check(g["sDaySeed"] == seed, f"sDaySeed = la inyectada {tag}")
            exp_team = R.mix_seed((seed ^ LLORON_SALT) & 0xFFFFFFFF) if eff else seed
            check(g["sTeamSeed"] == exp_team, f"sTeamSeed {tag}", f"= {g['sTeamSeed']:#x}, esperado {exp_team:#x}")
            dec = g["decisiones_rom"]
            check(dec == ref["decisiones_rom"], f"rival y decisión interna iguales que en daily {tag}")
            check(dec["entrenador"] == RIVAL_IDS[want_dec["equipo_rival"]] and dec["especial"] == want_dec["especial"],
                  f"rival y decisión interna = dailymax_seed.h {tag}")
            if eff:
                check(g["equipo"] != ref["equipo"], f"el llorón da otro equipo que el daily {tag}")
            else:
                check(g["equipo"] == ref["equipo"], f"padding[0]={asked} se trata como daily: mismo equipo {tag}")
            print(f"   {tag}: modo {g['modo']}, CINTIA {dec['entrenador']}, evento {dec['especial']}, "
                  f"especies {[m[0] for m in g['equipo']]}", flush=True)

    section("PARTIDA: semillas de depuración (900001-900004) en los dos modos")
    res = {}
    for seed in (900001, 900002, 900003, 900004):
        for asked in (0, 1):
            g = rom.dump_game(seed, asked, partial=True)
            res[(seed, asked)] = g
            sp = [m[0] for m in g["equipo"] if m[0]]
            check(g["modo"] == asked, f"{seed} byte de modo {asked}")
            check(g["sDaySeed"] == seed, f"{seed} modo {asked}: sDaySeed = la semilla")
            if seed in (900001, 900004):    # derrota segura: un Magikarp, el generador de llorón no toca ese camino
                check(sp == [MAGIKARP], f"{seed} modo {asked}: un solo Magikarp", f"{sp}")
                check(g["equipo"][0][1] == SPLASH, f"{seed} modo {asked}: Salpicadura")
            else:
                check(len(sp) == 6, f"{seed} modo {asked}: equipo de 6", f"{sp}")
            check(g["decisiones_rom"]["especial"] == (seed in (900003, 900004)),
                  f"{seed} modo {asked}: evento interno = {seed in (900003, 900004)}")
            print(f"   {seed} modo {asked}: especies {sp}, rival/evento {g['decisiones_rom']}", flush=True)
        check(res[(seed, 0)]["decisiones_rom"] == res[(seed, 1)]["decisiones_rom"],
              f"{seed}: rival y decisión interna iguales en los dos modos")
        if seed in (900001, 900004):
            check(res[(seed, 0)]["equipo"] == res[(seed, 1)]["equipo"], f"{seed}: el Magikarp es idéntico en los dos modos")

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
            check(ok, f"daily {label}: equipo del jugador idéntico a la línea base")
            d = R.seed_decisions([b["semilla"]])[b["semilla"]]
            check(d == b["rival"], f"daily {label}: equipo de CINTIA y evento (dailymax_seed.h) idénticos")
            dr = g["decisiones_rom"]
            check(dr["entrenador"] == RIVAL_IDS[b["rival"]["equipo_rival"]] and dr["especial"] == b["rival"]["especial"],
                  f"daily {label}: rival y decisión interna según la ROM = línea base")
            check(g["modo"] == 0 and g["sDaySeed"] == g["sTeamSeed"] == b["semilla"], f"daily {label}: modo 0 y semillas iguales")
        print(f"   {same}/{min(args.fechas, len(base))} fechas idénticas a la línea base", flush=True)

# ============================================================================================================
if args.solo != "partida":
    N = args.semillas
    START = 1
    section(f"LOTE: {N} semillas en daily y en llorón")
    daily = rom.batch_many(START, N, 0)
    lloron = rom.batch_many(START, N, 1)
    check(daily["modo"] == 0 and lloron["modo"] == 1, "los lotes se generaron en el modo pedido")
    TYPE_OF, POWER_OF = lloron["tipo_mov"], lloron["potencia_mov"]
    CAT_OF, FLAGS_OF = lloron["categoria_mov"], lloron["marcas_mov"]
    SP_TYPES = lloron["tipos_especie"]
    import engine_data  # noqa: E402
    c_type = engine_data.constants(GAME)["types"]
    check(SP_TYPES[c_species["SPECIES_BULBASAUR"]] == [c_type["TYPE_GRASS"], c_type["TYPE_POISON"]],
          "los tipos de especie de la ROM coinciden con las constantes del árbol")

    # La ROM clasifica los movimientos como Platino: categoría y potencia; y UsesAttackingStat (marca 1) = "usa una
    # estadística de ataque" según Platino. Si esto falla, el resto de comprobaciones no significan nada.
    bad_cat = [m for m in range(1, len(CAT_OF)) if m in data.move and (CAT_OF[m] == 3) != (data.move[m][1]["clase"] == "STATUS")]
    check(not bad_cat, "la ROM y Platino coinciden en qué movimientos son de estado", f"{[move_name[m] for m in bad_cat[:5]]}")
    CAT_NAME = {1: "PHYSICAL", 2: "SPECIAL"}   # DAMAGE_CATEGORY_*: NONE 0, PHYSICAL 1, SPECIAL 2, STATUS 3
    bad_cat = [m for m in range(1, len(CAT_OF)) if m in data.move and CAT_OF[m] != 3 and CAT_NAME[CAT_OF[m]] != data.move[m][1]["clase"]]
    check(not bad_cat, "la categoría (GetMoveCategory) de la ROM = la de Platino, también Poder Oculto",
          f"{[move_name[m] for m in bad_cat[:5]]}")
    check(CAT_NAME[CAT_OF[c_move["MOVE_HIDDEN_POWER"]]] == "SPECIAL", "Poder Oculto es especial en la ROM")
    bad_flag = [m for m in range(1, len(FLAGS_OF)) if m in data.move and bool(FLAGS_OF[m] & 1) != (cls(m) is not None)]
    check(not bad_flag, "UsesAttackingStat de la ROM = «usa una estadística de ataque» según Platino",
          f"{[move_name[m] for m in bad_flag[:8]]}")
    hp_ng = [m for m in range(1, len(FLAGS_OF)) if FLAGS_OF[m] & 2]
    check({move_name[m] for m in hp_ng} == V.NO_TYPE_BOOST, "marca 2 = Poder Oculto y Don Natural, nada más",
          f"{[move_name[m] for m in hp_ng]}")

    def damaging(m: int) -> bool:
        return data.damaging(m)

    def stab(sp: int, m: int) -> bool:
        return TYPE_OF[m] in SP_TYPES[sp]

    def common(team: dict, tag: str, errs: list[str], iv_lo: int) -> list[dict]:
        """Reglas de siempre (iguales en daily y en llorón): especies, movimientos de su lista, EV, objeto permitido."""
        mons = [mon(d) for d in team["equipo"]]
        species = [m["sp"] for m in mons]
        if len(set(species)) != 6 or any(s not in data.species for s in species):
            errs.append(f"{tag}: especies no válidas o repetidas {species}")
            return mons
        if sum(1 for s in species if s in LEGENDARIES) > 1:
            errs.append(f"{tag}: más de un legendario")
        for m in mons:
            name = spec_name.get(m["sp"], "?")[8:]
            cand = data.candidates(m["sp"])
            used = m["mv"]
            if len(used) != len(set(used)):
                errs.append(f"{tag} {name}: movimientos repetidos")
            for x in used:
                if x not in cand:
                    errs.append(f"{tag} {name}: {move_name.get(x)} no sale de su lista de Platino")
            if len(used) != min(4, len(cand)):
                errs.append(f"{tag} {name}: lleva {len(used)} movimientos y podía llevar {min(4, len(cand))}")
            if used and not any(damaging(x) for x in used) and any(damaging(x) for x in cand):
                errs.append(f"{tag} {name}: ningún movimiento de daño y su especie tiene")
            if any(not iv_lo <= x <= 31 for x in m["iv"]):
                errs.append(f"{tag} {name}: IV {m['iv']} fuera de {iv_lo}-31")
            classes = {cls(x) for x in used} - {None}
            want = V.expected_evs(data.species[m["sp"]][1]["base"], classes)
            if m["ev"] != want:
                errs.append(f"{tag} {name}: EV {m['ev']} y la regla da {want}")
            if m["base"] != data.species[m["sp"]][1]["base"]:
                errs.append(f"{tag} {name}: estadísticas base distintas de Platino")
            allowed = {I[i] for i in V.FIXED_ITEMS}
            if not any(damaging(x) for x in used):
                allowed.discard(I["CHOICE_SCARF"])
            for x in used:
                mn = move_name[x]
                if cls(x) and mn not in V.NO_TYPE_BOOST and data.move[x][1]["tipo"] in V.TYPE_ITEMS:
                    allowed.add(I[V.TYPE_ITEMS[data.move[x][1]["tipo"]]])
            if "PHYSICAL" in classes:
                allowed.add(I["MUSCLE_BAND"])
            if "SPECIAL" in classes:
                allowed.add(I["WISE_GLASSES"])
            if m["item"] not in allowed:
                errs.append(f"{tag} {name}: objeto {data.item_name.get(m['item'], m['item'])} no permitido")
        return mons

    # ---- daily (lo de siempre; las especies, como la réplica de simulate_bst) ----
    errs: list[str] = []
    bst_d = []
    for t in daily["equipos"]:
        tag = f"daily semilla {t['semilla']}"
        mons = common(t, tag, errs, 25)
        species = [m["sp"] for m in mons]
        expected, _, exhausted = simulate_bst.pick_team(t["semilla"], data.rules)
        if species != expected:
            errs.append(f"{tag}: especies {species} y la réplica da {expected}")
        bst = sum(sum(m["base"]) for m in mons)
        bst_d.append(bst)
        if bst < 2700 and not exhausted:
            errs.append(f"{tag}: suma base {bst} < 2700")
    for e in errs[:10]:
        print("   FALLA:", e)
    check(not errs, f"daily: {len(daily['equipos'])} equipos cumplen sus reglas de siempre", f"({len(errs)} problemas)")
    print(f"   daily: suma de bases mín {min(bst_d)}, mediana {statistics.median(bst_d)}, máx {max(bst_d)}", flush=True)

    # ---- llorón ----
    team_set = lloron if not args.control_negativo else daily       # control negativo: equipos daily
    inv: dict[str, list[str]] = {k: [] for k in (
        "comunes", "suelo 2800", "IV 31", "naturaleza", "2 ataques de la categoría buena", "STAB de la categoría buena",
        "sin categoría buena: STAB de la otra / cualquier ataque", "Cinta Elegida", "Gafas Elección", "Pañuelo Elección",
        "Baya Lichi", "Baya Yapati", "Cinta Fuerte", "Gafas Especiales")}
    bst_l = []
    cats = {"fisica": 0, "especial": 0, "mixta": 0}
    seen_special: dict[str, int] = {}
    item_count: dict[str, int] = {}
    n_two, n_stab = 0, 0
    for t in team_set["equipos"]:
        tag = f"llorón semilla {t['semilla']}"
        mons = common(t, tag, inv["comunes"], 25)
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
            cand = data.candidates(sp)
            G = {x for x in cand if in_good(x, good)}
            GS = {x for x in G if stab(sp, x)}
            carried = m["mv"]
            if G:
                have = sum(1 for x in carried if x in G)
                if have < min(2, len(G)):
                    inv["2 ataques de la categoría buena"].append(f"{tag} {name} ({good}): lleva {have} de {len(G)} posibles")
                else:
                    n_two += 1
            if GS:
                if not any(x in GS for x in carried):
                    inv["STAB de la categoría buena"].append(f"{tag} {name} ({good}): hay STAB y no lo lleva")
                else:
                    n_stab += 1
            if not G:
                other_stab = {x for x in cand if guarantee_attack(x) and stab(sp, x)}
                if other_stab:
                    if not any(x in other_stab for x in carried):
                        inv["sin categoría buena: STAB de la otra / cualquier ataque"].append(
                            f"{tag} {name}: sin categoría buena y no lleva un STAB de la otra")
                elif any(damaging(x) for x in cand) and not any(damaging(x) for x in carried):
                    inv["sin categoría buena: STAB de la otra / cualquier ataque"].append(
                        f"{tag} {name}: tiene ataques de daño y no lleva ninguno")
            it = data.item_name.get(m["item"], str(m["item"]))
            item_count[it] = item_count.get(it, 0) + 1
            n_phys, n_spec = count_class(carried, "PHYSICAL"), count_class(carried, "SPECIAL")
            n_good = sum(1 for x in carried if in_good(x, good))
            if m["item"] == I["CHOICE_BAND"] and not (good != "especial" and n_phys >= 2):
                inv["Cinta Elegida"].append(f"{tag} {name} ({good}): Cinta Elegida con {n_phys} ataques físicos")
            if m["item"] == I["CHOICE_SPECS"] and not (good != "fisica" and n_spec >= 2):
                inv["Gafas Elección"].append(f"{tag} {name} ({good}): Gafas Elección con {n_spec} ataques especiales")
            if m["item"] == I["CHOICE_SCARF"] and n_good < 2:
                inv["Pañuelo Elección"].append(f"{tag} {name} ({good}): Pañuelo Elección con {n_good} ataques de la categoría buena")
            if m["item"] == I["LIECHI_BERRY"] and good == "especial":
                inv["Baya Lichi"].append(f"{tag} {name} ({good}): Baya Lichi")
            if m["item"] == I["PETAYA_BERRY"] and good == "fisica":
                inv["Baya Yapati"].append(f"{tag} {name} ({good}): Baya Yapati")
            if m["item"] == I["MUSCLE_BAND"] and good == "especial":
                inv["Cinta Fuerte"].append(f"{tag} {name} ({good}): Cinta Fuerte")
            if m["item"] == I["WISE_GLASSES"] and good == "fisica":
                inv["Gafas Especiales"].append(f"{tag} {name} ({good}): Gafas Especiales")
    # IV: en llorón son 31 (la comprobación de "comunes" usa el mínimo 25 de daily y no basta)
    for k, v in inv.items():
        for e in v[:5]:
            print("   FALLA:", e)
        check(not v, f"llorón ({len(team_set['equipos'])} semillas): {k}", f"({len(v)} casos)")
    print(f"   llorón: suma de bases mín {min(bst_l)}, mediana {statistics.median(bst_l)}, máx {max(bst_l)}")
    print(f"   llorón: categorías buenas de los {len(team_set['equipos']) * 6} Pokémon: {cats}")
    print(f"   llorón: {n_two} Pokémon con la garantía de 2 ataques comprobada, {n_stab} con STAB garantizado comprobado")
    legend = sum(1 for t in team_set["equipos"] if any(mon(d)["sp"] in LEGENDARIES for d in t["equipo"]))
    print(f"   llorón: {legend}/{len(team_set['equipos'])} equipos con legendario (esperado ~1/8)")
    print(f"   llorón: objetos (de 'permitidos'): " + ", ".join(
        f"{k} {item_count.get(k, 0)}" for k in ("CHOICE_BAND", "CHOICE_SPECS", "CHOICE_SCARF", "LIECHI_BERRY",
                                                "PETAYA_BERRY", "MUSCLE_BAND", "WISE_GLASSES", "WHITE_HERB", "MENTAL_HERB")))
    if not args.control_negativo:
        for k in ("CHOICE_BAND", "CHOICE_SPECS", "CHOICE_SCARF", "LIECHI_BERRY", "PETAYA_BERRY", "MUSCLE_BAND",
                  "WISE_GLASSES", "WHITE_HERB", "MENTAL_HERB"):
            check(item_count.get(k, 0) > 0, f"llorón: {k} sigue saliendo (no se ha quitado del todo)")
        check(all(not any(x != 31 for x in mon(d)["iv"]) for t in lloron["equipos"] for d in t["equipo"]), "llorón: todos los IV a 31")
        check(all(mon(d)["ev"] == V.expected_evs(data.species[mon(d)["sp"]][1]["base"],
                                                   {cls(x) for x in mon(d)["mv"]} - {None})
                  for t in lloron["equipos"] for d in t["equipo"]), "llorón: EV sin cambios (la regla de siempre)")
    print(f"   Ditto/Unown/Wobbuffet/Wynaut en el lote de llorón (sin error): {seen_special}", flush=True)
    missing = {"DITTO", "UNOWN", "WOBBUFFET", "WYNAUT"} - set(seen_special)
    if missing:
        print(f"   AVISO: no han salido en este lote {sorted(missing)}; prueba con más semillas para cubrirlos")

    # ---- rival, sus 3 equipos y decisión interna: iguales a los del daily el mismo día ----
    section("RIVAL: en llorón, CINTIA y la decisión interna coinciden con las del daily el mismo día")
    decs = R.seed_decisions([t["semilla"] for t in daily["equipos"]])
    same_rival = same_event = same_real = 0
    teams_seen = set()
    for a, b in zip(daily["equipos"], lloron["equipos"]):
        same_rival += a["entrenador"] == b["entrenador"] and a["semilla"] == b["semilla"]
        same_event += a["especial"] == b["especial"]
        d = decs[a["semilla"]]
        ok = a["entrenador"] == RIVAL_IDS[d["equipo_rival"]] and a["especial"] == d["especial"] \
            and b["entrenador"] == a["entrenador"] and b["especial"] == a["especial"]
        same_real += ok
        teams_seen.add(d["equipo_rival"])
    n = len(daily["equipos"])
    check(same_rival == n, "el equipo de CINTIA de cada semilla es el mismo en daily y en llorón", f"({same_rival}/{n})")
    check(same_event == n, "la decisión interna (día de evento) de cada semilla es la misma en daily y en llorón", f"({same_event}/{n})")
    check(same_real == n, "y las dos son las que da dailymax_seed.h (código real compilado con gcc)", f"({same_real}/{n})")
    check(teams_seen == {0, 1, 2}, "salen los 3 equipos de CINTIA en el lote", f"{sorted(teams_seen)}")
    print(f"   {n} semillas: equipos de CINTIA iguales {same_rival}, decisión interna igual {same_event}; "
          f"{sum(1 for t in lloron['equipos'] if t['especial'])} días de evento", flush=True)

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
