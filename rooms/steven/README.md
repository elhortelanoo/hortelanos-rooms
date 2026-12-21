# Room: Daily Steven

Traslado literal de `unaisdev/dailysteven` (rama `main`, commit `082ed4e`) a `rooms/steven/_legacy/`, sin cambiar código: es el motor propio de esta room hasta que se vaya extrayendo a `engine/` por capas (`docs/ARQUITECTURA.md`).

- `_legacy/` es la raíz del repo antiguo: sus scripts calculan rutas relativas a ella.
- `baseline.json`: la ROM de la release `content-v0.1.13`. Compilar aquí tiene que dar el mismo SHA-256.
- Se ha omitido solo `.github/` (sus workflows pasan a la CI de este repo).

Compilar: `scripts/build.sh --room steven` (Linux o WSL) o `scripts\build-wsl.ps1 -Room steven` (Windows).
