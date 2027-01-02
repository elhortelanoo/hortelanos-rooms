#!/usr/bin/env python3
"""Lo que lleva la ROM ya compilada: reglas de 4.ª generación y los equipos de overlay/data/equipos.party, dato a dato.

    check-campeones.py ÁRBOL            (lo llama build.sh después de compilar)

No usa check-gen4.py entero: ese comprobador es de Cintia y solo admite ataques de Platino.
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import engine_data  # noqa: E402  (trae check-abilities y, con él, check-gen4)
import equipos  # noqa: E402
import locale_guard  # noqa: E402

abil = engine_data.abil
FIELDS = ("nickname", "ev", "iv", "moves", "species", "heldItem", "ability", "lvl", "friendship")
STAT_ORDER = ("HP", "Atk", "Def", "Spe", "SpA", "SpD")   # orden de los bits de IV en el motor (los EV van en el de equipos.STATS)
PROBE = f"""#include "global.h"
#include "data.h"
#include "battle_ai_main.h"
#include "constants/battle_ai.h"
#include "constants/difficulty.h"
#include "constants/trainers.h"
#include "constants/opponents.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/abilities.h"
#include "constants/species.h"
#include "constants/pokemon.h"
const unsigned int gLayout[] = {{ sizeof(struct TrainerMon), {", ".join(f"offsetof(struct TrainerMon, {f})" for f in FIELDS)},
    sizeof(enum Move), sizeof(struct Trainer), offsetof(struct Trainer, party), TRAINERS_COUNT, DIFFICULTY_NORMAL, offsetof(struct Trainer, aiFlags) }};
const unsigned long long gAi[] = {{ AI_FLAG_BASIC_TRAINER | AI_FLAG_OMNISCIENT | AI_FLAG_SMART_SWITCHING | AI_FLAG_SMART_MON_CHOICES
    | AI_FLAG_PP_STALL_PREVENTION | AI_FLAG_RANDOMIZE_SWITCHIN | AI_FLAG_PREDICTION }};
const struct TrainerMon gBitsNature = {{ .nature = -1 }};
const struct TrainerMon gBitsGender = {{ .gender = -1 }};
const struct TrainerMon gBitsShiny = {{ .isShiny = -1 }};
const struct Trainer gBitsSize = {{ .partySize = -1 }};
"""


def const(prefix: str, name: str) -> str:
    return prefix + re.sub(r"[^A-Z0-9]+", "_", name.upper().replace("'", "")).strip("_")


def compile_probe(game: Path, extra: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="campeones-"))
    src, obj = tmp / "probe.c", tmp / "probe.o"
    src.write_text(PROBE + extra, encoding="utf-8")
    run = subprocess.run(
        [abil.compiler(), "-c", "-iquote", "include", "-DMODERN=1", "-DTESTING=0", "-DFIRERED", "-std=gnu17", "-mthumb",
         "-mthumb-interwork", "-mabi=apcs-gnu", "-march=armv4t", "-fno-toplevel-reorder", "-fno-zero-initialized-in-bss",
         str(src), "-o", str(obj)], cwd=game, capture_output=True, text=True)
    if run.returncode:
        raise SystemExit(f"check-campeones: no compila la sonda:\n{run.stderr[:3000]}")
    return obj


def bits(raw: bytes) -> tuple[int, int]:
    mask = int.from_bytes(raw, "little")
    shift = (mask & -mask).bit_length() - 1
    return shift, mask >> shift


def main() -> None:
    game = Path(sys.argv[1]).resolve()
    elf, rom = game / "pokefirered.elf", (game / "pokefirered.gba").read_bytes()
    teams = equipos.load((ROOT / "overlay/data/equipos.party").read_text(encoding="utf-8"))
    declared = (game / "include/constants/opponents_frlg.h").read_text(encoding="utf-8")
    skipped = [n for n in teams if not re.search(rf"#define\s+{n}\s", declared)]
    if skipped:
        raise SystemExit(f"check-campeones: equipos.party tiene equipos sin entrenador declarado: {', '.join(skipped)}")
    errors, checked = abil.compare(game, elf)

    # Los nombres del archivo, convertidos a número por el propio compilador.
    want_ids = [const("TRAINER_", n[8:]) for n in teams]
    names = []
    for team in teams.values():
        for mon in team.mons:
            names += [const("SPECIES_", mon.species), const("ITEM_", mon.item), const("ABILITY_", mon.ability),
                      const("NATURE_", mon.nature), *(const("MOVE_", m) for m in mon.moves)]

    obj = compile_probe(game, "const unsigned int gIds[] = {" + ", ".join(want_ids) + "};\n"
                        "const unsigned int gWant[] = {" + ", ".join(names) + "};\n")
    u32 = lambda raw: struct.unpack(f"<{len(raw) // 4}I", raw)
    size, *off, move_size, tsize, off_party, count, normal, off_ai = u32(abil.symbol_bytes(obj, "gLayout"))
    off = dict(zip(FIELDS, off))
    nature, gender, shiny, psize = (
        bits(abil.symbol_bytes(obj, s)) for s in ("gBitsNature", "gBitsGender", "gBitsShiny", "gBitsSize"))
    ids, want = u32(abil.symbol_bytes(obj, "gIds")), iter(u32(abil.symbol_bytes(obj, "gWant")))
    trainers = abil.symbol_bytes(elf, "gTrainers")
    ai = abil.symbol_bytes(obj, "gAi")   # la dificultad de Daily Cintia
    refs = json.loads(abil.REFERENCE.read_text(encoding="utf-8"))
    half = lambda raw, at: struct.unpack_from("<H", raw, at)[0]

    mons = 0
    for (name, team), tid in zip(teams.items(), ids):
        for diff in range(len(trainers) // (tsize * count)):
            raw = trainers[(diff * count + tid) * tsize:][:tsize]
            if diff != normal and any(raw):
                errors.append(f"{name}: tiene otro equipo en la dificultad {diff}")
        raw = trainers[(normal * count + tid) * tsize:][:tsize]
        if (int.from_bytes(raw, "little") >> psize[0]) & psize[1] != 6:
            errors.append(f"{name}: no lleva seis Pokémon")
        if raw[off_ai:off_ai + 8] != ai:
            errors.append(f"{name}: no lleva la dificultad de Daily Cintia")
        ptr = struct.unpack_from("<I", raw, off_party)[0] - 0x08000000
        for i, mon in enumerate(team.mons):
            raw = rom[ptr + i * size:][:size]
            whole = int.from_bytes(raw, "little")
            species, item, ability, nat, *moves = (next(want) for _ in range(8))
            iv = struct.unpack_from("<I", raw, off["iv"])[0]
            ev = struct.unpack_from("<I", raw, off["ev"])[0]
            evs = list(rom[ev - 0x08000000:][:6]) if ev else [0] * 6
            got = {
                "especie": half(raw, off["species"]), "objeto": half(raw, off["heldItem"]),
                "habilidad": half(raw, off["ability"]), "nivel": raw[off["lvl"]], "amistad": raw[off["friendship"]],
                "naturaleza": (whole >> nature[0]) & nature[1], "sexo": (whole >> gender[0]) & gender[1],
                "variocolor": bool((whole >> shiny[0]) & shiny[1]),
                "ataques": [int.from_bytes(raw[off["moves"] + k * move_size:][:move_size], "little") for k in range(4)],
                "IV": [(iv >> (5 * k)) & 31 for k in range(6)], "EV": evs,
            }
            exp = {
                "especie": species, "objeto": item, "habilidad": ability, "nivel": 100, "amistad": 255,
                "naturaleza": nat, "sexo": {"": 3, "M": 1, "F": 2}[mon.gender], "ataques": moves,
                "variocolor": mon.shiny,
                "IV": [mon.ivs[s] for s in STAT_ORDER], "EV": [mon.evs[s] for s in equipos.STATS],
            }
            mons += 1
            errors += [f"{name} {mon.species}: {k}: la ROM lleva {got[k]} y el archivo {exp[k]}" for k in exp if got[k] != exp[k]]
            if "Hidden Power" in mon.moves:
                kind = equipos.hidden_power_type(dict(zip(STAT_ORDER, got["IV"])))
                if kind != mon.hidden_power:
                    errors.append(f"{name} {mon.species}: Poder Oculto {kind} y debe ser {mon.hidden_power}")
            ref = refs["forms"].get(const("SPECIES_", mon.species)) or refs["species"].get(str(species), {"abilities": []})
            if ability not in ref["abilities"]:
                errors.append(f"{name} {mon.species}: {mon.ability} no es una habilidad suya en Platino")
    if errors:
        print("\n".join(errors))
        raise SystemExit(f"check-campeones: {len(errors)} diferencias")
    print(f"check-campeones: {len(teams)} equipos ({mons} Pokémon) idénticos a equipos.party; {checked} especies con sus "
          f"habilidades de 4.ª gen")
    subprocess.check_call([sys.executable, str(HERE / "check-kings-rock.py"), str(game)])


if __name__ == "__main__":
    main()
