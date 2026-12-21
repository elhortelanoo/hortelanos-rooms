#!/usr/bin/env python3
"""Genera data/gen4/species_abilities.json desde pret/pokeplatinum (commit fijado).

Es la referencia de las habilidades normales de la 4.ª gen que aplican los parches y que vigila
check-abilities.py. La compilación NO ejecuta este script ni necesita red: el JSON va en el repositorio.

    python3 scripts/fetch-gen4-abilities.py                  # descarga en un directorio temporal
    python3 scripts/fetch-gen4-abilities.py --checkout DIR   # usa una copia ya descargada en ese commit
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/gen4/species_abilities.json"
URL = "https://github.com/pret/pokeplatinum.git"
COMMIT = "79f40c44924565dc1e88a498db9728f633dabe01"
PATHS = ["/res/pokemon/**/data.json", "/generated/abilities.txt", "/generated/species.txt"]


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "credential.helper=", "-C", str(cwd), *args],
                          check=True, capture_output=True, text=True).stdout.strip()


def fetch(dest: Path) -> None:
    git(dest, "init", "-q")
    git(dest, "remote", "add", "origin", URL)
    git(dest, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", COMMIT)
    git(dest, "sparse-checkout", "set", "--no-cone", *PATHS)
    git(dest, "checkout", "-q", "FETCH_HEAD")


def build(src: Path) -> dict:
    head = git(src, "rev-parse", "HEAD")
    if head != COMMIT:
        raise SystemExit(f"la copia está en {head} y debe estar en {COMMIT}")
    lines = lambda p: (src / p).read_text(encoding="utf-8").split()
    ability_names = lines("generated/abilities.txt")
    ability_ids = {name: i for i, name in enumerate(ability_names)}
    species_list = lines("generated/species.txt")

    def entry(path: Path) -> dict:
        pair = json.loads(path.read_text(encoding="utf-8"))["abilities"]
        if len(pair) != 2:
            raise SystemExit(f"{path}: se esperaban dos habilidades normales y hay {pair}")
        ids = [ability_ids[a] for a in pair]
        return {"abilities": ids, "source_names": [ability_names[i] for i in ids]}

    species = {}
    for dex in range(1, 494):
        const = species_list[dex]
        folder = const.removeprefix("SPECIES_").lower()
        species[str(dex)] = {"species": const, **entry(src / "res/pokemon" / folder / "data.json")}
    forms = {}
    for path in sorted((src / "res/pokemon").glob("*/forms/*/data.json")):
        base, form = path.parts[-4], path.parts[-2]
        forms[f"SPECIES_{base.upper()}_{form.upper()}"] = entry(path)
    return {
        "source": {"repository": URL, "commit": COMMIT, "files": "res/pokemon/**/data.json",
                   "generator": "scripts/fetch-gen4-abilities.py",
                   "note": "abilities = [primera, segunda] como identificadores numéricos; 0 = ninguna. "
                           "La 4.ª gen no tiene habilidad oculta."},
        "species": species,
        "forms": forms,
    }


def dump(data: dict) -> str:
    row = lambda v: json.dumps(v, ensure_ascii=False)
    block = lambda d: ",\n".join(f"    {row(k)}: {row(v)}" for k, v in d.items())
    return ('{\n  "source": ' + row(data["source"]) + ',\n  "species": {\n' + block(data["species"])
            + '\n  },\n  "forms": {\n' + block(data["forms"]) + "\n  }\n}\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkout", type=Path, help="copia de pokeplatinum ya descargada en el commit fijado")
    args = ap.parse_args()
    if args.checkout:
        data = build(args.checkout.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            fetch(Path(tmp))
            data = build(Path(tmp))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(dump(data), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(data['species'])} especies y {len(data['forms'])} formas")


if __name__ == "__main__":
    main()
