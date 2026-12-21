#!/usr/bin/env python3
"""Lee del juego YA COMPILADO (pokefirered.elf) las estadísticas base y los datos de los movimientos.

Es lo que de verdad usa la ROM, con la configuración de generación ya aplicada; no se interpreta el código fuente
(los .h están llenos de `#if` y ternarios por generación). La disposición de las estructuras se le pregunta al
propio compilador, así que sigue valiendo si cambia el motor.

  python3 tools/engine_data.py [pokeemerald-expansion]     compara con tests/reference/platinum_learnsets.json
"""
from __future__ import annotations

import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import locale_guard  # noqa: E402

_spec = importlib.util.spec_from_file_location("check_abilities", ROOT / "scripts/check-abilities.py")
abil = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(abil)

STATS = ("hp", "attack", "defense", "speed", "special_attack", "special_defense")
MOVE_BITS = ("type", "category", "power", "accuracy", "ignoresKingsRock", "ignoresProtect", "effect")

PROBE = """#include "global.h"
#include "pokemon.h"
#include "move.h"
const unsigned int gLayout[] = {
    sizeof(struct SpeciesInfo), offsetof(struct SpeciesInfo, baseHP), offsetof(struct SpeciesInfo, baseAttack),
    offsetof(struct SpeciesInfo, baseDefense), offsetof(struct SpeciesInfo, baseSpeed),
    offsetof(struct SpeciesInfo, baseSpAttack), offsetof(struct SpeciesInfo, baseSpDefense),
    sizeof(struct MoveInfo),
};
"""
# Los campos de bits se localizan marcando todos sus bits.
PROBE += "".join(f"const struct MoveInfo gBits_{n} = {{ .{n} = -1 }};\n" for n in MOVE_BITS)


def _layout(game: Path):
    with tempfile.TemporaryDirectory() as tmp:
        src, obj = Path(tmp) / "probe.c", Path(tmp) / "probe.o"
        src.write_text(PROBE, encoding="utf-8")
        run = subprocess.run(
            [abil.compiler(), "-c", "-iquote", "include", "-DMODERN=1", "-DTESTING=0", "-DFIRERED", "-std=gnu17",
             "-mthumb", "-mthumb-interwork", "-mabi=apcs-gnu", "-march=armv4t", "-fno-toplevel-reorder",
             "-fno-zero-initialized-in-bss", str(src), "-o", str(obj)], cwd=game, capture_output=True, text=True)
        if run.returncode:
            raise SystemExit(f"engine_data: no compila la sonda:\n{run.stderr}")
        raw = abil.symbol_bytes(obj, "gLayout")
        layout = struct.unpack(f"<{len(raw) // 4}I", raw)
        bits = {}
        for name in MOVE_BITS:
            mask = int.from_bytes(abil.symbol_bytes(obj, f"gBits_{name}"), "little")
            if not mask:
                raise SystemExit(f"engine_data: no localizo {name} en struct MoveInfo")
            shift = (mask & -mask).bit_length() - 1
            width = (mask >> shift).bit_length()
            if (mask >> shift) != (1 << width) - 1:
                raise SystemExit(f"engine_data: {name} no ocupa bits contiguos")
            bits[name] = (shift, width)
    return layout, bits


def load(game: Path, elf: Path | None = None) -> dict:
    """{"species": {id: [PS, At, Df, Vel, AtE, DfE]}, "moves": {id: {...}}} de la ROM compilada."""
    game = game.resolve()
    elf = (elf or game / "pokefirered.elf").resolve()
    layout, bits = _layout(game)
    ssize, *soff, msize = layout

    table = abil.symbol_bytes(elf, "gSpeciesInfo")
    if len(table) % ssize:
        raise SystemExit("engine_data: gSpeciesInfo no tiene la disposición esperada")
    species = {i: [table[i * ssize + o] for o in soff] for i in range(len(table) // ssize)}

    table = abil.symbol_bytes(elf, "gMovesInfo")
    if len(table) % msize:
        raise SystemExit("engine_data: gMovesInfo no tiene la disposición esperada")
    moves = {}
    for i in range(len(table) // msize):
        raw = table[i * msize:(i + 1) * msize]
        value = int.from_bytes(raw, "little")
        entry = {n: (value >> shift) & ((1 << width) - 1) for n, (shift, width) in bits.items()}
        moves[i] = entry
    return {"species": species, "moves": moves}


def constants(game: Path) -> dict[str, dict[str, int]]:
    return {
        "species": locale_guard.enum_consts(game / "include/constants/species.h", "SPECIES_"),
        "moves": locale_guard.enum_consts(game / "include/constants/moves.h", "MOVE_"),
        "items": locale_guard.consts(game / "include/constants/items.h", "ITEM_"),
        "types": locale_guard.enum_consts(game / "include/constants/pokemon.h", "TYPE_"),
        "categories": locale_guard.enum_consts(game / "include/constants/pokemon.h", "DAMAGE_CATEGORY_"),
        "effects": locale_guard.enum_consts(game / "include/constants/battle_move_effects.h", "EFFECT_"),
    }


def main() -> None:
    game = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "pokeemerald-expansion"
    ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))
    data, c = load(game), constants(game)
    bad = []
    for name, row in ref["especies"].items():
        got = data["species"][c["species"][name]]
        if got != row["base"]:
            bad.append(f"{name}: motor {got}, Platino {row['base']}")
    print(f"estadísticas base: {len(ref['especies'])} especies comparadas, {len(bad)} distintas")
    for line in bad:
        print("  ", line)


if __name__ == "__main__":
    main()
