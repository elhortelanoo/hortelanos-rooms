#!/usr/bin/env python3
"""Render the debug ROM's archived player party as readable Spanish cards."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "pokeemerald-expansion"
raw = Path(sys.argv[1]).read_text(encoding="utf-8")
match = re.search(r"^ARCHIVE ([0-9a-f]+)$", raw, re.M)
if not match:
    raise SystemExit("Falta el bloque de archivo de gDailyMaxArchive en la captura.")
archive = bytes.fromhex(match.group(1))
if len(archive) != 1300:
    raise SystemExit(f"Tamaño de archivo inesperado: {len(archive)} bytes (esperados 1300).")

sys.path.insert(0, str(ROOT / "scripts"))
import locale_guard  # noqa: E402


def value_map(path: Path, prefix: str) -> dict[int, str]:
    values: dict[int, str] = {}
    for name, value in locale_guard.consts(path, prefix).items():
        values.setdefault(value, name)  # preserve canonical names before enum aliases
    return values


species_ids = value_map(GAME / "include/constants/species.h", "SPECIES_")
ability_ids = value_map(GAME / "include/constants/abilities.h", "ABILITY_")
item_ids = value_map(GAME / "include/constants/items.h", "ITEM_")
move_ids = value_map(GAME / "include/constants/moves.h", "MOVE_")


def names_from_file(path: Path, pattern: str) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in re.finditer(pattern, path.read_text(encoding="utf-8"))}


species_names = names_from_file(
    ROOT / "locale/es/src/data/text/species_names.h",
    r"\[(SPECIES_\w+)\]\s*=\s*_\(\"([^\"]*)\"\)",
)
ability_names = names_from_file(
    GAME / "src/data/abilities.h",
    r"\[(ABILITY_\w+)\]\s*=\s*\{\s*\.name\s*=\s*_\(\"([^\"]*)\"\)",
)
item_names = names_from_file(
    GAME / "src/data/items.h",
    r"\[(ITEM_\w+)\]\s*=\s*\{\s*\.name\s*=\s*ITEM_NAME\(\"([^\"]*)\"\)",
)
move_data = json.loads((ROOT / "locale/es/moves_full_es.json").read_text(encoding="utf-8"))
move_names = {name: row["name"] for name, row in move_data.items()}
nature_values = {
    name: int(value)
    for name, value in re.findall(r"#define\s+(NATURE_\w+)\s+(\d+)", (GAME / "include/constants/pokemon.h").read_text())
}
nature_names = names_from_file(
    ROOT / "locale/es/src/data/text/nature_names.h",
    r"s(\w+)NatureName\[\]\s*=\s*_\(\"([^\"]*)\"\)",
)
nature_by_id = {value: nature_names.get(name.removeprefix("NATURE_").title(), "?") for name, value in nature_values.items()}

species_types: dict[str, tuple[str, str]] = {}
for path in sorted((GAME / "src/data/pokemon/species_info").glob("gen_[123]_families.h")):
    chunks = re.split(r"\n\s*\[(SPECIES_\w+)\]\s*=", path.read_text(encoding="utf-8"))
    for i in range(1, len(chunks), 2):
        type_match = re.search(
            r"\.types\s*=\s*MON_TYPES\(TYPE_(\w+)(?:,\s*TYPE_(\w+))?\)", chunks[i + 1][:3000]
        )
        if type_match:
            primary, secondary = type_match.groups()
            species_types.setdefault(chunks[i], (primary, secondary or primary))

type_names = {
    "NORMAL": "Normal", "FIGHTING": "Lucha", "FLYING": "Volador", "POISON": "Veneno",
    "GROUND": "Tierra", "ROCK": "Roca", "BUG": "Bicho", "GHOST": "Fantasma",
    "STEEL": "Acero", "MYSTERY": "???", "FIRE": "Fuego", "WATER": "Agua",
    "GRASS": "Planta", "ELECTRIC": "Eléctrico", "PSYCHIC": "Psíquico", "ICE": "Hielo",
    "DRAGON": "Dragón", "DARK": "Siniestro",
}

stat_names = ["PS", "Ataque", "Defensa", "Velocidad", "Ataque Esp.", "Defensa Esp."]
print(f"Semilla: {int.from_bytes(archive[:4], 'little')}")
for slot in range(6):
    start = 4 + slot * 216
    mon = archive[start : start + 216]
    fields = [int.from_bytes(mon[i : i + 2], "little") for i in range(0, 26, 2)]
    species, ability, item = fields[:3]
    moves = fields[3:7]
    stats = fields[7:13]
    nature, level, shiny = mon[26], mon[27], mon[28]
    ivs = list(mon[33:39])
    evs = list(mon[39:45])
    species_symbol = species_ids.get(species, "SPECIES_NONE")
    species_name = species_names.get(species_symbol, species_symbol.removeprefix("SPECIES_")).title()
    types = species_types.get(species_symbol, ("?", "?"))
    type_text = " / ".join(dict.fromkeys(type_names.get(t, t.title()) for t in types))
    ability_symbol = ability_ids.get(ability, "ABILITY_NONE")
    item_symbol = item_ids.get(item, "ITEM_NONE")
    nature_symbol = next((name for name, value in nature_values.items() if value == nature), "")
    nature_key = nature_symbol.removeprefix("NATURE_").title()
    nature_name = nature_names.get(nature_key, "?")
    move_text = ", ".join(move_names.get(move_ids.get(move, ""), move_ids.get(move, "?")) for move in moves if move)
    stat_text = " · ".join(f"{name} {value}" for name, value in zip(stat_names, stats))
    ev_text = " / ".join(f"{name} {value}" for name, value in zip(stat_names, evs) if value)
    iv_text = " / ".join(f"{name} {value}" for name, value in zip(stat_names, ivs))
    shiny_text = " · Variocolor" if shiny else ""
    print(f"\n{slot + 1}. {species_name} — {type_text}{shiny_text}")
    print(f"   Nv. {level} · Habilidad: {ability_names.get(ability_symbol, ability_symbol.removeprefix('ABILITY_'))} · Naturaleza: {nature_name}")
    print(f"   Objeto: {item_names.get(item_symbol, item_symbol.removeprefix('ITEM_'))}")
    print(f"   Movimientos: {move_text}")
    print(f"   Stats: {stat_text}")
    print(f"   EVs: {ev_text} · IVs: {iv_text}")
