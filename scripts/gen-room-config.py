#!/usr/bin/env python3
"""Genera overlay/src/daily_rules.c de una room a partir de rooms/<id>/room.json.

    scripts/gen-room-config.py <id> [salida.c]
    scripts/gen-room-config.py <id> --manifest salida.json --version X.Y.Z [--rooms-commit SHA]

La segunda forma genera el game.manifest.json del pack v2 (docs/pack-v2.schema.json) desde el bloque "pack" de
room.json, las reglas de "team", la generación de room.env y la base de engine/base.lock.

La salida por defecto es rooms/<id>/_legacy/overlay/src/daily_rules.c (lo llama scripts/stage-engine.sh; está en el
.gitignore de la room). Define `gDailyRules` (struct DailyRules de engine/overlay/include/daily_team.h) con las listas
EN EL ORDEN de room.json: el orden de legendarios y objetos decide qué sale con cada número aleatorio, así que cambiarlo
cambia los equipos de todos los días (y el banco dorado).

room.json (bloque "team"):
  speciesEnd, movesCount            SPECIES_*, MOVES_COUNT_*: última especie y tope de movimientos de la generación
  minBaseStatTotal / ...Lloron      suma de estadísticas base mínima (daily / llorón)
  legendaryOdds, minIv              1 de cada N equipos lleva legendario; IV mínimo en daily
  attacks                           "type" (3.ª gen) o "category" (4.ª gen en adelante)
  bandAndGlassesItems               true: Cinta Fuerte / Gafas Especiales según los ataques
  legendaries, battleItems          listas de SPECIES_* e ITEM_*
  typeBoostItems                    {TYPE_*: ITEM_*}, un potenciador por tipo
  debugLoseSeeds                    DAILYMAX_DEBUG_SEED_*: semillas del equipo de derrota rápida (solo ROM -Debug)

room.json (bloque "pack"): id, name, modes, bossLabel, seedPrefix, minLauncherVersion, speciesMax, turnCountOffset,
opponentParties, accent, rivalVariants (opcional: sin ella el pack no lleva «rival» y no hay sello; tal cual van a
rival.variants; una variante reservada lleva hideOnCard y achievement, siempre los dos a la vez) y titleAsset (opcional:
ruta del retrato dentro del pack; por defecto, assets/maximo.png). Con rooms/<id>/locale/en/, el manifiesto lleva además
"locales" con la ROM inglesa.

Un juego libre ("kind": "free" en room.json) solo lleva id y name en "pack" (y "symbols": "mundo-v1" si tiene puente con el
launcher): su manifiesto (docs/pack-v2-free.schema.json) no tiene modos, protocolo, semilla, claves de estadísticas ni historial.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TYPES = ("NORMAL", "FIGHTING", "FLYING", "POISON", "GROUND", "ROCK", "BUG", "GHOST", "STEEL", "MYSTERY", "FIRE",
         "WATER", "GRASS", "ELECTRIC", "PSYCHIC", "ICE", "DRAGON", "DARK")
MAX_ITEMS = 64  # DAILY_TEAM_MAX_ITEMS (daily_team.h): lista fija + un potenciador por ataque + 2


def fail(message: str) -> None:
    raise SystemExit(f"gen-room-config: {message}")


def symbol(value: object, prefix: str, where: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(rf"{prefix}[A-Z0-9_]+", value):
        fail(f"{where}: «{value}» no es un {prefix}*")
    return value


def number(value: object, where: str, low: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        fail(f"{where}: «{value}» debe ser un entero entre {low} y {high}")
    return value


def symbols(values: object, prefix: str, where: str) -> list[str]:
    if not isinstance(values, list) or not values:
        fail(f"{where}: debe ser una lista no vacía")
    out = [symbol(v, prefix, where) for v in values]
    if len(set(out)) != len(out):
        fail(f"{where}: tiene elementos repetidos")
    return out


def render(room: str, team: dict) -> str:
    species_end = symbol(team["speciesEnd"], "SPECIES_", "speciesEnd")
    moves_count = symbol(team["movesCount"], "MOVES_COUNT_", "movesCount")
    min_total = number(team["minBaseStatTotal"], "minBaseStatTotal", 1, 65535)
    min_total_lloron = number(team["minBaseStatTotalLloron"], "minBaseStatTotalLloron", 1, 65535)
    odds = number(team["legendaryOdds"], "legendaryOdds", 1, 255)
    min_iv = number(team["minIv"], "minIv", 0, 31)
    attacks = {"type": "DAILY_ATTACKS_BY_TYPE", "category": "DAILY_ATTACKS_BY_CATEGORY"}.get(team["attacks"])
    if attacks is None:
        fail(f"attacks: «{team['attacks']}» debe ser «type» o «category»")
    band = team["bandAndGlassesItems"]
    if not isinstance(band, bool):
        fail("bandAndGlassesItems debe ser true o false")
    legendaries = symbols(team["legendaries"], "SPECIES_", "legendaries")
    items = symbols(team["battleItems"], "ITEM_", "battleItems")
    if len(legendaries) > 255 or len(items) + 6 > MAX_ITEMS:
        fail(f"demasiadas entradas: {len(legendaries)} legendarios, {len(items)} objetos (tope {MAX_ITEMS - 6})")
    boost = team["typeBoostItems"]
    if sorted(boost) != sorted(f"TYPE_{t}" for t in TYPES):
        fail("typeBoostItems debe tener exactamente un objeto por cada tipo (TYPE_NORMAL... TYPE_DARK)")
    seeds = [symbol(v, "DAILYMAX_DEBUG_SEED_", "debugLoseSeeds") for v in team["debugLoseSeeds"]]

    lines = [
        f"// GENERADO por scripts/gen-room-config.py desde rooms/{room}/room.json. No editar: se sobrescribe en cada compilación.",
        "#include \"global.h\"",
        "#include \"dailymaximo.h\"",
        "#include \"constants/dailymaximo.h\"",
        "#include \"constants/items.h\"",
        "#include \"constants/moves.h\"",
        "#include \"pokemon.h\"",
        "#include \"constants/species.h\"",
        "#include \"daily_team.h\"",
        "",
        "static const u16 sLegendaries[] =",
        "{",
        *[f"    {s}," for s in legendaries],
        "};",
        "",
        "// Objetos que ayudan a cualquier Pokémon en un solo combate.",
        "static const u16 sBattleItems[] =",
        "{",
        *[f"    {i}," for i in items],
        "};",
        "",
        "// El objeto que potencia los movimientos de cada tipo.",
        "static const u16 sTypeBoostItems[NUMBER_OF_MON_TYPES] =",
        "{",
        *[f"    [{t}] = {symbol(i, 'ITEM_', 'typeBoostItems')}," for t, i in boost.items()],
        "};",
        "",
        "#if DAILYMAX_DEBUG",
        "static const u32 sDebugLoseSeeds[] = { " + ", ".join(seeds) + " };",
        "#endif",
        "",
        "const struct DailyRules gDailyRules =",
        "{",
        f"    .speciesEnd = {species_end},",
        f"    .movesCount = {moves_count},",
        f"    .minBaseStatTotal = {min_total},",
        f"    .minBaseStatTotalLloron = {min_total_lloron},",
        f"    .legendaryOdds = {odds},",
        f"    .minIv = {min_iv},",
        f"    .attacks = {attacks},",
        f"    .bandAndGlassesItems = {'TRUE' if band else 'FALSE'},",
        "    .legendaries = sLegendaries,",
        "    .numLegendaries = ARRAY_COUNT(sLegendaries),",
        "    .battleItems = sBattleItems,",
        "    .numBattleItems = ARRAY_COUNT(sBattleItems),",
        "    .typeBoostItems = sTypeBoostItems,",
        "#if DAILYMAX_DEBUG",
        "    .debugLoseSeeds = sDebugLoseSeeds,",
        "    .numDebugLoseSeeds = ARRAY_COUNT(sDebugLoseSeeds),",
        "#endif",
        "};",
        "",
    ]
    return "\n".join(lines)


def key_values(path: Path) -> dict[str, str]:
    """KEY=VALUE de engine/base.lock y rooms/<id>/room.env."""
    pairs = (line.split("=", 1) for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
             if "=" in line and not line.lstrip().startswith("#"))
    return {k.strip(): v.strip().strip('"') for k, v in pairs}


def manifest(room: str, data: dict, version: str, rooms_commit: str | None) -> dict:
    """game.manifest.json v2. Los nombres de magics, rutas y protocolo son los de todas las rooms de hol-expansion."""
    pack, team = data["pack"], data["team"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"--version: «{version}» no es x.y.z")
    base = key_values(ROOT / "engine/base.lock")["EXPANSION_COMMIT"]
    gen = int(key_values(ROOT / "rooms" / room / "room.env").get("GEN", "3"))
    pid = pack["id"]
    protocol = "dailymax-conf-v1+status-v1"
    engine = {"family": "hol-expansion", "gen": gen, "base": base[:8]}
    if rooms_commit:
        engine["rooms"] = rooms_commit
    return {
        "manifestVersion": 2,
        "id": pid,
        "name": pack["name"],
        "contentVersion": version,
        "modes": pack["modes"],
        "protocolId": protocol,
        "rom": {
            "path": "rom/dailymaximo.gba.gz",
            "configMagic": "DAILYMAX-CONF-V1",
            "statusMagic": "DAILYMAX-STATUS1",
            "configLayout": "seed_u32,wins_u16,battles_u16,daily_u8",
            "statusLayout": "magic16,seed_u32,phase_u8,result_u8",
        },
        "client": {
            "statsKey": f"hortelano:{pid}:stats",
            "seedPrefix": pack["seedPrefix"],
            "bossLabel": pack["bossLabel"],
            "titleAsset": pack.get("titleAsset", "assets/maximo.png"),
            "mutedKey": f"hortelano:{pid}:muted",
        },
        "archive": {
            "format": "steven-expansion-v1",
            "symbols": "archive/symbols.json",
            "names": "archive/names-es.json",
            "spriteSet": f"expansion-{base[:7]}",
            "speciesMax": pack["speciesMax"],
        },
        "engine": engine,
        "battle": {"turnCountOffset": pack["turnCountOffset"], "opponentParties": pack["opponentParties"]},
        # El esquema no admite una lista vacía: un juego sin variantes no lleva el bloque.
        **({"rival": {"variants": pack["rivalVariants"]}} if pack.get("rivalVariants") else {}),
        # Sin bossImage ni hofRoom: el lanzador usa los suyos para estos juegos.
        "ui": {"accent": pack["accent"]},
        "rules": {
            "minBst": {"daily": team["minBaseStatTotal"], "lloron": team["minBaseStatTotalLloron"]},
            "gen": gen,
            "legendaryOdds": team["legendaryOdds"],
        },
        **({"locales": {"en": {"rom": "rom/dailymaximo-en.gba.gz", "symbols": "archive/symbols-en.json"}}}
           if (ROOT / "rooms" / room / "locale/en").is_dir() else {}),
        "compat": {"minLauncherVersion": pack["minLauncherVersion"], "runnerAdapters": [protocol]},
    }


def free_manifest(room: str, data: dict, version: str, rooms_commit: str | None) -> dict:
    """game.manifest.json de un juego libre (kind: free)."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"--version: «{version}» no es x.y.z")
    env, pid = key_values(ROOT / "rooms" / room / "room.env"), data["pack"]["id"]
    if env.get("KIND") != "free":
        fail(f"{room}: room.json dice «free» y room.env no")
    base = key_values(ROOT / "engine/base.lock")["EXPANSION_COMMIT"]
    # Con puente con el launcher (pack.symbols), package.sh mete las direcciones de cada ROM.
    symbols = data["pack"].get("symbols")
    return {
        "manifestVersion": 2,
        "kind": "free",
        "id": pid,
        "name": data["pack"]["name"],
        "contentVersion": version,
        "rom": {"path": f"rom/{pid}.gba.gz"},
        "engine": {"family": "hol-expansion", "gen": int(env["GEN"]), "base": base[:8],
                   **({"rooms": rooms_commit} if rooms_commit else {})},
        **({"symbols": "symbols/mundo.json"} if symbols else {}),
        "locales": {"en": {"rom": f"rom/{pid}-en.gba.gz", **({"symbols": "symbols/mundo-en.json"} if symbols else {})}},
    }


def main() -> None:
    args = sys.argv[1:]
    options: dict[str, str] = {}
    for flag in ("--manifest", "--version", "--rooms-commit"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                fail(f"{flag} necesita un valor")
            options[flag] = args[i + 1]
            del args[i:i + 2]
    if len(args) not in (1, 2):
        fail("uso: gen-room-config.py <id> [salida.c] | <id> --manifest salida.json --version X.Y.Z")
    room = args[0]
    if not re.fullmatch(r"[a-z0-9_-]+", room):
        fail(f"room no válida: {room}")
    config = ROOT / "rooms" / room / "room.json"
    if not config.is_file():
        fail(f"falta {config}")
    data = json.loads(config.read_text(encoding="utf-8"))
    if data.get("id") != room:
        fail(f"{config}: «id» es «{data.get('id')}» y debe ser «{room}»")
    if "--manifest" in options:
        if "--version" not in options:
            fail("--manifest necesita --version")
        target = Path(options["--manifest"])
        target.parent.mkdir(parents=True, exist_ok=True)
        built = (free_manifest if data.get("kind") == "free" else manifest)(room, data, options["--version"], options.get("--rooms-commit"))
        target.write_text(json.dumps(built, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"gen-room-config: manifiesto v2 de {built['id']} {built['contentVersion']} -> {target}")
        return
    out = Path(args[1]) if len(args) == 2 else ROOT / "rooms" / room / "_legacy/overlay/src/daily_rules.c"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(room, data["team"]), encoding="utf-8", newline="\n")
    print(f"gen-room-config: {config.relative_to(ROOT)} -> {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")


if __name__ == "__main__":
    main()
