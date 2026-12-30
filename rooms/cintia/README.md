# Room: Daily Cintia

Traslado literal de `elhortelanoo/dailycintia` (rama `main`, commit `1d7a32c`) a `rooms/cintia/_legacy/`, sin cambiar código: es el motor propio de esta room hasta que se vaya extrayendo a `engine/` por capas (`docs/ARQUITECTURA.md`).

- `_legacy/` es la raíz del repo antiguo: sus scripts calculan rutas relativas a ella.
- `baseline.json`: la ROM de la release `content-v0.1.6`. Compilar aquí tiene que dar el mismo SHA-256.
- No se han trasladado dos documentos internos de Cintia (siguen en el repo antiguo) y se han quitado de tres textos las líneas que los citaban.
- `locale/en/dailymax_texts.h`: los textos de la ROM inglesa, con los mismos `#define` que `_legacy/overlay/include/dailymax_texts.h`. `locale/en/graphics/`: los rótulos ingleses de la ficha con el diseño de Cintia.

Compilar: `scripts/build.sh --room cintia` (Linux o WSL) o `scripts\build-wsl.ps1 -Room cintia` (Windows). Con `--lang en` (`-Lang en`), la ROM inglesa: se prepara en `_legacy-en/`, una copia de `_legacy/` que genera `scripts/stage-engine.sh` y no se versiona; las pruebas se lanzan desde ahí, con `ROOM_LANG=en` en el entorno.
