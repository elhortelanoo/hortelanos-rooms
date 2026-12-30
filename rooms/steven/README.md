# Room: Daily Steven

Traslado literal de `unaisdev/dailysteven` (rama `main`, commit `082ed4e`) a `rooms/steven/_legacy/`, sin cambiar código: es el motor propio de esta room hasta que se vaya extrayendo a `engine/` por capas (`docs/ARQUITECTURA.md`).

- `_legacy/` es la raíz del repo antiguo: sus scripts calculan rutas relativas a ella.
- `baseline.json`: la ROM de la release `content-v0.1.13`. Compilar aquí tiene que dar el mismo SHA-256.
- Se ha omitido solo `.github/` (sus workflows pasan a la CI de este repo).
- `locale/en/dailymax_texts.h`: los textos de la ROM inglesa, con los mismos `#define` que `_legacy/overlay/include/dailymax_texts.h`.

Compilar: `scripts/build.sh --room steven` (Linux o WSL) o `scripts\build-wsl.ps1 -Room steven` (Windows). Con `--lang en` (`-Lang en`), la ROM inglesa: se prepara en `_legacy-en/`, una copia de `_legacy/` que genera `scripts/stage-engine.sh` y no se versiona; las pruebas se lanzan desde ahí, con `ROOM_LANG=en` en el entorno.
