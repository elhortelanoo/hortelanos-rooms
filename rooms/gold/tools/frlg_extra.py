#!/usr/bin/env python3
"""Genera overlay/include/dailygold_frlg_moves.h: los movimientos de tutor y de huevo de Rojo Fuego que Daily Gold suma a
los de Esmeralda (nivel + MT/MO). Son los que añadía src/dailyred_team.c de elhortelanoo/dailygold 0.1.18:
los 15 tutores, el movimiento del tutor de cada inicial de Kanto y los huevos de la propia especie, todo sin COMESUEÑOS.

uso:  python3 tools/frlg_extra.py POKEFIRERED EXPANSION [--check]

  POKEFIRERED  pret/pokefirered @ 037335f (src/data/pokemon/{tutor_learnsets,egg_moves}.h)
  --check      no escribe: falla si el archivo no es el que saldría
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOM = Path(__file__).resolve().parents[1]
STEVEN = ROOM.parent / "steven/_legacy"
sys.path.insert(0, str(STEVEN / "tools"))
import emerald_reference as er  # noqa: E402

OUT = ROOM / "overlay/include/dailygold_frlg_moves.h"
STARTERS = {"SPECIES_VENUSAUR": "MOVE_FRENZY_PLANT", "SPECIES_CHARIZARD": "MOVE_BLAST_BURN", "SPECIES_BLASTOISE": "MOVE_HYDRO_CANNON"}
MAX_CANDIDATES = 128  # MAX_CANDIDATE_MOVES de overlay/src/dailymaximo_team.c


def tutor(fr: Path) -> dict[str, list[str]]:
    text = (fr / "src/data/pokemon/tutor_learnsets.h").read_text(encoding="utf-8")
    order = re.findall(r"\[TUTOR_(MOVE_\w+)\]\s*=\s*MOVE_", text)
    assert len(order) == 15, order
    out = {}
    for m in re.finditer(r"\[(SPECIES_\w+)\]\s*=\s*([^,]*),", text[text.index("sTutorLearnsets"):]):
        known = set(re.findall(r"TUTOR\((MOVE_\w+)\)", m[2]))
        assert known <= set(order), known
        out[m[1]] = [mv for mv in order if mv in known]
    return out


def egg(fr: Path) -> dict[str, list[str]]:
    text = (fr / "src/data/pokemon/egg_moves.h").read_text(encoding="utf-8")
    text = text[text.index("gEggMoves"):]
    return {"SPECIES_" + m[1]: re.findall(r"MOVE_\w+", m[2]) for m in re.finditer(r"egg_moves\((\w+),(.*?)\)", text, re.S)}


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 2:
        raise SystemExit(__doc__)
    fr, game = map(Path, args)
    numbers, moves = er.game_species(game), er.game_moves(game)
    conv = lambda mv: moves[er.norm(er.MOVE_ALIASES.get(mv, mv))]
    emerald = json.loads((STEVEN / "tests/reference/emerald_learnsets.json").read_text(encoding="utf-8"))
    base = {numbers[s]: {mv for _, mv in emerald["nivel"][s]} | set(emerald["mt"][s]) for s in emerald["nivel"]}
    names = {numbers[s]: s for s in emerald["nivel"]}
    tutors, eggs = tutor(fr), egg(fr)
    missing = [s for s in [*tutors, *eggs] if s not in numbers and s != "SPECIES_NONE"]
    assert not missing, missing
    assert len(eggs) == text_count(fr) and len(names) == 386, (len(eggs), len(names))

    extra: dict[int, list[str]] = {i: [] for i in range(1, 387)}
    for sp, mvs in [*tutors.items(), *((s, [m]) for s, m in STARTERS.items()), *eggs.items()]:
        if sp == "SPECIES_NONE":
            continue
        for mv in map(conv, mvs):
            row = extra[numbers[sp]]
            if mv != "MOVE_DREAM_EATER" and mv not in row and mv not in base[numbers[sp]]:
                row.append(mv)
    most = max(len(base[i]) + len(extra[i]) for i in extra)
    assert most <= MAX_CANDIDATES, most

    start, flat = [0, 0], []
    for i in range(1, 387):
        flat += extra[i]
        start.append(len(flat))
    lines = [
        "// GENERADO por rooms/gold/tools/frlg_extra.py (no editar a mano). Movimientos de tutor y de huevo de Rojo Fuego",
        "// (pret/pokefirered @ 037335f) que cada especie no aprende ya por nivel o MT/MO en Esmeralda. Sin COMESUEÑOS.",
        "// Los de cada especie van de sFrlgExtraStart[especie] a sFrlgExtraStart[especie + 1].",
        "static const u16 sFrlgExtraStart[SPECIES_DEOXYS + 2] =", "{",
        *("    " + ", ".join(map(str, start[i:i + 16])) + "," for i in range(0, len(start), 16)), "};", "",
        "static const u16 sFrlgExtraMoves[] =", "{",
        *(f"    /* {names[i][8:]} */ " + " ".join(m + "," for m in extra[i]) for i in extra if extra[i]), "};"]
    text = "\n".join(lines) + "\n"
    print(f"{len(flat)} movimientos extra; {sum(map(bool, extra.values()))} especies; como mucho {most} candidatos por especie")
    if "--check" in sys.argv:
        if OUT.read_bytes().replace(b"\r\n", b"\n") != text.encode():
            raise SystemExit("dailygold_frlg_moves.h no coincide con pokefirered")
        print("dailygold_frlg_moves.h: OK")
        return
    OUT.write_text(text, encoding="utf-8", newline="\n")


def text_count(fr: Path) -> int:
    return (fr / "src/data/pokemon/egg_moves.h").read_text(encoding="utf-8").count("egg_moves(") - 1  # la macro


if __name__ == "__main__":
    main()
