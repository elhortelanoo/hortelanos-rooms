#!/usr/bin/env python3
r"""Comprueba que los datos de aprendizaje del generador de equipos del jugador son los de POKÉMON PLATINO.

  python3 scripts/check-tmhm.py [pokeemerald-expansion]

La compilación FALLA si:
  1. tests/reference/platinum_learnsets.json no es la referencia completa (493 especies, 467 movimientos, 92 MT y
     8 MO del commit fijado de pret/pokeplatinum);
  2. overlay/include/dailymax_platinum.h no coincide, especie por especie, con la referencia en la lista de máquinas,
     la compatibilidad con MT/MO o los movimientos por nivel;
  3. MAX_CANDIDATE_MOVES de overlay/src/dailymaximo_team.c no da para la especie con más movimientos posibles (los que
     sobraran se descartarían sin avisar);
  4. el generador vuelve a usar las tablas de la expansion (CanLearnTeachableMove / GetSpeciesLevelUpLearnset);
  5. los números de especies o movimientos de la referencia no son los de la expansion, o el árbol tiene una copia
     distinta del .h (no se aplicó el overlay);
  6. si hay un checkout de pokeplatinum a mano (variable DAILYCINTIA_PLATINUM), la referencia tampoco coincide con sus
     archivos.

No necesita red.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "pokeemerald-expansion"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "scripts"))
import locale_guard  # noqa: E402
import platinum_reference as pr  # noqa: E402

errors: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def table(header: str, name: str) -> str:
    m = re.search(name + r"\[[^\]]*\](?:\[\d+\])?\s*=\s*\{(.*?)\n\};", header, re.S)
    return m.group(1) if m else ""


def define(text: str, name: str) -> int | None:
    m = re.search(rf"^#define\s+{name}\s+(\d+)", text, re.M)
    return int(m.group(1)) if m else None


def check_reference(ref: dict) -> None:
    if ref.get("commit") != pr.COMMIT:
        fail(f"la referencia es del commit {ref.get('commit')} y debe ser {pr.COMMIT}")
    if list(ref["maquinas"]) != pr.MACHINES or len(set(ref["maquinas"].values())) != 100:
        fail("la referencia debe tener MT01-MT92 y MO01-MO08, en orden y sin movimientos repetidos")
    ids = sorted(row["id"] for row in ref["especies"].values())
    if ids != list(range(1, 494)):
        fail(f"la referencia debe tener las especies 1-493 (tiene {len(ids)})")
    ids = sorted(row["id"] for row in ref["movimientos"].values())
    if ids != list(range(1, 468)):
        fail(f"la referencia debe tener los movimientos 1-467 (tiene {len(ids)})")
    for name, row in ref["especies"].items():
        if not row["nivel"]:
            fail(f"la referencia no tiene movimientos por nivel para {name}")
        for _, move in row["nivel"]:
            if move not in ref["movimientos"]:
                fail(f"{name}: {move} no es un movimiento 1-467")


def check_header(ref: dict, header: str) -> None:
    machines = list(ref["maquinas"].values())
    listed = re.findall(r"MOVE_\w+", table(header, "sPlatinumMachines"))
    if listed != machines:
        diff = [(i, a, b) for i, (a, b) in enumerate(zip(listed, machines)) if a != b][:5]
        fail(f"dailymax_platinum.h: sPlatinumMachines no son las 92 MT + 8 MO en orden ({len(listed)}; {diff})")

    masks = {}
    for m in re.finditer(r"\[(SPECIES_\w+)\] = \{ ((?:0x[0-9A-F]{8}(?:, )?){4}) \}", table(header, "sPlatinumMachineMask")):
        words = [int(w, 16) for w in m.group(2).split(", ")]
        if m.group(1) in masks:
            fail(f"dailymax_platinum.h: {m.group(1)} repetido en la tabla de MT/MO")
        masks[m.group(1)] = sum(w << (32 * i) for i, w in enumerate(words))
    for name, row in ref["especies"].items():
        want = {ref["maquinas"][m] for m in row["mt"]}
        if name not in masks:
            fail(f"dailymax_platinum.h: falta {name} en la tabla de MT/MO")
            continue
        got = {machines[i] for i in range(100) if masks[name] >> i & 1}
        if got != want or masks[name] >> 100:
            fail(f"dailymax_platinum.h: MT/MO de {name} no coinciden con Platino. Sobran {sorted(got - want)}, "
                 f"faltan {sorted(want - got)}")
    for name in masks:
        if name not in ref["especies"]:
            fail(f"dailymax_platinum.h: {name} no está en la referencia")

    starts = [int(x) for x in re.findall(r"\d+", table(header, "sPlatinumLevelUpStart"))]
    flat = re.findall(r"MOVE_\w+", table(header, "sPlatinumLevelUpMoves"))
    if len(starts) != 495:
        fail(f"dailymax_platinum.h: sPlatinumLevelUpStart debería tener 495 entradas (tiene {len(starts)})")
    elif starts[0] or starts[1] or starts[-1] != len(flat):
        fail("dailymax_platinum.h: sPlatinumLevelUpStart no empieza en 0 o no acaba donde acaba la lista")
    else:
        for name, row in ref["especies"].items():
            got = flat[starts[row["id"]]:starts[row["id"] + 1]]
            want = [move for _, move in row["nivel"]]
            if got != want:
                fail(f"dailymax_platinum.h: movimientos por nivel de {name} no coinciden con Platino "
                     f"(sobran {sorted(set(got) - set(want))}, faltan {sorted(set(want) - set(got))})")

    biggest = pr.max_candidates(ref)
    for name, want in (("DAILYMAX_PLATINUM_SPECIES", 493), ("DAILYMAX_PLATINUM_MACHINES", 100),
                       ("DAILYMAX_PLATINUM_MAX_CANDIDATES", biggest)):
        if define(header, name) != want:
            fail(f"dailymax_platinum.h: {name} vale {define(header, name)} y debe ser {want}")


def main() -> None:
    ref = json.loads(pr.REFERENCE.read_text(encoding="utf-8"))
    check_reference(ref)
    header = pr.HEADER.read_text(encoding="utf-8")
    check_header(ref, header)
    biggest = pr.max_candidates(ref)

    team = (ROOT / "overlay/src/dailymaximo_team.c").read_text(encoding="utf-8")
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", team, flags=re.S)
    cap = define(code, "MAX_CANDIDATE_MOVES")
    if cap is None or cap < biggest:
        fail(f"dailymaximo_team.c: MAX_CANDIDATE_MOVES vale {cap} y hay una especie con {biggest} movimientos posibles")
    elif cap > 255:
        fail(f"dailymaximo_team.c: MAX_CANDIDATE_MOVES vale {cap} y el contador es de 8 bits (máximo 255)")
    for bad in ("CanLearnTeachableMove", "GetSpeciesLevelUpLearnset", "sEmerald", "sGen3Machines"):
        if bad in code:
            fail(f"dailymaximo_team.c: el generador del jugador vuelve a usar {bad}")
    for need in ("sPlatinumMachineMask", "sPlatinumMachines", "sPlatinumLevelUpMoves"):
        if need not in code:
            fail(f"dailymaximo_team.c: el generador no usa los datos de Platino ({need})")

    species = locale_guard.enum_consts(GAME / "include/constants/species.h", "SPECIES_")
    moves = locale_guard.enum_consts(GAME / "include/constants/moves.h", "MOVE_")
    for consts, rows in ((species, ref["especies"]), (moves, ref["movimientos"])):
        for name, row in rows.items():
            if consts.get(name) != row["id"]:
                fail(f"{name} es el número {row['id']} en la referencia y {consts.get(name)} en la expansion")

    copy = GAME / "include/dailymax_platinum.h"
    if not copy.is_file() or copy.read_bytes().replace(b"\r\n", b"\n") != pr.HEADER.read_bytes().replace(b"\r\n", b"\n"):
        fail("include/dailymax_platinum.h del juego no es el de overlay/ (¿no se aplicó apply-dailymaximo.sh?)")

    checkout = os.environ.get("DAILYCINTIA_PLATINUM")
    if checkout:
        fresh = pr.build(Path(checkout).resolve(), GAME.resolve())
        for key in ("maquinas", "especies", "movimientos"):
            if fresh[key] != ref[key]:
                fail(f"la referencia ({key}) no coincide con el pokeplatinum de {checkout}. "
                     "Regenera con tools/platinum_reference.py --write")
        note = f"y con el checkout {checkout}"
    else:
        note = "(sin checkout de pokeplatinum a mano: solo contra tests/reference/platinum_learnsets.json)"

    if errors:
        print(f"check-tmhm: {len(errors)} problema(s):", file=sys.stderr)
        for e in errors[:30]:
            print("  -", e, file=sys.stderr)
        raise SystemExit(1)
    print(f"check-tmhm OK: 493 especies (100 MT/MO y movimientos por nivel) de Platino @ {ref['commit'][:8]}; máximo "
          f"{biggest} movimientos candidatos de {cap} {note}.")


if __name__ == "__main__":
    main()
