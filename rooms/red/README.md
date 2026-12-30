# Room: Daily Red

Daily Red sobre el motor común (bloque 7.10). Antes era una ROM de Rojo Fuego (`elhortelanoo/dailyred`, 0.2.3).

- `room.json`: reglas del generador y datos del pack. `room.env`: generación, validadores y archivos compartidos.
- `overlay/`: lo propio de Red, con la misma forma que el árbol del juego: textos (`include/dailymax_texts.h`), equipo de RED (`data/dailymax_rivals.party`) y cima nevada (`data/maps`, `data/layouts`).
- `locale/en/dailymax_texts.h`: los textos de la ROM inglesa, con los mismos `#define` que `overlay/include/dailymax_texts.h`.
- `hooks.py`: ganchos propios; los comunes están en `engine/hooks/`.
- `checks.json`: rival, nombres y clase que exigen los validadores.
- `tests/teams/test_banco.py` y `tests/golden/`: banco dorado (365 fechas x 2 modos), con el mismo programa que Steven y Cintia.
- `tests/ai/`: la IA de RED decide lo mismo que en Daily Red 0.2.3, situación a situación. La IA está en `engine/hooks/mods/firered_ai.py`.
- `tools/simular.py`: comparación de los equipos con los del Red de Rojo Fuego.
- `_legacy/` no se versiona: lo genera `scripts/stage-engine.sh`. No editar ahí.

Compilar: `scripts/build.sh --room red` (Linux o WSL); con `--debug`, la ROM de pruebas; con `--lang en`, la inglesa. Las pruebas valen para las dos.
Informe del porte: `docs/INFORME-RED.md`.
