#!/usr/bin/env python3
"""Genera la ficha de los equipos de CINTIA (estadísticas a nivel 100, EV, IV, objeto, movimientos).

  python3 tools/ficha_equipos.py [pokeemerald-expansion] > docs/equipos-cintia.md

Lee overlay/data/dailymax_rivals.party. Estadísticas base: tests/reference/platinum_learnsets.json (Platino).
Tipo, categoría y potencia de los movimientos: de la ROM ya compilada (tools/engine_data.py), por eso hay que
ejecutarlo donde esté el árbol compilado (en Windows, dentro de WSL). Los nombres de los movimientos salen de
locale/es/moves_full_es.json; los de objetos, habilidades y naturalezas, de las equivalencias de la cabecera del .party.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import engine_data  # noqa: E402

GAME = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "pokeemerald-expansion"
STAT_KEYS = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
STAT_ES = ["PS", "Ataque", "Defensa", "At. Esp.", "Def. Esp.", "Velocidad"]
# base de Platino: [PS, Ataque, Defensa, Velocidad, At. Esp., Def. Esp.] -> orden de la ficha
BASE_ORDER = [0, 1, 2, 4, 5, 3]
NATURES = {  # nombre: (sube, baja) como índices de STAT_KEYS (1..5)
    "Quiet": (3, 5), "Timid": (5, 1), "Careful": (4, 3), "Calm": (4, 1), "Jolly": (5, 3),
    "Adamant": (1, 3), "Bold": (2, 1), "Modest": (3, 1),
}
NATURE_ES = {"Quiet": "Mansa", "Timid": "Miedosa", "Careful": "Cauta", "Calm": "Serena", "Jolly": "Alegre",
             "Adamant": "Firme", "Bold": "Osada", "Modest": "Modesta"}
ITEM_ES = {"Spooky Plate": "Tabla Terror", "Focus Sash": "Banda Aguante", "Leftovers": "Restos",
           "Life Orb": "Vidasfera", "Choice Specs": "Gafas Elección", "Lum Berry": "Baya Ziuela",
           "Black Sludge": "Lodo Negro", "Choice Scarf": "Pañuelo Elección", "Haban Berry": "Baya Anjiro"}
ABILITY_ES = {"Pressure": "Presión", "Poison Point": "Punto Tóxico", "Sticky Hold": "Viscosidad",
              "Inner Focus": "Foco Interno", "Marvel Scale": "Escama Especial", "Sand Veil": "Velo Arena",
              "Serene Grace": "Dicha", "Adaptability": "Adaptable", "Snow Cloak": "Manto Níveo"}
HP_TYPES = ["Lucha", "Volador", "Veneno", "Tierra", "Roca", "Bicho", "Fantasma", "Acero", "Fuego", "Agua",
            "Planta", "Eléctrico", "Psíquico", "Hielo", "Dragón", "Siniestro"]
TYPE_ES = {"NORMAL": "Normal", "FIGHTING": "Lucha", "FLYING": "Volador", "POISON": "Veneno", "GROUND": "Tierra",
           "ROCK": "Roca", "BUG": "Bicho", "GHOST": "Fantasma", "STEEL": "Acero", "FIRE": "Fuego", "WATER": "Agua",
           "GRASS": "Planta", "ELECTRIC": "Eléctrico", "PSYCHIC": "Psíquico", "ICE": "Hielo", "DRAGON": "Dragón",
           "DARK": "Siniestro", "MYSTERY": "???"}
CATEGORY_ES = {"PHYSICAL": "Físico", "SPECIAL": "Especial", "STATUS": "Estado"}
TEAM_TITLES = {"TRAINER_HOL_CYNTHIA": "Equipo 1 (Diamante/Perla) — `?seed=9`",
               "TRAINER_HOL_CYNTHIA_2": "Equipo 2 (Platino) — `?seed=1`",
               "TRAINER_HOL_CYNTHIA_3": "Equipo 3 (nuevo) — `?seed=4`"}


def const_name(prefix: str, name: str) -> str:
    return prefix + re.sub(r"[^A-Z0-9]+", "_", name.upper().replace("'", "")).strip("_")


def parse(path: Path) -> dict[str, list[dict]]:
    teams: dict[str, list[dict]] = {}
    cur = None
    mon = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        m = re.match(r"=== (\w+) ===", line)
        if m:
            cur = teams.setdefault(m.group(1), [])
            mon = None
            continue
        if cur is None or not line or line.startswith(("/*", "*", "Name:", "Class:", "Pic:", "Gender:", "Music:",
                                                       "Double", "AI:", "Mugshot:")):
            continue
        m = re.match(r"(.+?)(?: \((\w)\))?(?: @ (.+))?$", line)
        if line.startswith("- "):
            mon["moves"].append(line[2:])
        elif line.startswith("Ability:"):
            mon["ability"] = line.split(":", 1)[1].strip()
        elif line.endswith("Nature"):
            mon["nature"] = line.split()[0]
        elif line.startswith("Level:"):
            mon["level"] = int(line.split(":")[1])
        elif line.startswith(("IVs:", "EVs:")):
            key = "ivs" if line.startswith("IVs") else "evs"
            vals = {k: 31 if key == "ivs" else 0 for k in STAT_KEYS}
            for num, stat in re.findall(r"(\d+) (\w+)", line):
                vals[stat] = int(num)
            mon[key] = vals
        elif m:
            mon = {"species": m.group(1), "gender": m.group(2), "item": m.group(3), "moves": [],
                   "ivs": {k: 31 for k in STAT_KEYS}, "evs": {k: 0 for k in STAT_KEYS}}
            cur.append(mon)
    return teams


def stats(base: list[int], ivs: dict, evs: dict, level: int, nature: str) -> list[int]:
    up, down = NATURES[nature]
    out = []
    for i, key in enumerate(STAT_KEYS):
        b, iv, ev = base[i], ivs[key], evs[key]
        core = (2 * b + iv + ev // 4) * level // 100
        if i == 0:
            out.append(core + level + 10)
        else:
            value = core + 5
            value = value * 11 // 10 if i == up else value * 9 // 10 if i == down else value
            out.append(value)
    return out


def hidden_power_type(ivs: dict) -> str:
    bits = [ivs[k] & 1 for k in ("HP", "Atk", "Def", "Spe", "SpA", "SpD")]
    return HP_TYPES[sum(b << i for i, b in enumerate(bits)) * 15 // 63]


def main() -> None:
    teams = parse(ROOT / "overlay/data/dailymax_rivals.party")
    ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))["especies"]
    names_es = json.loads((ROOT / "locale/es/moves_full_es.json").read_text(encoding="utf-8"))
    data, c = engine_data.load(GAME), engine_data.constants(GAME)
    type_by_id = {v: k.replace("TYPE_", "") for k, v in c["types"].items()}
    cat_by_id = {v: k.replace("DAMAGE_CATEGORY_", "") for k, v in c["categories"].items()}

    print("# Equipos de CINTIA\n")
    print("Generado con `tools/ficha_equipos.py` a partir de `overlay/data/dailymax_rivals.party`. Todos a nivel 100. "
          "Las estadísticas son las finales (base de Platino, IV, EV y naturaleza). "
          "El primer Pokémon de cada equipo abre el combate.\n")
    for team_id, mons in teams.items():
        print(f"## {TEAM_TITLES.get(team_id, team_id)}\n")
        for n, mon in enumerate(mons, 1):
            sp = const_name("SPECIES_", mon["species"])
            base = [ref[sp]["base"][i] for i in BASE_ORDER]
            st = stats(base, mon["ivs"], mon["evs"], mon["level"], mon["nature"])
            sex = {"F": "♀", "M": "♂"}.get(mon["gender"], "")
            print(f"### {n}. {mon['species']} {sex}\n")
            print(f"- **Objeto:** {ITEM_ES.get(mon['item'], mon['item'])}")
            print(f"- **Habilidad:** {ABILITY_ES.get(mon['ability'], mon['ability'])}")
            print(f"- **Naturaleza:** {NATURE_ES[mon['nature']]}")
            print(f"- **Nivel:** {mon['level']}\n")
            print("| | " + " | ".join(STAT_ES) + " |")
            print("|---|" + "---:|" * 6)
            print("| Base | " + " | ".join(map(str, base)) + f" |")
            print("| IV | " + " | ".join(str(mon["ivs"][k]) for k in STAT_KEYS) + " |")
            print("| EV | " + " | ".join(str(mon["evs"][k]) for k in STAT_KEYS) + " |")
            print("| **Total** | " + " | ".join(f"**{v}**" for v in st) + " |\n")
            print("| Movimiento | Tipo | Categoría | Potencia |")
            print("|---|---|---|---:|")
            for mv in mon["moves"]:
                key = const_name("MOVE_", mv)
                info = data["moves"][c["moves"][key]]
                name = names_es.get(key, {}).get("name", mv).title()
                typ = TYPE_ES[type_by_id[info["type"]]]
                power = info["power"]
                if key == "MOVE_HIDDEN_POWER":
                    typ, power = hidden_power_type(mon["ivs"]), 70
                cat = CATEGORY_ES[cat_by_id[info["category"]]]
                print(f"| {name} | {typ} | {cat} | {power or '—'} |")
            print()


if __name__ == "__main__":
    main()
