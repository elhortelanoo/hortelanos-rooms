#!/usr/bin/env python3
"""Simulación del mínimo de estadísticas base del equipo del jugador.

Réplica exacta de PickTeamSpecies / PickSpecies (overlay/src/dailymaximo_team.c) con el mismo RNG: la misma semilla da
las mismas seis especies que el juego (se coteja con tests/teams/verify_teams.py). Las estadísticas base son las de la
ROM compilada (pokefirered.elf, con GEN_4) y se comprueban contra Platino antes de simular.

  PATH=.toolchain/arm-none-eabi/bin:$PATH python3 tools/simulate_bst.py [--teams 100000] [--markdown FICHERO]

No cambia ninguna regla: solo mide.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

PARTY_SIZE = 6
MAX_SPECIES_ATTEMPTS = 1000
MAX_TEAM_ATTEMPTS = 1000
LEGENDARY_TEAM_ODDS = 8
WEAK_BST = 300
FIRST_GEN4 = 387

# En el mismo orden que sLegendaries: el orden decide qué legendario sale con cada número aleatorio.
LEGENDARIES_GEN3 = [144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251, 377, 378, 379, 380, 381, 382, 383, 384,
                    385, 386]
LEGENDARIES_GEN4 = LEGENDARIES_GEN3 + [480, 481, 482, 483, 484, 485, 486, 487, 488, 490, 491, 492, 493]


class Rules:
    def __init__(self, bst: list[int], eligible: list[bool], last: int, legends: list[int], minimum: int):
        self.bst, self.eligible, self.last, self.legends, self.minimum = bst, eligible, last, legends, minimum
        # Especies que PickSpecies puede devolver (sin contar las ya usadas en el equipo).
        self.pickable = [s <= last and eligible[s] and s not in set(legends) for s in range(len(bst))]


def pick_team(seed: int, rules: Rules) -> tuple[list[int], int, bool]:
    """(las 6 especies en el orden del equipo, intentos usados, True si se agotaron y se usó el mejor)."""
    state = seed & 0xFFFFFFFF
    last, pickable, bst, minimum = rules.last, rules.pickable, rules.bst, rules.minimum

    def rand() -> int:
        nonlocal state
        state = (1103515245 * state + 24691) & 0xFFFFFFFF  # ISO_RANDOMIZE1
        return state >> 16

    species = [0] * PARTY_SIZE
    first = 0
    if rand() % LEGENDARY_TEAM_ODDS == 0:
        species[0] = rules.legends[rand() % len(rules.legends)]
        first = 1

    best, best_total, attempts, passed = None, 0, 0, False
    while attempts < MAX_TEAM_ATTEMPTS:
        attempts += 1
        total = bst[species[0]] if first else 0
        for i in range(first, PARTY_SIZE):
            for _ in range(MAX_SPECIES_ATTEMPTS):
                state = (1103515245 * state + 24691) & 0xFFFFFFFF
                candidate = 1 + (state >> 16) % last
                if pickable[candidate] and candidate not in species[:i]:
                    break
            else:  # igual que en C: el primero válido en orden (no ocurre en la práctica)
                candidate = next((s for s in range(1, last + 1) if pickable[s] and s not in species[:i]), 1)
            species[i] = candidate
            total += bst[candidate]
        if total >= minimum:
            passed = True
            break
        if total > best_total:
            best_total, best = total, species[:]
    if not passed:
        species = best
    slot = rand() % PARTY_SIZE
    species[0], species[slot] = species[slot], species[0]
    return species, attempts, not passed


def daily_seed(day: date) -> int:
    """La semilla diaria de la web (web/daily.js): FNV-1a de «dailycintia:AAAA-MM-DD»."""
    seed = 0x811C9DC5
    for byte in f"dailycintia:{day.isoformat()}".encode("ascii"):
        seed = ((seed ^ byte) * 0x01000193) & 0xFFFFFFFF
    return seed or 1


def _run_chunk(args):
    seeds, rules = args
    return [pick_team(s, rules) for s in seeds]


def percentile(ordered: list[int], p: float) -> int:
    """Percentil por rango más cercano."""
    return ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)]


def measure(results, rules: Rules) -> dict:
    n = len(results)
    sums = sorted(sum(rules.bst[s] for s in species) for species, _, _ in results)
    legends = set(rules.legends)
    slots = n * PARTY_SIZE
    return {
        "first": 100 * sum(1 for _, a, e in results if a == 1 and not e) / n,
        "attempts": sum(a for _, a, _ in results) / n,
        "exhausted": 100 * sum(1 for *_, e in results if e) / n,
        "mean": sum(sums) / n,
        "p10": percentile(sums, 10),
        "p50": percentile(sums, 50),
        "p90": percentile(sums, 90),
        "weak": 100 * sum(1 for species, _, _ in results if any(rules.bst[s] < WEAK_BST for s in species)) / n,
        "gen4": 100 * sum(1 for species, _, _ in results for s in species if s >= FIRST_GEN4) / slots,
        "legend": 100 * sum(1 for species, _, _ in results if legends & set(species)) / n,
        "legend_slots": 100 * sum(1 for species, _, _ in results for s in species if s in legends) / slots,
    }


def engine_stats(game: Path) -> tuple[list[int], list[bool]]:
    """Suma base y elegibilidad (PS base != 0) de las especies 0-493 de la ROM, cotejadas con Platino."""
    import engine_data

    data = engine_data.load(game)
    ref = json.loads((ROOT / "tests/reference/platinum_learnsets.json").read_text(encoding="utf-8"))
    bad = [name for name, row in ref["especies"].items() if data["species"][row["id"]] != row["base"]]
    if bad:
        raise SystemExit(f"simulate_bst: {len(bad)} especies del motor no tienen las estadísticas de Platino: {bad[:8]}")
    bst = [sum(data["species"][s]) for s in range(494)]
    eligible = [s != 0 and data["species"][s][0] != 0 for s in range(494)]
    return bst, eligible


COLUMNS = [("first", "Aprueba a la 1.ª", "{:.2f} %"), ("attempts", "Intentos medios", "{:.2f}"),
           ("exhausted", "Agota 1000", "{:.3f} %"), ("mean", "Suma media", "{:.1f}"), ("p10", "p10", "{}"),
           ("p50", "p50", "{}"), ("p90", "p90", "{}"), ("weak", "Equipos con base < 300", "{:.2f} %"),
           ("gen4", "Huecos de 4.ª", "{:.2f} %"), ("legend", "Equipos con legendario", "{:.2f} %"),
           ("legend_slots", "Huecos legendarios", "{:.2f} %")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--teams", type=int, default=100_000)
    ap.add_argument("--game", type=Path, default=ROOT / "pokeemerald-expansion")
    ap.add_argument("--jobs", type=int, default=None)
    ap.add_argument("--markdown", type=Path)
    args = ap.parse_args()
    bst, eligible = engine_stats(args.game.resolve())
    seeds = [daily_seed(date(2000, 1, 1) + timedelta(days=i)) for i in range(args.teams)]
    scenarios = [("Gen 3 anterior (386, 21 leg.), 2700", Rules(bst, eligible, 386, LEGENDARIES_GEN3, 2700))]
    scenarios += [(f"Gen 4 (493, 34 leg.), {m}", Rules(bst, eligible, 493, LEGENDARIES_GEN4, m))
                  for m in range(2700, 3001, 50)]
    rows = []
    with Pool(args.jobs) as pool:
        for label, rules in scenarios:
            chunks = [(seeds[i:i + 2000], rules) for i in range(0, len(seeds), 2000)]
            results = [r for chunk in pool.map(_run_chunk, chunks) for r in chunk]
            rows.append((label, measure(results, rules)))
            print(label, {k: round(v, 3) for k, v in rows[-1][1].items()}, flush=True)

    lines = [f"{args.teams} equipos por escenario; semillas diarias consecutivas desde 2000-01-01.", "",
             "| Medida | " + " | ".join(label for label, _ in rows) + " |",
             "|---|" + "---:|" * len(rows)]
    for key, title, fmt in COLUMNS:
        lines.append(f"| {title} | " + " | ".join(fmt.format(m[key]) for _, m in rows) + " |")
    text = "\n".join(lines) + "\n"
    print("\n" + text)
    if args.markdown:
        args.markdown.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
