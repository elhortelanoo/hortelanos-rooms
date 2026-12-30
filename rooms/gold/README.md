# Room: Daily Gold

Daily Gold sobre el motor común (bloque 7.11). Antes era una ROM de Rojo Fuego (`elhortelanoo/dailygold`, 0.1.18).

- `room.json`: reglas del generador y datos del pack. `room.env`: generación, validadores y archivos compartidos.
- `overlay/`: lo propio de Gold, con la misma forma que el árbol del juego: textos (`include/dailymax_texts.h`), equipo de GOLD (`data/dailymax_rivals.party`), sala de Lorelei (`data/maps`), movimientos que se pueden aprender (`src/dailymaximo_team.c`) y retoques de la IA (`include/gold_ai.h`).
- `locale/en/dailymax_texts.h`: los textos de la ROM inglesa, con los mismos `#define` que `overlay/include/dailymax_texts.h`.
- `hooks.py`: ganchos propios; los comunes están en `engine/hooks/`. La IA parte de `engine/hooks/mods/firered_ai.py`.
- `checks.json`: rival, nombres y clase que exigen los validadores.
- `tests/teams/test_banco.py` y `tests/golden/`: banco dorado (365 fechas x 2 modos), con el mismo programa que Steven y Cintia.
- `tests/ai/`: la IA de GOLD decide lo mismo que en Daily Gold 0.1.18, situación a situación.
- `tools/simular.py`: comparación de los equipos con los del Gold de Rojo Fuego.
- `tools/frlg_extra.py`: genera `overlay/include/dailygold_frlg_moves.h` (tutores y movimientos huevo de Rojo Fuego); con `--check`, lo comprueba.
- `_legacy/` no se versiona: lo genera `scripts/stage-engine.sh`. No editar ahí.

Compilar: `scripts/build.sh --room gold` (Linux o WSL); con `--debug`, la ROM de pruebas; con `--lang en`, la inglesa (el resto del texto es el original de la expansion). Las pruebas valen para las dos: el equipo, la IA y el banco dorado son los mismos. `JOBS=3` limita los procesos.
Informe del porte: `docs/INFORME-GOLD.md`.
