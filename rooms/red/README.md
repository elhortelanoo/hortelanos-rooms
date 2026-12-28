# Room: Daily Red

Daily Red sobre el motor común (bloque 7.10). Antes era una ROM de Rojo Fuego (`elhortelanoo/dailyred`, 0.2.3).

- `room.json`: reglas del generador y datos del pack. `room.env`: generación, validadores y archivos compartidos.
- `overlay/`: lo propio de Red, con la misma forma que el árbol del juego: textos (`include/dailymax_texts.h`), equipo de RED (`data/dailymax_rivals.party`) y cima nevada (`data/maps`, `data/layouts`).
- `hooks.py`: ganchos propios; los comunes están en `engine/hooks/`.
- `checks.json`: rival, nombres y clase que exigen los validadores.
- `tests/teams/test_fechas.py` y `tools/simular.py`: reproducibilidad y comparación con el Red de Rojo Fuego.
- `_legacy/` no se versiona: lo genera `scripts/stage-engine.sh`. No editar ahí.

Compilar: `scripts/build.sh --room red` (Linux o WSL); con `--debug`, la ROM de pruebas.
Informe del porte: `docs/INFORME-RED.md`.
