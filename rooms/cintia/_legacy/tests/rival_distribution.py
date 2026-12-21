"""Ejercita la elección del día que hace la ROM con un siglo de semillas diarias (FNV-1a): primero si es día de evento
especial (1 de cada DAILYMAX_SPECIAL_ODDS) y, si no lo es, cuál de los 3 equipos de CINTIA.

  python3 tests/rival_distribution.py

Compila overlay/include/dailymax_seed.h con el compilador del sistema (la misma función que lleva el juego).
"""

from collections import Counter
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
import os
import subprocess
import tempfile

TEAMS = 3
SPECIAL_ODDS = 80   # DAILYMAX_SPECIAL_ODDS de overlay/include/dailymax_seed.h (se comprueba más abajo)
# Semillas fáciles de escribir para probar cada equipo: ?seed=N (partida de práctica). Siguen dando el mismo equipo
# que antes de existir el evento (ninguna es día de evento).
SAMPLE_SEEDS = {1: 9, 2: 1, 3: 4}
# Semillas fáciles de escribir que SÍ son día de evento especial (se buscan entre los números pequeños).
SPECIAL_SAMPLE_COUNT = 3


def daily_seed(day):
    seed = 0x811C9DC5
    for byte in f"dailycintia:{day.isoformat()}".encode("ascii"):
        seed = ((seed ^ byte) * 0x01000193) & 0xFFFFFFFF
    return seed or 1


def main():
    first_day = date(2000, 1, 1)
    days = (date(2100, 1, 1) - first_day).days
    seeds = [daily_seed(first_day + timedelta(days=i)) for i in range(days)]
    include = Path(__file__).resolve().parents[1] / "overlay" / "include"
    engine_include = Path(__file__).resolve().parents[4] / "engine" / "overlay" / "include"
    extremes = [0, 1, 2, 3, 4, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF]

    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "rival.c"
        binary = Path(directory) / "rival"
        source.write_text(
            '#include <inttypes.h>\n'
            '#include <stdio.h>\n'
            '#include "dailymax_seed.h"\n'
            'int main(void)\n'
            '{\n'
            '    uint32_t seed;\n'
            '    while (scanf("%" SCNu32, &seed) == 1)\n'
            '    {\n'
            '        // Entre medias se pide otra decisión: no debe influir en el equipo.\n'
            '        uint32_t other = DailyMax_SeedChoice(seed, 2, 3);\n'
            '        uint32_t team = DailyMax_SeedRivalTeam(seed);\n'
            '        printf("%u %u %u %u %u\\n", (unsigned)team, (unsigned)other,\n'
            '               (unsigned)DailyMax_SeedRivalTeam(seed), (unsigned)(DailyMax_MixSeed(seed) % 3),\n'
            '               (unsigned)DailyMax_SeedSpecialDay(seed));\n'
            '    }\n'
            '    return 0;\n'
            '}\n',
            encoding="utf-8",
        )
        subprocess.run(
            [os.environ.get("CC", "cc"), "-std=c99", "-Wall", "-Wextra",
             "-Werror", "-I", str(include), "-I", str(engine_include), str(source), "-o", str(binary)],
            check=True,
        )
        small_seeds = list(range(1, 2000))
        inputs = [*seeds, *reversed(seeds), *extremes, *small_seeds, *SAMPLE_SEEDS.values()]
        output = [tuple(map(int, line.split())) for line in subprocess.run(
            [str(binary)], input="\n".join(map(str, inputs)),
            text=True, capture_output=True, check=True,
        ).stdout.splitlines()]

    assert len(output) == len(inputs)
    assert all(team == again == mixed and 0 <= team < TEAMS for team, _, again, mixed, _ in output), \
        "El equipo no es estable o no es el mezclador % 3"
    special = [bool(row[4]) for row in output[:days]]
    assert [bool(row[4]) for row in output[days:2 * days]] == special[::-1], "El evento depende del orden de llamadas"
    assert all(row[4] in (0, 1) for row in output)

    # Evento especial: 1 de cada SPECIAL_ODDS fechas, repartido sin patrón raro.
    assert f"DAILYMAX_SPECIAL_ODDS  {SPECIAL_ODDS}u" in (include / "dailymax_seed.h").read_text(encoding="utf-8"), \
        "SPECIAL_ODDS de esta prueba no coincide con dailymax_seed.h"
    events = sum(special)
    expected = days / SPECIAL_ODDS
    sigma = (days / SPECIAL_ODDS * (1 - 1 / SPECIAL_ODDS)) ** 0.5
    assert abs(events - expected) <= 4 * sigma, (events, expected)
    print(f"{days} fechas: evento especial {events} días ({events / days:.2%}; esperado {1 / SPECIAL_ODDS:.2%}, 1 de cada {days / events:.1f})")
    gaps = [b - a for a, b in zip([i for i, s in enumerate(special) if s], [i for i, s in enumerate(special) if s][1:])]
    print(f"  días entre eventos: mínimo {min(gaps)}, máximo {max(gaps)}, media {sum(gaps) / len(gaps):.1f}")
    month_events = Counter((first_day + timedelta(days=i)).month for i in range(days) if special[i])
    print("  por mes (ene-dic): " + " ".join(str(month_events[m]) for m in range(1, 13)))

    # El reparto de los 3 equipos en días normales no cambia (sigue siendo el mezclador % 3 de la semilla, sin mirar el
    # evento): se comprueba con el mismo criterio de siempre sobre los días que NO son de evento y, además, que los
    # días de evento tampoco sesgan ningún equipo.
    choices = [row[0] for row in output[:days]]
    assert [row[0] for row in output[days:2 * days]] == choices[::-1], "La elección depende del orden de llamadas"
    normal = [team for team, flag in zip(choices, special) if not flag]
    totals = Counter(normal)
    assert sorted(totals) == list(range(TEAMS))
    for team in range(TEAMS):
        assert abs(totals[team] / len(normal) - 1 / TEAMS) <= 0.01, totals
    print(f"  días normales ({len(normal)}): " + ", ".join(
        f"equipo {t + 1}: {totals[t]} ({totals[t] / len(normal):.2%})" for t in range(TEAMS)))
    all_totals = Counter(choices)
    repeats = sum(a == b for a, b in zip(choices, choices[1:])) / (days - 1)
    assert abs(repeats - 1 / TEAMS) <= 0.015, repeats
    print(f"  la elección de equipo (también en los {events} días de evento, sin usar) sigue siendo la de siempre: "
          + ", ".join(f"{all_totals[t]}" for t in range(TEAMS)) + f"; mismo equipo dos días seguidos {repeats:.2%}")

    # Cada equipo sale a veces varios días seguidos, y tras una racha la probabilidad de seguir no cambia.
    runs = [(team, sum(1 for _ in run)) for team, run in groupby(choices)]
    for team in range(TEAMS):
        lengths = [length for current, length in runs if current == team]
        assert {1, 2, 3, 4}.issubset(lengths), lengths
        completed = [length for current, length in runs[:-1] if current == team]
        for streak in range(1, 4):
            continuation = sum(n > streak for n in completed) / sum(n >= streak for n in completed)
            assert abs(continuation - 1 / TEAMS) <= 0.05, (team, streak, continuation)
        print(f"  equipo {team + 1}: racha máxima {max(lengths)} días")

    # Una segunda decisión por semilla es independiente del equipo: las 9 combinaciones salen por igual.
    pairs = Counter((row[0], row[1]) for row in output[:days])
    assert len(pairs) == TEAMS * TEAMS
    assert all(abs(n / days - 1 / 9) <= 0.008 for n in pairs.values()), pairs
    print(f"  segunda decisión independiente: {min(pairs.values())}-{max(pairs.values())} de {days / 9:.0f} por combinación")
    # ...y el evento también es independiente del equipo: en los días de evento los 3 equipos salen por igual.
    by_team = Counter(team for team, flag in zip(choices, special) if flag)
    assert sorted(by_team) == list(range(TEAMS)) and all(abs(n / events - 1 / TEAMS) <= 0.08 for n in by_team.values()), by_team
    print(f"  evento independiente del equipo: {dict(sorted(by_team.items()))}")

    sample = [row[0] + 1 for row in output[-len(SAMPLE_SEEDS):]]
    assert sample == list(SAMPLE_SEEDS), (sample, SAMPLE_SEEDS)
    assert not any(row[4] for row in output[-len(SAMPLE_SEEDS):]), "una semilla de práctica de equipo es día de evento"
    print("  semillas de práctica: " + ", ".join(f"?seed={s} -> equipo {t}" for t, s in SAMPLE_SEEDS.items()))
    start = 2 * days + len(extremes)
    small = [n for n, row in zip(small_seeds, output[start:start + len(small_seeds)]) if row[4]]
    print(f"  semillas pequeñas que cargan el evento: {small[:SPECIAL_SAMPLE_COUNT]}")


if __name__ == "__main__":
    main()
