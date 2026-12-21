# Room: Daily Cintia

Traslado literal de `elhortelanoo/dailycintia` (rama `main`, commit `1d7a32c`) a `rooms/cintia/_legacy/`, sin cambiar código: es el motor propio de esta room hasta que se vaya extrayendo a `engine/` por capas (`docs/ARQUITECTURA.md`).

- `_legacy/` es la raíz del repo antiguo: sus scripts calculan rutas relativas a ella.
- `baseline.json`: la ROM de la release `content-v0.1.6`. Compilar aquí tiene que dar el mismo SHA-256.
- No se han trasladado dos documentos internos de Cintia (siguen en el repo antiguo) y se han quitado de tres textos las líneas que los citaban.

Compilar: `scripts/build.sh --room cintia` (Linux o WSL) o `scripts\build-wsl.ps1 -Room cintia` (Windows).
