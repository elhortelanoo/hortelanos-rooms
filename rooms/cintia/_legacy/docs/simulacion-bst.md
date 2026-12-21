# Mínimo de estadísticas base con las 493 especies

Reglas medidas (sin cambios): mínimo 2700, 1 equipo de cada 8 con legendario (si sale, se queda y se vuelven a sortear los otros cinco), hasta 1000 intentos y, si no se llega, el mejor.

Reproducir: `PATH=.toolchain/arm-none-eabi/bin:$PATH python3 tools/simulate_bst.py --teams 100000` (necesita la ROM compilada: usa sus estadísticas base, que coinciden con Platino en las 493 especies).

## Resultados

100000 equipos por escenario; semillas diarias consecutivas desde 2000-01-01.

| Medida | Gen 3 anterior (386, 21 leg.), 2700 | Gen 4 (493, 34 leg.), 2700 | Gen 4 (493, 34 leg.), 2750 | Gen 4 (493, 34 leg.), 2800 | Gen 4 (493, 34 leg.), 2850 | Gen 4 (493, 34 leg.), 2900 | Gen 4 (493, 34 leg.), 2950 | Gen 4 (493, 34 leg.), 3000 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Aprueba a la 1.ª | 10.27 % | 13.19 % | 9.17 % | 6.24 % | 4.06 % | 2.52 % | 1.47 % | 0.79 % |
| Intentos medios | 12.19 | 9.15 | 13.67 | 21.54 | 36.15 | 64.51 | 123.84 | 252.79 |
| Agota 1000 | 0.000 % | 0.000 % | 0.000 % | 0.000 % | 0.000 % | 0.000 % | 0.065 % | 2.930 % |
| Suma media | 2800.1 | 2807.5 | 2846.7 | 2887.3 | 2928.6 | 2970.9 | 3013.4 | 3054.9 |
| p10 | 2711 | 2714 | 2761 | 2810 | 2859 | 2908 | 2956 | 3004 |
| p50 | 2778 | 2785 | 2825 | 2867 | 2910 | 2954 | 2998 | 3040 |
| p90 | 2920 | 2935 | 2964 | 2994 | 3025 | 3059 | 3094 | 3128 |
| Equipos con base < 300 | 16.91 % | 17.91 % | 13.34 % | 9.61 % | 6.51 % | 4.17 % | 2.59 % | 1.57 % |
| Huecos de 4.ª | 0.00 % | 24.18 % | 24.65 % | 25.15 % | 25.61 % | 26.12 % | 26.66 % | 27.06 % |
| Equipos con legendario | 12.49 % | 12.49 % | 12.49 % | 12.49 % | 12.49 % | 12.49 % | 12.49 % | 12.49 % |
| Huecos legendarios | 2.08 % | 2.08 % | 2.08 % | 2.08 % | 2.08 % | 2.08 % | 2.08 % | 2.08 % |

## Réplica contrastada con el juego

Especies y orden idénticos en todas las semillas comparadas:

- 3000 semillas del generador actual (mínimo 2700), dentro de `tests/teams/verify_teams.py`.
- 1000 semillas del generador anterior (386 especies, 21 legendarios, 2700).
- 1000 semillas de una variante temporal con mínimo 3000, 33 de ellas con los 1000 intentos agotados.

## Recomendación

Mantener 2700. Con Gen 4 y 2700 el p10 queda en 2714 (Gen 3: 2711) y los equipos con algún Pokémon de base menor de 300 en 17,91 % (Gen 3: 16,91 %). Con 2750 los dos se alejan más: p10 2761 y 13,34 %.
