#!/usr/bin/env python3
"""Descarga las fuentes del castellano de la 4.ª gen y guarda en el repo SOLO lo que se usa, con su procedencia.

    python3 scripts/fetch-gen4-spanish.py

Escribe:
  locale/es/gen4/pokeapi.json   nombres y descripciones en «es» (datos CSV de PokeAPI en un commit fijado)
  locale/es/gen4/wikidex.json   nombres (listas) y, de cada ficha, la presentación y el apartado «Efecto»,
                                con su título, revisión y dirección

La compilación NO ejecuta este script ni necesita red. Los textos que se aplican al juego no son estos:
son los de locale/es/gen4/textos.json, revisados a mano a partir de ellos.

WikiDex: solo se piden páginas /wiki/… (su robots.txt veta la API), una cada 1,5 s. Su texto es CC BY-SA.
Las descargas en bruto se guardan en .cache/gen4-spanish/ y se reutilizan.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "locale/es/gen4"
CACHE = ROOT / ".cache/gen4-spanish"
USER_AGENT = "locale-fetch/1.0"

POKEAPI_REPO = "https://github.com/PokeAPI/pokeapi"
POKEAPI_COMMIT = "de6760be38b60a3024f1d9054330ff265f0dc619"
POKEAPI_RAW = f"https://raw.githubusercontent.com/PokeAPI/pokeapi/{POKEAPI_COMMIT}/data/v2/csv/"
ES, EN = "7", "9"

WIKIDEX = "https://www.wikidex.net/wiki/"

SPECIES = range(387, 494)
ABILITIES = range(1, 124)
# Fichas de habilidad: las de 4.ª y las de 1.ª-3.ª cuya descripción seguía en inglés.
ABILITY_PAGES = [12, 31, 35, 40, 57, 58, *range(77, 124)]
MOVES = range(355, 468)
ITEMS = ["life-orb", "choice-specs", "choice-scarf", "focus-sash", "expert-belt", "wide-lens", "razor-claw",
         "custap-berry", "muscle-band", "wise-glasses", "griseous-orb",
         # Objetos de los equipos de CINTIA cuyo texto seguía en inglés.
         "black-glasses", "leftovers", "sitrus-berry", "yache-berry",
         # Los de los equipos definitivos.
         "spooky-plate", "black-sludge", "haban-berry",
         # Objetos de forma del equipo especial (Gran Diamansfera y Gran Lustresfera son de 8.ª gen).
         "adamant-crystal", "lustrous-globe"]
# Las demás tablas (Arceus de los días de evento): su texto es como el de la Tabla Terror; basta PokeAPI, sin ficha de WikiDex.
PLATES = [f"{n}-plate" for n in ("flame", "splash", "zap", "meadow", "icicle", "fist", "toxic", "earth", "sky", "mind", "insect",
                                 "stone", "draco", "dread", "iron")]


# ---------------------------------------------------------------- descargas
def download(url: str, name: str, pause: float = 0.0) -> str:
    path = CACHE / name
    if path.is_file():
        return path.read_text(encoding="utf-8")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        text = response.read().decode("utf-8")
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    time.sleep(pause)
    return text


def table(name: str) -> list[dict]:
    text = download(POKEAPI_RAW + name + ".csv", f"pokeapi-{POKEAPI_COMMIT[:10]}-{name}.csv")
    return list(csv.DictReader(io.StringIO(text)))


# ---------------------------------------------------------------- PokeAPI
def pokeapi() -> dict:
    versions = {r["id"]: r["identifier"] for r in table("version_groups")}

    def names(csv_name: str, key: str, ids: set[int]) -> dict[int, dict]:
        out: dict[int, dict] = {i: {} for i in ids}
        for r in table(csv_name):
            i = int(r[key])
            if i in ids and r["local_language_id"] in (ES, EN):
                out[i]["name_es" if r["local_language_id"] == ES else "name_en"] = r["name"]
        return out

    def flavors(csv_name: str, key: str, into: dict[int, dict]) -> None:
        for r in table(csv_name):
            i = int(r[key])
            if i in into and r["language_id"] == ES:
                into[i].setdefault("flavor_es", {})[versions[r["version_group_id"]]] = r["flavor_text"]

    species = names("pokemon_species_names", "pokemon_species_id", set(SPECIES))
    abilities = names("ability_names", "ability_id", set(ABILITIES))
    flavors("ability_flavor_text", "ability_id", abilities)
    moves = names("move_names", "move_id", set(MOVES))
    flavors("move_flavor_text", "move_id", moves)
    item_ids = {r["identifier"]: int(r["id"]) for r in table("items")}
    items = names("item_names", "item_id", {item_ids[i] for i in ITEMS + PLATES})
    flavors("item_flavor_text", "item_id", items)
    return {
        "source": {"name": "PokeAPI", "repository": POKEAPI_REPO, "commit": POKEAPI_COMMIT,
                   "files": "data/v2/csv/*.csv", "language": "es (id 7); en (id 9) solo para identificar",
                   "license": "BSD-3-Clause (datos); los textos de los juegos son de sus titulares",
                   "generator": "scripts/fetch-gen4-spanish.py"},
        "species": species,
        "abilities": abilities,
        "moves": moves,
        "items": {ident: items[item_ids[ident]] for ident in ITEMS + PLATES},
    }


# ---------------------------------------------------------------- WikiDex
class Page(HTMLParser):
    """Filas de tablas, párrafos y apartados (h2/h3) de una página."""

    SKIP = {"script", "style"}

    def __init__(self, html: str):
        super().__init__()
        self.rows: list[list[str]] = []
        self.blocks: list[tuple[str, str, str]] = []  # (apartado h2, subapartado h3, texto)
        self._skip = 0
        self._cells: list[str] | None = None
        self._cell: list[str] | None = None
        self._block: list[str] | None = None
        self._heading: str | None = None
        self._buffer: list[str] = []
        self._edit = 0
        self.h2 = self.h3 = ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get("class") or ""
        if tag in self.SKIP:
            self._skip += 1
        elif tag == "span" and self._edit:
            self._edit += 1
        elif tag == "span" and "mw-editsection" in classes:
            self._edit = 1
        elif tag == "tr":
            self._cells = []
        elif tag in ("td", "th") and self._cells is not None:
            self._cell = []
        elif tag in ("p", "li", "dd", "dt"):
            self._block = []
        elif tag in ("h2", "h3", "h4"):
            self._heading, self._buffer = tag, []

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip -= 1
        elif tag == "span" and self._edit:
            self._edit -= 1
        elif tag in ("td", "th") and self._cell is not None and self._cells is not None:
            self._cells.append(clean("".join(self._cell)))
            self._cell = None
        elif tag == "tr" and self._cells is not None:
            self.rows.append(self._cells)
            self._cells = None
        elif tag in ("p", "li", "dd", "dt") and self._block is not None:
            text = clean("".join(self._block))
            if text:
                self.blocks.append((self.h2, self.h3, text))
            self._block = None
        elif tag == self._heading:
            title = clean("".join(self._buffer))
            if tag == "h2":
                self.h2, self.h3 = title, ""
            else:
                self.h3 = title
            self._heading = None

    def handle_data(self, data):
        if self._skip or self._edit:
            return
        if self._heading:
            self._buffer.append(data)
        if self._cell is not None:
            self._cell.append(data)
        if self._block is not None:
            self._block.append(data)


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xad", "")).strip()


def wiki(title: str) -> tuple[str, str]:
    url = WIKIDEX + urllib.parse.quote(title.replace(" ", "_"), safe="_.-()'")
    name = "wikidex-" + re.sub(r"[^\w.-]+", "_", title) + ".html"
    return download(url, name, pause=1.5), url


def meta(html: str, url: str) -> dict:
    title = re.search(r'"wgTitle":"((?:\\.|[^"\\])*)"', html)
    revision = re.search(r'"wgRevisionId":(\d+)', html)
    categories = re.search(r'"wgCategories":(\[.*?\])', html)
    return {"title": json.loads(f'"{title.group(1)}"') if title else "",
            "revision": int(revision.group(1)) if revision else 0, "url": url,
            "categories": json.loads(categories.group(1)) if categories else []}


def article(name_es: str, name_en: str, kind: str) -> dict:
    """Ficha de un movimiento, habilidad u objeto: comprueba que habla de ese nombre inglés."""
    suffix = {"movimientos": "movimiento", "habilidades": "habilidad", "objetos": "objeto"}[kind]
    problems = []
    for title in (name_es, f"{name_es} ({suffix})"):
        try:
            html, url = wiki(title)
        except urllib.error.HTTPError as error:
            problems.append(f"{title}: HTTP {error.code}")
            continue
        page = Page(html)
        intro = next((t for h2, _, t in page.blocks if not h2 and "inglés" in t), "")
        info = meta(html, url)
        if name_en.casefold() not in intro.casefold():
            problems.append(f"{title}: la presentación no nombra «{name_en}»")
            continue
        effect = [f"[{h3}] {t}" if h3 else t for h2, h3, t in page.blocks
                  if h2 == "Efecto" and h3 in ("", "En combate")]
        return {**info, "intro": intro, "effect": effect}
    return {"problem": "; ".join(problems)}


def wikidex(api: dict) -> dict:
    out: dict = {"source": {"name": "WikiDex", "base": WIKIDEX, "license": "CC BY-SA (https://www.wikidex.net)",
                            "retrieved": time.strftime("%Y-%m-%d"),
                            "generator": "scripts/fetch-gen4-spanish.py"}}
    html, url = wiki("Lista_de_Pokémon")
    species = {}
    for row in Page(html).rows:
        if len(row) >= 2 and re.fullmatch(r"0\d{3}", row[0]) and int(row[0]) in SPECIES:
            species.setdefault(int(row[0]), row[1])
    out["species_list"] = {**meta(html, url), "names": dict(sorted(species.items()))}

    html, url = wiki("Lista_de_habilidades")
    abilities = {}
    for row in Page(html).rows:
        if len(row) >= 6 and re.fullmatch(r"\d{3}", row[0]) and int(row[0]) in ABILITIES:
            abilities.setdefault(int(row[0]), {"es": row[1], "ha": row[2], "en": row[3], "description": row[5]})
    out["ability_list"] = {**meta(html, url), "abilities": dict(sorted(abilities.items()))}

    pages: dict = {"moves": {}, "abilities": {}, "items": {}}
    jobs = ([("moves", i, api["moves"][i], "movimientos") for i in MOVES]
            + [("abilities", i, api["abilities"][i], "habilidades") for i in ABILITY_PAGES]
            + [("items", i, api["items"][i], "objetos") for i in ITEMS])
    for n, (group, key, row, kind) in enumerate(jobs, 1):
        pages[group][key] = article(row["name_es"], row["name_en"], kind)
        if n % 25 == 0:
            print(f"  WikiDex: {n}/{len(jobs)} fichas", flush=True)
    out["pages"] = pages
    return out


def dump(data: dict, path: Path) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size} bytes")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    api = pokeapi()
    dump(api, OUT / "pokeapi.json")
    data = wikidex(api)
    dump(data, OUT / "wikidex.json")
    print("especies:", len(data["species_list"]["names"]), "habilidades en lista:",
          len(data["ability_list"]["abilities"]))
    for group, entries in data["pages"].items():
        bad = {k: v["problem"] for k, v in entries.items() if "problem" in v}
        empty = [k for k, v in entries.items() if "problem" not in v and not v["effect"]]
        print(f"{group}: {len(entries) - len(bad)}/{len(entries)} fichas; sin apartado «Efecto»: {empty}")
        for key, problem in bad.items():
            print(f"  PROBLEMA {key}: {problem}")


if __name__ == "__main__":
    main()
