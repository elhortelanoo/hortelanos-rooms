#!/usr/bin/env python3
r"""Datos de POKÉMON PLATINO que faltan para comprobar la legalidad de los equipos rivales: movimientos huevo,
de tutor y preevolución de las 493 especies (los de nivel y MT/MO ya están en platinum_learnsets.json).

  python3 tools/platinum_rival_reference.py                  descarga en un directorio temporal y escribe
  python3 tools/platinum_rival_reference.py --checkout DIR   usa una copia ya descargada en el commit fijado

Escribe tests/reference/platinum_rival_moves.json, que va en el repositorio: la compilación no usa la red.
Lo lee scripts/check-gen4.py. No lo usa el generador del equipo del jugador.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import platinum_reference as pt  # noqa: E402

OUT = pt.ROOT / "tests/reference/platinum_rival_moves.json"


def build(src: Path) -> dict:
    head = pt.git(src, "rev-parse", "HEAD")
    if head != pt.COMMIT:
        raise SystemExit(f"la copia está en {head} y debe estar en {pt.COMMIT}")
    species_list = (src / "generated/species.txt").read_text(encoding="utf-8").split()
    move_list = (src / "generated/moves.txt").read_text(encoding="utf-8").split()
    move_id = {name: number for number, name in enumerate(move_list)}
    dex_of = {name: number for number, name in enumerate(species_list)}

    data = {}
    for dex in range(1, pt.LAST_SPECIES + 1):
        folder = species_list[dex].removeprefix("SPECIES_").lower()
        data[dex] = json.loads((src / f"res/pokemon/{folder}/data.json").read_text(encoding="utf-8"))

    previous: dict[int, int] = {}
    for dex, row in data.items():
        for evolution in row.get("evolutions", []):
            for value in (evolution.values() if isinstance(evolution, dict) else evolution):
                target = dex_of.get(value) if isinstance(value, str) else None
                if target and target != dex:
                    previous[target] = dex

    species = {}
    for dex, row in data.items():
        learnset = row.get("learnset", {})
        species[str(dex)] = {
            "pre": previous.get(dex, 0),
            "huevo": sorted(move_id[m] for m in learnset.get("egg_moves", [])),
            "tutor": sorted(move_id[m] for m in learnset.get("by_tutor", [])),
        }
    return {"fuente": "pret/pokeplatinum: res/pokemon/**/data.json (egg_moves, by_tutor, evolutions)",
            "commit": head, "especies": species}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkout", type=Path)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as temporary:
        src = args.checkout
        if src is None:
            src = Path(temporary)
            pt.fetch(src)
        ref = build(src.resolve())
    rows = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in ref["especies"].items())
    OUT.write_text(f'{{\n "fuente": {json.dumps(ref["fuente"], ensure_ascii=False)},\n'
                   f' "commit": "{ref["commit"]}",\n "especies": {{\n{rows}\n }}\n}}\n', encoding="utf-8")
    pre = sum(1 for v in ref["especies"].values() if v["pre"])
    eggs = sum(1 for v in ref["especies"].values() if v["huevo"])
    print(f"{OUT.relative_to(pt.ROOT)}: {len(ref['especies'])} especies, {pre} con preevolución, {eggs} con "
          "movimientos huevo")


if __name__ == "__main__":
    main()
