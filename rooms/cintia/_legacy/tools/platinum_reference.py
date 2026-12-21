#!/usr/bin/env python3
r"""Extrae de POKÉMON PLATINO (pret/pokeplatinum, commit fijado) lo que usa el generador de equipos del jugador:
movimientos por nivel y compatibilidad con MT/MO de las 493 especies, y de paso las estadísticas base y los datos de
los movimientos 1-467 para poder cotejar el motor.

  python3 tools/platinum_reference.py                  descarga en un directorio temporal e informa
  python3 tools/platinum_reference.py --checkout DIR   usa una copia ya descargada en ese commit
          [--game RUTA]   árbol de la expansion (para los nombres de las constantes); por defecto pokeemerald-expansion
          [--write]       reescribe tests/reference/platinum_learnsets.json y overlay/include/dailymax_platinum.h
  python3 tools/platinum_reference.py --render         reescribe solo el .h a partir de la referencia (sin red)

La compilación NO ejecuta este script ni necesita red: los dos archivos van en el repositorio y
scripts/check-tmhm.py comprueba que coinciden. Sin tutores, sin movimientos huevo y sin heredar los de las
preevoluciones: cada especie solo tiene su lista por nivel (cualquier nivel) y sus MT/MO.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests/reference/platinum_learnsets.json"
HEADER = ROOT / "overlay/include/dailymax_platinum.h"
URL = "https://github.com/pret/pokeplatinum.git"
COMMIT = "79f40c44924565dc1e88a498db9728f633dabe01"
PATHS = ["/res/pokemon/**/data.json", "/res/items/data/*.json", "/res/moves/*/data.json",
         "/generated/species.txt", "/generated/moves.txt"]
LAST_SPECIES = 493
LAST_MOVE = 467
MACHINES = [f"TM{i:02d}" for i in range(1, 93)] + [f"HM{i:02d}" for i in range(1, 9)]
STATS = ("hp", "attack", "defense", "speed", "special_attack", "special_defense")

# Movimientos que la expansion llama distinto que pokeplatinum (mismo movimiento, mismo número).
MOVE_ALIASES = {"MOVE_SMELLING_SALT": "MOVE_SMELLING_SALTS", "MOVE_SMOKE_SCREEN": "MOVE_SMOKESCREEN"}


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "credential.helper=", "-C", str(cwd), *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def fetch(dest: Path) -> None:
    git(dest, "init", "-q")
    git(dest, "remote", "add", "origin", URL)
    git(dest, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT)
    git(dest, "sparse-checkout", "set", "--no-cone", *PATHS)
    git(dest, "checkout", "-q", "FETCH_HEAD")


def game_constants(game: Path):
    """(especie id -> constante, nombre de movimiento -> id) de la expansion."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import locale_guard  # noqa: E402

    species = locale_guard.enum_consts(game / "include/constants/species.h", "SPECIES_")
    moves = locale_guard.enum_consts(game / "include/constants/moves.h", "MOVE_")
    return species, moves


def build(src: Path, game: Path) -> dict:
    head = git(src, "rev-parse", "HEAD")
    if head != COMMIT:
        raise SystemExit(f"la copia está en {head} y debe estar en {COMMIT}")

    def load(path: str) -> dict:
        return json.loads((src / path).read_text(encoding="utf-8"))

    species_list = (src / "generated/species.txt").read_text(encoding="utf-8").split()
    move_list = (src / "generated/moves.txt").read_text(encoding="utf-8").split()
    game_species, game_moves = game_constants(game)

    # Movimiento de Platino -> constante de la expansion, comprobando que el número es el mismo.
    names: dict[str, str] = {}
    for number in range(1, LAST_MOVE + 1):
        source = move_list[number]
        target = MOVE_ALIASES.get(source, source)
        if game_moves.get(target) != number:
            raise SystemExit(f"{source} es el movimiento {number} en Platino y {target} vale {game_moves.get(target)} "
                             "en la expansion")
        names[source] = target

    machines = []
    for machine in MACHINES:
        machines.append(names[load(f"res/items/data/{machine.lower()}.json")["teachesMove"]])
    if len(set(machines)) != len(MACHINES):
        raise SystemExit("hay máquinas que enseñan el mismo movimiento")

    species = {}
    for dex in range(1, LAST_SPECIES + 1):
        source = species_list[dex]
        data = load(f"res/pokemon/{source.removeprefix('SPECIES_').lower()}/data.json")
        # El nombre de la expansion con ese mismo número (se prefiere el de Platino si existe como alias).
        if game_species.get(source) == dex:
            name = source
        else:
            same = [k for k, v in game_species.items() if v == dex]
            if not same:
                raise SystemExit(f"la expansion no tiene ninguna especie con el número {dex} ({source})")
            name = same[0]
        learnset = data.get("learnset", {})
        extra = set(learnset.get("by_tm", [])) - set(MACHINES)
        if extra:
            raise SystemExit(f"{source}: máquinas desconocidas {sorted(extra)}")
        taught = set(learnset.get("by_tm", []))
        species[name] = {
            "id": dex,
            "base": [data["base_stats"][s] for s in STATS],
            "nivel": [[level, names[move]] for level, move in learnset["by_level"]],
            "mt": [m for m in MACHINES if m in taught],
        }

    moves = {}
    for number in range(1, LAST_MOVE + 1):
        source = move_list[number]
        data = load(f"res/moves/{source.removeprefix('MOVE_').lower()}/data.json")
        moves[names[source]] = {
            "id": number,
            "clase": data["class"].removeprefix("CLASS_"),
            "tipo": data["type"].removeprefix("TYPE_"),
            "potencia": data["power"],
            "efecto": data["effect"]["type"].removeprefix("BATTLE_EFFECT_"),
            "roca_del_rey": "MOVE_FLAG_TRIGGERS_KINGS_ROCK" in data["flags"],
        }

    return {
        "fuente": "pret/pokeplatinum: res/pokemon/**/data.json (by_level, by_tm, base_stats), "
                  "res/items/data/{tm,hm}*.json (teachesMove), res/moves/*/data.json",
        "commit": head,
        "maquinas": dict(zip(MACHINES, machines)),
        "especies": species,
        "movimientos": moves,
    }


def candidates(ref: dict, row: dict) -> set[str]:
    """Todo lo que puede llevar la especie: por nivel (cualquier nivel) o por MT/MO."""
    return {move for _, move in row["nivel"]} | {ref["maquinas"][m] for m in row["mt"]}


def max_candidates(ref: dict) -> int:
    return max(len(candidates(ref, row)) for row in ref["especies"].values())


def dump(ref: dict) -> str:
    row = lambda v: json.dumps(v, ensure_ascii=False)
    block = lambda d: ",\n".join(f"  {row(k)}: {row(v)}" for k, v in d.items())
    return ('{\n "fuente": ' + row(ref["fuente"]) + ',\n "commit": ' + row(ref["commit"])
            + ',\n "maquinas": {\n' + block(ref["maquinas"]) + '\n },\n "especies": {\n' + block(ref["especies"])
            + '\n },\n "movimientos": {\n' + block(ref["movimientos"]) + "\n }\n}\n")


def render_header(ref: dict) -> str:
    ordered = sorted(ref["especies"].items(), key=lambda kv: kv[1]["id"])
    order = list(ref["maquinas"])
    out = [
        "// GENERADO por tools/platinum_reference.py (no editar a mano). Datos de POKÉMON PLATINO (pret/pokeplatinum @ "
        + ref["commit"][:8] + ")",
        "// para las especies 1-493: movimientos por nivel y compatibilidad con MT/MO. Solo los usa el generador de",
        "// equipos del jugador (overlay/src/dailymaximo_team.c). scripts/check-tmhm.py comprueba al compilar que coincide",
        "// con tests/reference/platinum_learnsets.json.",
        "",
        f"#define DAILYMAX_PLATINUM_SPECIES        {LAST_SPECIES}",
        f"#define DAILYMAX_PLATINUM_MACHINES       {len(order)}",
        "// La especie con más movimientos distintos posibles (nivel + MT/MO) tiene estos.",
        f"#define DAILYMAX_PLATINUM_MAX_CANDIDATES {max_candidates(ref)}",
        "",
        "// MT01-MT92 y MO01-MO08",
        "static const u16 sPlatinumMachines[DAILYMAX_PLATINUM_MACHINES] =",
        "{",
    ]
    moves = list(ref["maquinas"].values())
    out += ["    " + ", ".join(moves[i:i + 4]) + "," for i in range(0, len(moves), 4)]
    out += ["};", "",
            "// Bit i = máquina i de sPlatinumMachines",
            "static const u32 sPlatinumMachineMask[DAILYMAX_PLATINUM_SPECIES + 1][4] =",
            "{"]
    for name, row in ordered:
        mask = 0
        for machine in row["mt"]:
            mask |= 1 << order.index(machine)
        words = ", ".join(f"0x{(mask >> shift) & 0xFFFFFFFF:08X}" for shift in (0, 32, 64, 96))
        out.append(f"    [{name}] = {{ {words} }},")
    flat: list[str] = []
    start = [0]  # SPECIES_NONE
    for _, row in ordered:
        start.append(len(flat))
        flat += [move for _, move in row["nivel"]]
    start.append(len(flat))
    out += ["};", "",
            "// Movimientos por nivel (cualquier nivel), todos seguidos; los de cada especie van de",
            "// sPlatinumLevelUpStart[especie] a sPlatinumLevelUpStart[especie + 1] (sin el nivel: el generador no lo usa).",
            "static const u16 sPlatinumLevelUpStart[DAILYMAX_PLATINUM_SPECIES + 2] =",
            "{"]
    out += ["    " + ", ".join(str(x) for x in start[i:i + 12]) + "," for i in range(0, len(start), 12)]
    out += ["};", "", "static const u16 sPlatinumLevelUpMoves[] =", "{"]
    out += ["    " + ", ".join(flat[i:i + 4]) + "," for i in range(0, len(flat), 4)]
    out.append("};")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--checkout", type=Path, help="copia de pokeplatinum ya descargada en el commit fijado")
    ap.add_argument("--game", type=Path, default=ROOT / "pokeemerald-expansion")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--render", action="store_true", help="solo rehacer el .h desde la referencia")
    args = ap.parse_args()
    if args.render:
        HEADER.write_text(render_header(json.loads(REFERENCE.read_text(encoding="utf-8"))), encoding="utf-8")
        print(f"escrito {HEADER.relative_to(ROOT)}")
        return
    if args.checkout:
        ref = build(args.checkout.resolve(), args.game.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            fetch(Path(tmp))
            ref = build(Path(tmp), args.game.resolve())
    biggest = max_candidates(ref)
    who = [k for k, v in ref["especies"].items() if len(candidates(ref, v)) == biggest]
    print(f"{len(ref['especies'])} especies, {len(ref['movimientos'])} movimientos, {len(ref['maquinas'])} máquinas")
    print(f"máximo de movimientos candidatos: {biggest} ({', '.join(who)})")
    if args.write:
        REFERENCE.parent.mkdir(parents=True, exist_ok=True)
        REFERENCE.write_text(dump(ref), encoding="utf-8")
        HEADER.write_text(render_header(ref), encoding="utf-8")
        print(f"escritos {REFERENCE.relative_to(ROOT)} y {HEADER.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
