#!/usr/bin/env python3
"""Habilidades por especie fieles a la 4.ª gen, comprobadas sobre la ROM YA COMPILADA.

Lee gSpeciesInfo del ELF (lo que de verdad lleva el juego, con todos los #if resueltos) y lo compara con
data/gen4/species_abilities.json (pret/pokeplatinum). Para cada especie o forma activa con número nacional 1-493:

* las dos habilidades normales son las de Platino, en el mismo orden (las formas que Platino no tiene
  usan las de su especie);
* el hueco de habilidad oculta está vacío, así que no puede salir ninguna.

Además, la habilidad fijada a cada Pokémon rival tiene que ser una de las dos de su especie: si no, el
juego falla al crear el equipo.

Uso: check-abilities.py ÁRBOL [--elf FICHERO]. Lo ejecuta build.sh después de compilar.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locale_guard  # noqa: E402

_spec = importlib.util.spec_from_file_location("check_gen4", Path(__file__).resolve().parent / "check-gen4.py")
gen4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen4)

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "data/gen4/species_abilities.json"
LAST_DEX = 493

# Disposición de struct SpeciesInfo, preguntada al propio compilador (cambia si cambia el motor).
PROBE = """#include "global.h"
#include "pokemon.h"
const unsigned int gProbe[] = {
    sizeof(struct SpeciesInfo), offsetof(struct SpeciesInfo, abilities), offsetof(struct SpeciesInfo, baseHP),
    sizeof(enum Ability), NUM_ABILITY_SLOTS,
};
// natDexNum es un campo de bits: se marcan todos sus bits para saber dónde caen.
const struct SpeciesInfo gProbeDex = { .natDexNum = -1 };
"""


def compiler() -> str:
    found = shutil.which("arm-none-eabi-gcc")
    if not found and os.environ.get("DEVKITARM"):
        found = shutil.which("arm-none-eabi-gcc", path=os.path.join(os.environ["DEVKITARM"], "bin"))
    if not found:
        raise SystemExit("check-abilities: no encuentro arm-none-eabi-gcc")
    return found


def symbol_bytes(elf: Path, name: str) -> bytes:
    """Contenido de un símbolo de un ELF32 little-endian (ejecutable u objeto)."""
    data = elf.read_bytes()
    if data[:6] != b"\x7fELF\x01\x01":
        raise SystemExit(f"check-abilities: {elf} no es un ELF32 little-endian")
    e_type = struct.unpack_from("<H", data, 16)[0]
    shoff = struct.unpack_from("<I", data, 32)[0]
    shentsize, shnum = struct.unpack_from("<HH", data, 46)
    sections = [struct.unpack_from("<10I", data, shoff + i * shentsize) for i in range(shnum)]
    for sh in sections:
        if sh[1] != 2:  # SHT_SYMTAB
            continue
        strtab = sections[sh[6]]
        for off in range(sh[4], sh[4] + sh[5], sh[9]):
            st_name, value, size, _info, _other, shndx = struct.unpack_from("<IIIBBH", data, off)
            start = strtab[4] + st_name
            if data[start:data.index(b"\0", start)] != name.encode():
                continue
            target = sections[shndx]
            base = 0 if e_type == 1 else target[3]
            pos = target[4] + value - base
            return data[pos:pos + size]
    raise SystemExit(f"check-abilities: {elf.name} no tiene el símbolo {name}")


def layout(game: Path) -> tuple[tuple[int, ...], int, int]:
    with tempfile.TemporaryDirectory() as tmp:
        src, obj = Path(tmp) / "probe.c", Path(tmp) / "probe.o"
        src.write_text(PROBE, encoding="utf-8")
        run = subprocess.run(
            [compiler(), "-c", "-iquote", "include", "-DMODERN=1", "-DTESTING=0", "-DFIRERED", "-std=gnu17",
             "-mthumb", "-mthumb-interwork", "-mabi=apcs-gnu", "-march=armv4t", "-fno-toplevel-reorder",
             str(src), "-o", str(obj)], cwd=game, capture_output=True, text=True)
        if run.returncode:
            raise SystemExit(f"check-abilities: no compila la sonda de struct SpeciesInfo:\n{run.stderr}")
        raw = symbol_bytes(obj, "gProbe")
        bits = int.from_bytes(symbol_bytes(obj, "gProbeDex"), "little")
    if not bits:
        raise SystemExit("check-abilities: no localizo natDexNum en struct SpeciesInfo")
    shift = (bits & -bits).bit_length() - 1
    mask = bits >> shift
    if mask & (mask + 1):
        raise SystemExit("check-abilities: natDexNum no ocupa bits contiguos")
    return struct.unpack(f"<{len(raw) // 4}I", raw), shift, mask


def compare(game: Path, elf: Path) -> tuple[list[str], int]:
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    if sorted(map(int, ref["species"])) != list(range(1, LAST_DEX + 1)):
        raise SystemExit(f"check-abilities: la referencia debe tener las {LAST_DEX} especies")
    species = locale_guard.enum_consts(game / "include/constants/species.h", "SPECIES_")
    abilities = locale_guard.enum_consts(game / "include/constants/abilities.h", "ABILITY_")
    ability_name: dict[int, str] = {}
    for const, value in abilities.items():
        ability_name.setdefault(value, const)
    names: dict[int, str] = {}
    for const, value in species.items():
        names.setdefault(value, const)
    # Para nombrar cada especie base se usa la constante de la referencia (los alias comparten número).
    names.update({int(k): v["species"] for k, v in ref["species"].items()})
    form_ref = {species[c]: v["abilities"] for c, v in ref["forms"].items()}

    (size, off_abil, off_hp, ability_size, slots), dex_shift, dex_mask = layout(game)
    table = symbol_bytes(elf, "gSpeciesInfo")
    if len(table) % size or ability_size not in (1, 2, 4) or slots != 3:
        raise SystemExit("check-abilities: gSpeciesInfo no tiene la disposición esperada")
    code = {1: "B", 2: "H", 4: "I"}[ability_size]

    errors: list[str] = []
    seen: set[int] = set()
    checked = 0
    for sid in range(1, len(table) // size):
        entry = sid * size
        dex = (int.from_bytes(table[entry:entry + size], "little") >> dex_shift) & dex_mask
        if not 1 <= dex <= LAST_DEX or table[entry + off_hp] == 0:
            continue
        got = list(struct.unpack_from(f"<{slots}{code}", table, entry + off_abil))
        want = form_ref.get(sid, ref["species"][str(dex)]["abilities"]) + [0]
        checked += 1
        if sid == dex:
            seen.add(dex)
        if got != want:
            show = lambda ids: " / ".join(ability_name.get(i, str(i)).removeprefix("ABILITY_") for i in ids)
            errors.append(f"{names.get(sid, sid)} (n.º {dex}): lleva {show(got)} y debe llevar {show(want)}")
    missing = sorted(set(range(1, LAST_DEX + 1)) - seen)
    errors += [f"{names[d]}: no está activa en la ROM" for d in missing]
    return errors, checked


def check_rivals(game: Path) -> list[str]:
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    species = locale_guard.enum_consts(game / "include/constants/species.h", "SPECIES_")
    abilities = locale_guard.enum_consts(game / "include/constants/abilities.h", "ABILITY_")
    party_file = game / "src/data/trainers_frlg.party"
    parties = gen4.parse_party(party_file.read_text(encoding="utf-8"))
    missing = [t for t in gen4.RIVALS if not parties.get(t)]
    if missing:
        return [f"RIVALES: no se reconocen en {party_file.name}: {missing}"]
    errors = []
    for trainer in gen4.RIVALS:
        for mon in parties[trainer]:
            if not mon["ability"]:
                continue
            const = gen4.name_to_const("SPECIES_", mon["species"])
            entry = ref["forms"].get(const) or ref["species"].get(str(species.get(const, 0)))
            ability = abilities.get(gen4.name_to_const("ABILITY_", mon["ability"]))
            if entry is None or not ability or ability not in entry["abilities"]:
                errors.append(f"RIVALES {trainer} {mon['species']}: «{mon['ability']}» no es una habilidad suya en la 4.ª gen")
    return errors


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tree", type=Path)
    ap.add_argument("--elf", type=Path, help="ELF compilado (por defecto ÁRBOL/pokefirered.elf)")
    args = ap.parse_args()
    game = args.tree.resolve()
    elf = (args.elf or game / "pokefirered.elf").resolve()
    errors, checked = compare(game, elf)
    errors += check_rivals(game)
    if errors:
        print("\n".join(errors))
        raise SystemExit(f"check-abilities: {len(errors)} habilidades no coinciden con la 4.ª gen")
    print(f"check-abilities: {checked} especies y formas ({LAST_DEX} números nacionales) con las habilidades de "
          "Platino y sin habilidad oculta")


if __name__ == "__main__":
    main()
