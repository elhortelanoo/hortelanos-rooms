#!/usr/bin/env python3
"""Validador de generación. Falla (código 1) si entra contenido posterior a la generación máxima donde no debe.

Uso:  scripts/check-gen4.py RUTA_AL_ARBOL_DE_LA_EXPANSION [--max-gen 3|4]     (por defecto 4)

Comprueba:
  1. Configuración del motor: GEN_LATEST y las opciones de objetos/Pokémon en la generación máxima, Pokémon y
     evoluciones cruzadas posteriores apagados. Las ayudas modernas (eficacia, objetivos, MOVE INFO, última
     Poké Ball, afecto, correr, reaprender movimientos, colores de naturaleza, cambiar motes) siguen apagadas.
     El icono de categoría (físico/especial) está encendido desde la 4.ª gen. Los arreglos de Carga y de Amago
     siguen puestos.
  2. Los TRES equipos de CINTIA (overlay/data/dailymax_rivals.party Y lo que quedó en el árbol), con todos sus
     datos: 6 especies distintas, nivel 100, EV (máx. 252 por estadística y 510 en total), naturaleza, habilidad
     de la especie en Platino y de 4.ª gen (id <= 123), 4 movimientos distintos que la especie o sus preevoluciones
     aprenden en Platino (nivel, MT/MO, tutor o huevo), objeto existente con texto en castellano y sin repetir
     dentro del equipo, Spiritomb como primero de cada equipo, cabecera común y que el árbol lleve exactamente lo del overlay. IV: 31 en todo salvo en
     los Pokémon con Poder Oculto, cuyos IV (30 o 31) fijan el tipo esperado y una potencia de 70 (regla de 4.ª).
     También los identificadores de entrenador nuevos.
  3. El equipo del EVENTO ESPECIAL (overlay/data/dailymax_special.party): orden fijo de salida (Spiritomb, Dialga Origen,
     Palkia Origen, Togekiss, Garchomp, Giratina Origen), nivel 100, IV 31, EV, objeto de cada forma Origen, IA con
     Sequence Switching y SIN cambios voluntarios, y que Spiritomb, Togekiss y Garchomp son idénticos a los del equipo 3
     de CINTIA. Excepción de 8.ª gen: Dialga y Palkia Origen y sus dos objetos, SOLO ahí y solo para ese entrenador
     (los tres equipos de CINTIA y el generador del jugador siguen en la 4.ª). La legalidad en Platino de los movimientos
     de las tres formas Origen se avisa (no falla): los sets los decide Javier.
  4. Generador del jugador (overlay/src/daily_rules.c, generado desde room.json; dailymaximo_team.c y el común daily_team.c): especies 1-493 y movimientos 1-467; los legendarios
     son exactamente los 34 de la lista de abajo; la lista fija tiene exactamente los 24 objetos; Cinta Fuerte y
     Gafas Especiales solo entran condicionadas; y no nombra ningún otro objeto (Griseosfera queda fuera).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import locale_guard  # noqa: E402

ROOT = HERE.parent
GAME = ROOT / "pokeemerald-expansion"
MAX_GEN = locale_guard.MAX_GEN
GENERATOR_GEN = 4    # generación máxima del equipo del jugador

# Reglas del generador del jugador, escritas aquí aparte para que un cambio en el código se note.
LEGENDARY_IDS = [144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, 377, 378, 379, 380, 381, 382, 383, 384,
                 385, 386, 480, 481, 482, 483, 484, 485, 486, 487, 488, 490, 491, 492, 493]
FIXED_ITEMS = """LEFTOVERS SHELL_BELL CHOICE_BAND QUICK_CLAW KINGS_ROCK SCOPE_LENS BRIGHT_POWDER FOCUS_BAND WHITE_HERB
MENTAL_HERB LUM_BERRY SITRUS_BERRY CHESTO_BERRY LIECHI_BERRY SALAC_BERRY PETAYA_BERRY LIFE_ORB CHOICE_SPECS
CHOICE_SCARF FOCUS_SASH EXPERT_BELT WIDE_LENS RAZOR_CLAW CUSTAP_BERRY""".split()
TYPE_ITEMS = """SILK_SCARF BLACK_BELT SHARP_BEAK POISON_BARB SOFT_SAND HARD_STONE SILVER_POWDER SPELL_TAG METAL_COAT
CHARCOAL MYSTIC_WATER MIRACLE_SEED MAGNET TWISTED_SPOON NEVER_MELT_ICE DRAGON_FANG BLACK_GLASSES""".split()
CONDITIONAL_ITEMS = ["MUSCLE_BAND", "WISE_GLASSES"]
# Las 16 tablas de 4.ª gen: solo las lleva el Arceus de los días de evento (sArceusPlates de dailymaximo_team.c).
PLATES = [f"{n}_PLATE" for n in "FLAME SPLASH ZAP MEADOW ICICLE FIST TOXIC EARTH SKY MIND INSECT STONE SPOOKY DRACO DREAD IRON".split()]
RIVALS = ("TRAINER_HOL_CYNTHIA", "TRAINER_HOL_CYNTHIA_2", "TRAINER_HOL_CYNTHIA_3")
# Evento especial: entrenador propio, con el orden fijo de su equipo y las formas Origen (excepción acotada de 8.ª gen).
SPECIAL = "TRAINER_DAILYMAX_SPECIAL"
SPECIAL_ID = 639
SPECIAL_NAME = "VOLUS"
# Nombre en el árbol compilado: los ganchos ponen el de los textos del idioma de la ROM (scripts/build.sh --lang).
SPECIAL_TREE_NAME = {"es": SPECIAL_NAME, "en": "VOLO"}[os.environ.get("ROOM_LANG", "es")]
SPECIAL_ORDER = ["SPECIES_SPIRITOMB", "SPECIES_DIALGA_ORIGIN", "SPECIES_PALKIA_ORIGIN", "SPECIES_TOGEKISS", "SPECIES_GARCHOMP",
                 "SPECIES_GIRATINA_ORIGIN"]
# forma Origen -> (número nacional, generación, objeto de forma, habilidad de la forma en su juego)
ORIGIN_FORMS = {
    "SPECIES_GIRATINA_ORIGIN": (487, 4, "ITEM_GRISEOUS_ORB", "ABILITY_LEVITATE"),     # Platino
    "SPECIES_DIALGA_ORIGIN": (483, 8, "ITEM_ADAMANT_CRYSTAL", "ABILITY_PRESSURE"),    # Leyendas Pokémon: Arceus
    "SPECIES_PALKIA_ORIGIN": (484, 8, "ITEM_LUSTROUS_GLOBE", "ABILITY_PRESSURE"),     # Leyendas Pokémon: Arceus
}
SPECIAL_HEADER = {"Class": "Champion Frlg", "Pic": "Dailymax Special", "Gender": "Male", "Music": "Male",
                  "Double Battle": "No", "Mugshot": "Purple", "Name": SPECIAL_NAME}
WARNINGS: list[str] = []
STAT_NAMES = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")
# Poder Oculto en 4.ª gen: el tipo sale del bit 0 de cada IV y la potencia del bit 1 (ver battle_main.c y battle_util.c).
HP_TYPES = ["FIGHTING", "FLYING", "POISON", "GROUND", "ROCK", "BUG", "GHOST", "STEEL", "FIRE", "WATER", "GRASS",
            "ELECTRIC", "PSYCHIC", "ICE", "DRAGON", "DARK"]
HP_ORDER = ("HP", "Atk", "Def", "Spe", "SpA", "SpD")   # de menos a más peso en la fórmula
# Tipo de Poder Oculto que debe salir en cada Pokémon del encargo (por equipo y especie).
EXPECTED_HIDDEN_POWER = {
    ("TRAINER_HOL_CYNTHIA", "Spiritomb"): "FIGHTING", ("TRAINER_HOL_CYNTHIA", "Roserade"): "FIRE",
    ("TRAINER_HOL_CYNTHIA", "Milotic"): "GRASS",
    ("TRAINER_HOL_CYNTHIA_2", "Roserade"): "FIRE", ("TRAINER_HOL_CYNTHIA_2", "Milotic"): "GRASS",
    ("TRAINER_HOL_CYNTHIA_3", "Porygon-Z"): "GROUND", ("TRAINER_HOL_CYNTHIA_3", "Glaceon"): "GROUND"}
HIDDEN_POWER_BASE_POWER = 70
MAX_STAT_EVS, MAX_TOTAL_EVS = 252, 510
# Cabecera obligatoria de los tres (el nombre lo pone el enganche desde dailymax_texts.h).
HEADER = {"Class": "Champion Frlg", "Pic": "Hol Cynthia", "Gender": "Female", "Music": "Female",
          "Double Battle": "No", "Mugshot": "Purple"}
ERRORS: list[str] = []
rd = locale_guard.rd


def fail(msg: str) -> None:
    ERRORS.append(msg)


def define_value(path: Path, name: str) -> str | None:
    m = re.search(rf"^#define\s+{name}\s+(\S+)", rd(path), re.M)
    return m.group(1) if m else None


def species_config() -> dict[str, str]:
    out = {f"P_GEN_{g}_POKEMON": "TRUE" if g <= MAX_GEN else "FALSE" for g in range(1, 10)}
    out["P_CROSS_GENERATION_EVOS"] = "TRUE"
    # Las evoluciones cruzadas usan el valor original del motor hasta la generación máxima (5.ª y 7.ª no tienen).
    out.update({f"P_GEN_{g}_CROSS_EVOS": "P_CROSS_GENERATION_EVOS" if g <= MAX_GEN else "FALSE"
                for g in (2, 3, 4, 6, 8, 9)})
    out.update({"P_MEGA_EVOLUTIONS": "FALSE", "P_REGIONAL_FORMS": "FALSE"})
    return out


AIDS_OFF = {
    "B_RUN_TRAINER_BATTLE": "FALSE", "B_AFFECTION_MECHANICS": "FALSE",
    "B_SHOW_EFFECTIVENESS": "SHOW_EFFECTIVENESS_NEVER", "B_SHOW_TARGETS": "FALSE",
    "B_SHOW_MOVE_DESCRIPTION": "FALSE", "B_LAST_USED_BALL": "FALSE", "B_TRAINERS_KNOCK_OFF_ITEMS": "FALSE",
}
SUMMARY_OFF = {"P_SUMMARY_SCREEN_MOVE_RELEARNER": "FALSE", "P_SUMMARY_SCREEN_NATURE_COLORS": "FALSE",
               "P_SUMMARY_SCREEN_RENAME": "FALSE"}


def category_icon() -> str:
    return "TRUE" if MAX_GEN >= 4 else "FALSE"   # la separación físico/especial por movimiento es de 4.ª gen


def check_config() -> None:
    cfg = GAME / "include/config"
    gen = f"GEN_{MAX_GEN}"
    if define_value(cfg / "general.h", "GEN_LATEST") != gen:
        fail(f"CONFIG GEN_LATEST vale {define_value(cfg / 'general.h', 'GEN_LATEST')} y debe ser {gen}")
    expected = {
        "species_enabled.h": species_config(),
        "battle.h": {**AIDS_OFF, "B_SHOW_CATEGORY_ICON": category_icon(),
                     "B_PHYSICAL_SPECIAL_SPLIT": "GEN_LATEST", "B_UPDATED_MOVE_DATA": "GEN_LATEST",
                     "B_UPDATED_TYPE_MATCHUPS": "GEN_LATEST", "B_CRIT_MULTIPLIER": "GEN_LATEST",
                     "B_SLEEP_TURNS": "GEN_LATEST", "B_PARALYSIS_SPEED": "GEN_LATEST", "B_STURDY": "GEN_LATEST",
                     "B_ABILITY_WEATHER": "GEN_LATEST", "B_FAINT_SWITCH_IN": "GEN_LATEST"},
        "summary_screen.h": SUMMARY_OFF,
        "item.h": {"I_BERRY_PRICE": gen, "I_EXP_SHARE_ITEM": gen},
        "pokemon.h": {"P_UPDATED_TYPES": "GEN_LATEST", "P_UPDATED_STATS": "GEN_LATEST",
                      "P_UPDATED_ABILITIES": "GEN_LATEST", "P_LVL_UP_LEARNSETS": "GEN_LATEST",
                      "P_TM_LITERACY": gen, "P_SHOW_TERA_TYPE": gen},
    }
    for fname, items in expected.items():
        for name, want in items.items():
            got = define_value(cfg / fname, name)
            if got != want:
                fail(f"CONFIG {fname}: {name} vale {got} y debe ser {want}")
    # Nada fijado a mano en una generación posterior (salvo el mapa del mundo: OW_*, y las definiciones GEN_*).
    later = f"GEN_[{MAX_GEN + 1}-9]\\w*|GEN_CHAMPIONS"
    for f in sorted(cfg.glob("*.h")):
        if f.name == "test.h":
            continue
        for m in re.finditer(rf"^#define\s+(\w+)\s+({later})\b", rd(f), re.M):
            if m.group(1).startswith(("OW_", "GEN_")):
                continue
            fail(f"CONFIG {f.name}: {m.group(1)} está fijado en {m.group(2)} (debe ser {gen} o GEN_LATEST)")


def effective_expected() -> dict[str, str]:
    gen = f"GEN_{MAX_GEN}"
    return {
        "GEN_LATEST": gen, **species_config(), **AIDS_OFF, "B_SHOW_CATEGORY_ICON": category_icon(), **SUMMARY_OFF,
        "I_BERRY_PRICE": gen, "I_EXP_SHARE_ITEM": gen, "P_TM_LITERACY": gen, "P_SHOW_TERA_TYPE": gen,
        "B_UPDATED_MOVE_DATA": "GEN_LATEST",
        "C_HIDE_CONTEST_DATA": "TRUE",   # en Rojo Fuego no hay concursos: sin página «MOV. CONCURSO», ni corazones ni categorías
    }


def check_effective_config() -> None:
    """Valor EFECTIVO de cada opción: lo que ve el compilador tras procesar todos los #include (no el texto de un
    archivo suelto). Así se detecta una opción que otro archivo vuelva a encender."""
    import subprocess

    # Solo los archivos de opciones (global.h necesita archivos que se generan al compilar).
    src = "".join(f'#include "config/{n}.h"\n' for n in
                  ("general", "battle", "item", "pokemon", "species_enabled", "summary_screen", "contest"))
    cmd = ["arm-none-eabi-gcc", "-E", "-dM", "-x", "c", "-", "-I", "include", "-I", "gflib", "-I", ".",
           "-DMODERN=1", "-DFIRERED=1", "-DGAME_VERSION=VERSION_FIRE_RED", "-DGAME_LANGUAGE=LANGUAGE_ENGLISH"]
    try:
        out = subprocess.run(cmd, input=src, text=True, capture_output=True, cwd=GAME, timeout=120)
    except FileNotFoundError:
        fail("CONFIG EFECTIVA: no hay arm-none-eabi-gcc para evaluarla")
        return
    if out.returncode != 0:
        fail("CONFIG EFECTIVA: el preprocesador falló: " + " | ".join(out.stderr.strip().splitlines()[:3])[:400])
        return
    defs = {}
    for line in out.stdout.splitlines():
        m = re.match(r"#define (\w+) (.*)", line)
        if m:
            defs[m.group(1)] = m.group(2).strip()
    for name, want in effective_expected().items():
        got = defs.get(name)
        if got != want:
            fail(f"CONFIG EFECTIVA: {name} vale {got} y debe ser {want}")


def check_modern_aids_in_code() -> None:
    """Ayudas modernas que NO dependen de una opción de configuración (están escritas en el código)."""
    ss = rd(GAME / "src/pokemon_summary_screen.c")
    # Hoja de datos (memo del entrenador): el nombre de la naturaleza se resalta en rojo en Esmeralda.
    m = re.search(r'sMemoNatureTextColor\[\]\s*=\s*_\("([^"]*)"\)', ss)
    misc = re.search(r'sMemoMiscTextColor\[\]\s*=\s*_\("([^"]*)"\)', ss)
    if not m or not misc:
        fail("AYUDAS: no encuentro sMemoNatureTextColor / sMemoMiscTextColor en pokemon_summary_screen.c")
    elif m.group(1) != misc.group(1) or "RED" in m.group(1):
        fail(f"AYUDAS: la naturaleza sale resaltada en la hoja de datos (sMemoNatureTextColor = «{m.group(1)}»)")


def check_contests_hidden() -> None:
    """Los concursos no existen en Rojo Fuego: la ficha no debe tener la página «MOV. CONCURSO»."""
    ss = rd(GAME / "src/pokemon_summary_screen.c")
    if not re.search(r"maxPageIndex\s*=\s*PSS_PAGE_COUNT\s*-\s*\(C_HIDE_CONTEST_DATA\s*\?\s*2\s*:\s*1\)", ss):
        fail("CONCURSOS: pokemon_summary_screen.c ya no oculta la página de concursos con C_HIDE_CONTEST_DATA")
    # Que la configuración efectiva esté en TRUE se comprueba en check_effective_config().
    cfg = rd(GAME / "include/config/contest.h")
    m = re.search(r"#define\s+C_HIDE_CONTEST_DATA\s+(\w+)", cfg)
    if not m or m.group(1) != "TRUE":
        fail(f"CONCURSOS: C_HIDE_CONTEST_DATA debe ser TRUE (vale {m.group(1) if m else 'no existe'})")


def check_engine_fixes() -> None:
    """Carga no tiene subida de estadística antes de la 5.ª gen: sin este arreglo el combate se queda bloqueado."""
    src = rd(GAME / "src/battle_move_resolution.c")
    if "if (B_UPDATED_MOVE_DATA < GEN_5 && cv->moveEffect == EFFECT_CHARGE)" not in src:
        fail("CARGA: falta el arreglo de Carga en src/battle_move_resolution.c (patch-dailymaximo-hooks.py)")
    if not re.search(r"if \(B_UPDATED_MOVE_DATA < GEN_5 && cv->move == MOVE_FEINT\s*"
                     r"&& gProtectStructs\[cv->battlerDef\]\.protected == PROTECT_NONE\)", src):
        fail("AMAGO: falta el arreglo de Amago en src/battle_move_resolution.c (patch-dailymaximo-hooks.py)")


def name_to_const(prefix: str, name: str) -> str:
    n = re.sub(r"\s*\([MF]\)\s*$", "", name.strip())
    n = re.sub(r"[^A-Za-z0-9]+", "_", n).strip("_").upper()
    return prefix + n


def parse_party(text: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for m in re.finditer(r"=== (TRAINER_(?:HOL|DAILYMAX)_\w+) ===\n(.*?)(?=\n=== |\Z)", text, re.S):
        trainer, body = m.group(1), m.group(2)
        mons = []
        for chunk in re.split(r"\n\s*\n", body.strip())[1:]:
            lines = [l.rstrip() for l in chunk.strip().split("\n")]
            if not lines or lines[0].startswith(("Name:", "Class:")):
                continue
            mon = {"species": lines[0], "item": None, "ability": None, "nature": None, "level": None,
                   "ivs": None, "evs": None, "moves": [], "other": []}
            if " @ " in lines[0]:
                mon["species"], mon["item"] = [x.strip() for x in lines[0].split(" @ ", 1)]
            for l in lines[1:]:
                if l.startswith("Ability:"):
                    mon["ability"] = l.split(":", 1)[1].strip()
                elif l.startswith("Level:"):
                    mon["level"] = l.split(":", 1)[1].strip()
                elif l.startswith(("IVs:", "EVs:")):
                    mon["ivs" if l.startswith("IVs:") else "evs"] = l.split(":", 1)[1].strip()
                elif re.fullmatch(r"\w+ Nature", l):
                    mon["nature"] = l.split()[0]
                elif l.startswith("- "):
                    mon["moves"].append(l[2:].strip())
                else:
                    mon["other"].append(l)
            mons.append(mon)
        out[trainer] = mons
    return out


def parse_spread(text: str | None) -> dict[str, int] | None:
    """«4 HP / 252 Atk / …» con las seis estadísticas, cada una una vez; None si no se entiende."""
    parts = [p.split() for p in (text or "").split("/")]
    if len(parts) != 6 or any(len(p) != 2 or not p[0].isdigit() for p in parts):
        return None
    out = {name: int(value) for value, name in parts}
    return out if sorted(out) == sorted(STAT_NAMES) else None


def parse_header(text: str, trainer: str) -> dict[str, str]:
    m = re.search(rf"=== {trainer} ===\n(.*?)\n\s*\n", text, re.S)
    return dict(l.split(": ", 1) for l in m.group(1).split("\n") if ": " in l) if m else {}


class Rules:
    """Lo que hace falta para juzgar un Pokémon rival: motor, castellano disponible y datos de Platino."""

    def __init__(self):
        inc = GAME / "include/constants"
        self.species = locale_guard.consts(inc / "species.h", "SPECIES_")
        self.moves = locale_guard.enum_consts(inc / "moves.h", "MOVE_")
        self.abilities = locale_guard.enum_consts(inc / "abilities.h", "ABILITY_")
        self.items = locale_guard.consts(inc / "items.h", "ITEM_")
        self.natures = locale_guard.consts(inc / "pokemon.h", "NATURE_")
        items_es = json.loads(rd(ROOT / "locale/es/src/data/items.json"))["items"]
        translated = {i["itemId"] for i in items_es} | set(locale_guard.gen4_texts(ROOT)["items"])
        self.allowed_items = {self.items[i] for i in translated if i in self.items and i != "ITEM_NONE"}
        learn = json.loads(rd(ROOT / "tests/reference/platinum_learnsets.json"))
        extra = json.loads(rd(ROOT / "tests/reference/platinum_rival_moves.json"))
        if learn["commit"] != extra["commit"]:
            fail("REFERENCIA: platinum_learnsets.json y platinum_rival_moves.json son de commits distintos")
        move_id = {name: row["id"] for name, row in learn["movimientos"].items()}
        self.level_tm = {
            row["id"]: ({move_id[m] for _, m in row["nivel"]} | {move_id[learn["maquinas"][c]] for c in row["mt"]})
            for row in learn["especies"].values()}
        self.extra = {int(k): v for k, v in extra["especies"].items()}
        abilities = json.loads(rd(ROOT / "data/gen4/species_abilities.json"))["species"]
        self.species_abilities = {int(k): set(v["abilities"]) - {0} for k, v in abilities.items()}

    def legal_moves(self, dex: int) -> set[int]:
        out: set[int] = set()
        seen: set[int] = set()
        while dex and dex not in seen:
            seen.add(dex)
            row = self.extra.get(dex, {})
            out |= self.level_tm.get(dex, set()) | set(row.get("huevo", [])) | set(row.get("tutor", []))
            dex = row.get("pre", 0)
        return out


def check_mon(rules: Rules, trainer: str, where: str, mon: dict) -> None:
    last = locale_guard.GEN_LAST[MAX_GEN]
    gens = f"1.ª-{MAX_GEN}.ª gen"
    sc = name_to_const("SPECIES_", mon["species"])
    dex = rules.species.get(sc, 0)
    where = f"{where} {mon['species']}"
    origin = ORIGIN_FORMS.get(sc) if trainer == SPECIAL else None   # la excepción vale solo para el evento especial
    if origin is not None:
        dex = origin[0]
    elif not 1 <= dex <= last["species"]:
        fail(f"{where}: la especie no es de {gens} ({sc})")
        return
    if mon["other"]:
        fail(f"{where}: líneas que el validador no revisa {mon['other']}")
    if mon["level"] != "100":
        fail(f"{where}: el nivel debe ser 100 (pone {mon['level']})")
    ivs, evs = parse_spread(mon["ivs"]), parse_spread(mon["evs"])
    if ivs is None or any(v not in (30, 31) for v in ivs.values()):
        fail(f"{where}: los IV deben ser 30 o 31 en las seis estadísticas (pone «{mon['ivs']}»)")
    elif "Hidden Power" in mon["moves"]:
        type_bits = sum((ivs[n] & 1) << i for i, n in enumerate(HP_ORDER))
        power_bits = sum(((ivs[n] >> 1) & 1) << i for i, n in enumerate(HP_ORDER))
        got_type = HP_TYPES[type_bits * 15 // 63]
        got_power = 40 * power_bits // 63 + 30
        want_type = EXPECTED_HIDDEN_POWER.get((trainer, re.sub(r"\s*\([MF]\)\s*$", "", mon["species"])))
        if want_type is None:
            fail(f"{where}: lleva Poder Oculto y el validador no sabe qué tipo debe tener")
        elif got_type != want_type:
            fail(f"{where}: con esos IV Poder Oculto es de tipo {got_type} y debe ser {want_type}")
        if got_power != HIDDEN_POWER_BASE_POWER:
            fail(f"{where}: con esos IV Poder Oculto tiene potencia {got_power} y debe tener {HIDDEN_POWER_BASE_POWER}")
    elif set(ivs.values()) != {31}:
        fail(f"{where}: sin Poder Oculto los IV deben ser 31 en las seis estadísticas (pone «{mon['ivs']}»)")
    if evs is None:
        fail(f"{where}: faltan los EV de las seis estadísticas (pone «{mon['evs']}»)")
    elif max(evs.values()) > MAX_STAT_EVS or sum(evs.values()) > MAX_TOTAL_EVS:
        fail(f"{where}: EV ilegales «{mon['evs']}» (máx. {MAX_STAT_EVS} por estadística y {MAX_TOTAL_EVS} en total)")
    if name_to_const("NATURE_", mon["nature"] or "") not in rules.natures:
        fail(f"{where}: naturaleza «{mon['nature']}» desconocida o ausente")
    ability = rules.abilities.get(name_to_const("ABILITY_", mon["ability"] or ""))
    if ability is not None and ability > locale_guard.GEN_LAST[MAX_GEN]["abilities"]:
        fail(f"{where}: «{mon['ability']}» no es una habilidad de {gens}")
    allowed = rules.species_abilities.get(dex, set())
    if origin is not None:
        allowed = {rules.abilities[origin[3]]}
    if ability not in allowed:
        fail(f"{where}: «{mon['ability']}» no es una habilidad suya en Platino")
    if len(mon["moves"]) != 4 or len(set(mon["moves"])) != 4:
        fail(f"{where}: deben ser 4 movimientos distintos (pone {mon['moves']})")
    legal = rules.legal_moves(dex)
    for name in mon["moves"]:
        move = rules.moves.get(name_to_const("MOVE_", name), 0)
        if not 1 <= move <= last["moves"]:
            fail(f"{where}: el movimiento «{name}» no es de {gens}")
        elif move not in legal:
            message = f"{where}: no puede aprender «{name}» en Platino (nivel, MT/MO, tutor o huevo, ni su preevolución)"
            if origin is not None:
                WARNINGS.append(message + " [aviso: set de Javier, no se cambia]")   # decisión de Javier
            else:
                fail(message)
    if not mon["item"] or rules.items.get(name_to_const("ITEM_", mon["item"])) not in rules.allowed_items:
        fail(f"{where}: objeto «{mon['item']}» ausente, inexistente o sin texto en castellano")
    if origin is not None and name_to_const("ITEM_", mon["item"] or "") != origin[2]:
        fail(f"{where}: la forma Origen exige {origin[2]} y lleva «{mon['item']}»")


def check_parties(overlay: str, tree: str | None) -> None:
    rules = Rules()
    sources = [("overlay", overlay)] + ([("árbol", tree)] if tree is not None else [])
    for label, text in sources:
        parties = parse_party(text)
        headers = []
        for trainer in RIVALS:
            mons = parties.get(trainer)
            where = f"RIVALES ({label}) {trainer}"
            if mons is None:
                fail(f"{where}: falta")
                continue
            header = parse_header(text, trainer)
            headers.append(header)
            for key, want in HEADER.items():
                if header.get(key) != want:
                    fail(f"{where}: «{key}» debe ser «{want}» (pone «{header.get(key)}»)")
            if len(mons) != 6:
                fail(f"{where}: tiene {len(mons)} Pokémon y deben ser exactamente 6")
            names = [name_to_const("SPECIES_", m["species"]) for m in mons]
            if names and names[0] != "SPECIES_SPIRITOMB":
                fail(f"{where}: el primer Pokémon (el que abre el combate) debe ser Spiritomb, no {mons[0]['species']}")
            if len(set(names)) != len(names):
                fail(f"{where}: hay especies repetidas")
            for mon in mons:
                check_mon(rules, trainer, where, mon)
            held = [m["item"] for m in mons if m["item"]]
            for item in sorted({i for i in held if held.count(i) > 1}):
                fail(f"{where}: el objeto «{item}» está repetido dentro del equipo")
        if len({(h.get("AI"), h.get("Name")) for h in headers}) > 1 or any(not h.get("AI") for h in headers):
            fail(f"RIVALES ({label}): los tres equipos deben tener el mismo nombre y la misma IA")
    if tree is not None:
        a, b = parse_party(overlay), parse_party(tree)
        for trainer in RIVALS:
            if a.get(trainer) != b.get(trainer):
                fail(f"RIVALES {trainer}: el árbol no lleva el equipo del overlay (¿falta aplicar los ganchos?)")
    ids_file = GAME / "include/constants/opponents_frlg.h"
    ids = {name: define_value(ids_file, name) for name in RIVALS + ("TRAINERS_COUNT_FRLG",)}
    if any(v is None or not v.isdigit() for v in ids.values()):
        fail(f"RIVALES: faltan identificadores de entrenador {ids}")
        return
    count = int(ids.pop("TRAINERS_COUNT_FRLG"))
    numbers = [int(v) for v in ids.values()]
    if len(set(numbers)) != len(numbers) or max(numbers) >= count:
        fail(f"RIVALES: identificadores repetidos o fuera del contador ({ids}, TRAINERS_COUNT_FRLG {count})")
    others = re.findall(r"^#define\s+(TRAINER_\w+)\s+(\d+)\s*$", rd(ids_file), re.M)
    clash = [n for n, v in others if int(v) in numbers and n not in ids]
    if clash:
        fail(f"RIVALES: identificadores compartidos con {clash}")


def check_special(overlay: str, tree: str | None, rivals: str) -> None:
    """Equipo del evento especial (ver cabecera de overlay/data/dailymax_special.party)."""
    rules = Rules()
    for label, text in [("overlay", overlay)] + ([("árbol", tree)] if tree is not None else []):
        where = f"EVENTO ({label})"
        mons = parse_party(text).get(SPECIAL)
        if mons is None:
            fail(f"{where}: falta {SPECIAL}")
            continue
        header = parse_header(text, SPECIAL)
        for key, want in (SPECIAL_HEADER | ({"Name": SPECIAL_TREE_NAME} if label == "árbol" else {})).items():
            if header.get(key) != want:
                fail(f"{where}: «{key}» debe ser «{want}» (pone «{header.get(key)}»)")
        ai = [x.strip() for x in header.get("AI", "").split("/")]
        if "Sequence Switching" not in ai or any(x in ai for x in ("Smart Switching", "Smart Mon Choices", "Randomize Switchin")):
            fail(f"{where}: la IA debe llevar Sequence Switching y ninguna de Smart Switching / Smart Mon Choices / "
                 f"Randomize Switchin (pone «{header.get('AI')}»); si no, cambiaría de Pokémon por su cuenta")
        names = [name_to_const("SPECIES_", m["species"]) for m in mons]
        if names != SPECIAL_ORDER:
            fail(f"{where}: el orden de salida debe ser {SPECIAL_ORDER} (es {names})")
        for mon in mons:
            check_mon(rules, SPECIAL, where, mon)
        held = [m["item"] for m in mons if m["item"]]
        for item in sorted({i for i in held if held.count(i) > 1}):
            fail(f"{where}: el objeto «{item}» está repetido dentro del equipo")
        # Spiritomb, Togekiss y Garchomp: idénticos a los del equipo 3 de CINTIA (género incluido).
        third = {name_to_const("SPECIES_", m["species"]): m
                 for m in parse_party(rivals if label == "overlay" else text).get("TRAINER_HOL_CYNTHIA_3", [])}
        for mon in mons:
            sc = name_to_const("SPECIES_", mon["species"])
            if sc in ("SPECIES_SPIRITOMB", "SPECIES_TOGEKISS", "SPECIES_GARCHOMP") and third.get(sc) != mon:
                fail(f"{where}: {mon['species']} no coincide con el del equipo 3 de CINTIA")
    ids_file = GAME / "include/constants/opponents_frlg.h"
    number = define_value(ids_file, SPECIAL)
    count = define_value(ids_file, "TRAINERS_COUNT_FRLG")
    if number != str(SPECIAL_ID) or count != str(SPECIAL_ID + 1):
        fail(f"EVENTO: {SPECIAL} debe ser {SPECIAL_ID} y TRAINERS_COUNT_FRLG {SPECIAL_ID + 1} (son {number} y {count})")
    others = [n for n, v in re.findall(r"^#define\s+(TRAINER_\w+)\s+(\d+)\s*$", rd(ids_file), re.M)
              if v == str(SPECIAL_ID) and n != SPECIAL]
    if others:
        fail(f"EVENTO: el id {SPECIAL_ID} también es de {others}")
    seed = rd(ROOT / "overlay/include/dailymax_seed.h")
    decisions = re.findall(r"#define\s+DAILYMAX_DECISION_\w+\s+(\d+)u", seed)
    if len(decisions) != len(set(decisions)) or "DAILYMAX_DECISION_SPECIAL" not in seed:
        fail("EVENTO: las decisiones de la semilla deben tener números distintos (el evento, uno propio)")
    # La excepción de 8.ª gen no puede colarse en CINTIA ni en el jugador.
    for label, text in [("overlay", overlay)]:
        for trainer in RIVALS:
            for mon in parse_party(text).get(trainer, []):
                if name_to_const("SPECIES_", mon["species"]) in ORIGIN_FORMS or "Crystal" in (mon["item"] or "") \
                        or "Globe" in (mon["item"] or ""):
                    fail(f"EVENTO: {trainer} lleva una forma Origen o su objeto: solo puede el evento especial")


def check_selection() -> None:
    """La elección por semilla tiene que ofrecer exactamente los equipos que valida este script."""
    header = rd(ROOT / "overlay/include/dailymax_seed.h")
    m = re.search(r"#define\s+DAILYMAX_RIVAL_TEAM_COUNT\s+(\d+)u?\b", header)
    if not m or int(m.group(1)) != len(RIVALS):
        fail(f"SEMILLA: DAILYMAX_RIVAL_TEAM_COUNT debe ser {len(RIVALS)}")
    src = rd(ROOT / "overlay/src/dailymaximo.c")
    table = re.search(r"sRivalTeams\[\]\s*=\s*\{([^}]*)\}", src)
    listed = tuple(re.findall(r"TRAINER_\w+", table.group(1))) if table else ()
    if listed != RIVALS:
        fail(f"SEMILLA: sRivalTeams debe listar {RIVALS} (lista {listed})")
    hol = rd(GAME / "src/hall_of_legends.c")
    if re.search(r"(->|\.)trainerId\b", hol) or "DailyMax_GetTrainerId(a)" not in hol:
        fail("SEMILLA: hall_of_legends.c no pide el equipo a DailyMax_GetTrainerId (patch-dailymaximo-hooks.py)")


def check_generator() -> None:
    # Reglas de la room (generadas de room.json), sus datos de aprendizaje y el generador común, que nombra los objetos condicionales.
    src = "\n".join(rd(p) for p in (ROOT / "overlay/src/daily_rules.c", ROOT / "overlay/src/dailymaximo_team.c", GAME / "src/daily_team.c"))
    src_nc = re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)
    c_spec = locale_guard.enum_consts(GAME / "include/constants/species.h", "SPECIES_")
    c_move = locale_guard.enum_consts(GAME / "include/constants/moves.h", "MOVE_")
    c_item = locale_guard.consts(GAME / "include/constants/items.h", "ITEM_")
    allowed = {"SPECIES_NONE", "SPECIES_GEN4_END", "MOVE_NONE", "ITEM_NONE", "MOVES_COUNT_GEN4"}
    last = locale_guard.GEN_LAST[GENERATOR_GEN]
    gens = f"1.ª-{GENERATOR_GEN}.ª gen"
    for s in sorted(set(re.findall(r"\bSPECIES_[A-Z0-9_]+\b", src_nc)) - allowed):
        if s not in c_spec or not 1 <= c_spec[s] <= last["species"]:
            fail(f"GENERADOR: {s} no es de {gens}")
    for m in sorted(set(re.findall(r"\bMOVE_[A-Z0-9_]+\b", src_nc)) - allowed):
        if m not in c_move or not 1 <= c_move[m] <= last["moves"]:
            fail(f"GENERADOR: {m} no es de {gens}")
    for banned in ("ORIGIN", "ADAMANT_CRYSTAL", "LUSTROUS_GLOBE", "GRISEOUS"):
        if banned in src_nc:
            fail(f"GENERADOR: nombra «{banned}»: las formas Origen y sus objetos son solo del evento especial")
    if not re.search(r"#define\s+SPECIES_GEN4_END\s+SPECIES_ARCEUS\b", src_nc):
        fail("GENERADOR: SPECIES_GEN4_END debe ser SPECIES_ARCEUS (493)")

    def listed(name: str, prefix: str) -> list[str]:
        block = re.search(name + r"\[[^\]]*\]\s*=\s*\{(.*?)\};", src_nc, re.S)
        return re.findall(rf"\b{prefix}[A-Z0-9_]+\b", block.group(1)) if block else []

    legends = sorted(c_spec.get(s, -1) for s in listed("sLegendaries", "SPECIES_"))
    if legends != LEGENDARY_IDS:
        fail(f"GENERADOR: sLegendaries tiene {len(legends)} especies y deben ser las {len(LEGENDARY_IDS)} de la regla "
             f"(sobran {sorted(set(legends) - set(LEGENDARY_IDS))}, faltan {sorted(set(LEGENDARY_IDS) - set(legends))})")
    fixed = listed("sBattleItems", "ITEM_")
    want = [f"ITEM_{n}" for n in FIXED_ITEMS]
    if sorted(fixed) != sorted(want):
        fail(f"GENERADOR: sBattleItems debe tener los {len(want)} objetos de la regla (sobran "
             f"{sorted(set(fixed) - set(want))}, faltan {sorted(set(want) - set(fixed))}, hay {len(fixed)})")
    boost = [i for i in listed("sTypeBoostItems", "ITEM_") if i != "ITEM_NONE"]
    if sorted(boost) != sorted(f"ITEM_{n}" for n in TYPE_ITEMS):
        fail("GENERADOR: sTypeBoostItems no son los 17 potenciadores de tipo")
    plates = listed("sArceusPlates", "ITEM_")
    if sorted(plates) != sorted(f"ITEM_{n}" for n in PLATES) or len(re.findall(r"\bITEM_\w+_PLATE\b", src_nc)) != len(PLATES):
        fail("GENERADOR: las 16 tablas de 4.ª gen van en sArceusPlates, una vez cada una y en ningún otro sitio")
    named = set(re.findall(r"\bITEM_[A-Z0-9_]+\b", src_nc)) - allowed - set(plates)
    expected = {f"ITEM_{n}" for n in FIXED_ITEMS + TYPE_ITEMS + CONDITIONAL_ITEMS}
    for i in sorted(named - expected):
        fail(f"GENERADOR: {i} no puede salir en el sorteo")
    for i in sorted(expected - named):
        fail(f"GENERADOR: falta {i}")
    for i in sorted(expected & set(c_item)):
        if c_item[i] == 0:
            fail(f"GENERADOR: {i} no existe en el motor")
    for cond, flag in zip(CONDITIONAL_ITEMS, ("hasPhysical", "hasSpecial")):
        if not re.search(rf"if \([^;{{}}]*\b{flag}\)\s*items\[count\+\+\] = ITEM_{cond};", src_nc) \
                or len(re.findall(rf"\bITEM_{cond}\b", src_nc)) != 1:
            fail(f"GENERADOR: ITEM_{cond} solo puede entrar en el sorteo si {flag}")


def main() -> int:
    global GAME, MAX_GEN
    ap = argparse.ArgumentParser(description="Validador de generación")
    ap.add_argument("game", nargs="?", default=str(GAME))
    ap.add_argument("--max-gen", type=int, choices=sorted(locale_guard.GEN_LAST), default=MAX_GEN)
    args = ap.parse_args()
    GAME, MAX_GEN = Path(args.game).resolve(), args.max_gen
    check_config()
    check_effective_config()
    check_modern_aids_in_code()
    check_contests_hidden()
    check_engine_fixes()
    tree_party = GAME / "src/data/trainers_frlg.party"
    check_parties(rd(ROOT / "overlay/data/dailymax_rivals.party"), rd(tree_party) if tree_party.exists() else None)
    check_special(rd(ROOT / "overlay/data/dailymax_special.party"), rd(tree_party) if tree_party.exists() else None,
                  rd(ROOT / "overlay/data/dailymax_rivals.party"))
    check_selection()
    check_generator()
    if ERRORS:
        print(f"check-gen4: {len(ERRORS)} PROBLEMAS", file=sys.stderr)
        for e in ERRORS:
            print("  - " + e, file=sys.stderr)
        return 1
    for w in WARNINGS:
        print("  AVISO " + w)
    print(f"check-gen4: OK (configuración y los {len(RIVALS)} equipos de la rival hasta la {MAX_GEN}.ª gen; generador "
          f"hasta la {GENERATOR_GEN}.ª, con {len(LEGENDARY_IDS)} legendarios y {len(FIXED_ITEMS)} objetos fijos).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
