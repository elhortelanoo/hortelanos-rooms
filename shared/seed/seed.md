# Semilla del día

Fuente única de cómo se obtiene la semilla de una room. Lo implementan la ROM (C), el lanzador (JavaScript), el ranking (JavaScript) y las herramientas de este repo (`seed.py`, `seed.mjs`). `vectors.json` fija el resultado para todas las fechas de 2026 y 2027 y lo usan las pruebas de todos.

## Semilla del día

Para el prefijo de la room (`seedPrefix` de su `game.manifest.json`) y la fecha local `AAAA-MM-DD`:

1. FNV-1a de 32 bits sobre los caracteres (un byte cada uno, todos ASCII) de `<prefijo>AAAA-MM-DD`: `hash = 0x811c9dc5`; por cada carácter, `hash ^= c; hash = (hash * 0x01000193) mod 2³²`.
2. Si el resultado es 0, la semilla es 1.

## Mezcla

`MixSeed(s)` es el finalizador de 32 bits de MurmurHash3, con aritmética módulo 2³²:

```
s ^= s >> 16;  s *= 0x85ebca6b;  s ^= s >> 13;  s *= 0xc2b2ae35;  s ^= s >> 16;
```

En la ROM es `DailyMax_MixSeed` (`engine/overlay/include/daily_seed.h`, la única copia).

## Modo llorón

La semilla de equipo del modo llorón es `MixSeed(semillaDelDía ^ 0x4C4C4F52)` (`DAILYMAX_LLORON_SEED_SALT`, «LLOR»). En el modo daily es la propia semilla del día.

## Prefijos

| Room | Prefijo |
|---|---|
| `dailysteven` | `dailysteven:` |
| `dailycintia` | `dailycintia:` |
| `dailyred` | `dailyred:` |
| `dailygold` | `dailyoro:` (se conserva el de siempre, para no romper rachas ni ranking) |

## `vectors.json`

`{ start, days, prefixes, seeds, lloron }`: `start` es la primera fecha (2026-01-01), `days` el número de días (730, hasta 2027-12-31), y `seeds[<room>][i]` y `lloron[<room>][i]` son la semilla del día y la del modo llorón de `start + i` días. No guarda ninguna decisión de ninguna room: solo semillas.

Se regenera con `python3 shared/seed/seed.py --write-vectors`. Solo cambia si cambia esta especificación, y entonces cambia también la ROM de todas las rooms y el ranking.

## Quién lo comprueba

- `tests/test_seed.py` (CI de este repo): `seed.py`, `seed.mjs` y el C de `daily_seed.h` dan los vectores.
- El lanzador copia `vectors.json` a sus pruebas (el lanzador es otro repo: aquí solo hay especificación y vectores, nunca código que él importe).
