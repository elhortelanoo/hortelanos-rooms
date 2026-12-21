# Estado y pendientes — Daily Cintia

**Última actualización:** 20/12/2026. (Reescrito el 07/12/2026 tras heredar el repo de Daily Steven; los documentos de Steven
—gap analysis, spec DOCX, informes de fase, veredicto— se eliminaron y siguen en el historial de git, commit `ef25e6d` y anteriores.)

## Dónde estamos
- Producto: **Daily Cintia** (`dailycintia:`), combate individual contra CINTIA en la sala de Agatha, con mecánicas de **4.ª generación** y 493 especies. Símbolos C, ROM y carpetas siguen `dailymaximo` / `DAILYMAX-*`.
- Publicado: pack `content-v0.1.6` (la última release, con el modo llorón). Los jugadores lo descargan de `elhortelanoo/dailycintia-content`.
- Hecho: tres equipos rivales por semilla, IA ampliada, textos y portada, dos modos (daily y llorón), menú de equipo sin OBJETO en la partida diaria, licencias y workflow de release.
- Pruebas: validadores al compilar, suites `Gen3` y `Gen4` de la expansion, `tests/teams/` (`verify_teams.py`, `test_modo_lloron.py`) y el **banco dorado** de equipos (`tests/golden/`, `tests/teams/test_golden.py`), que debe salir idéntico en cualquier cambio que no pretenda cambiar equipos.

## Pendiente conocido
- Vaciar `content/NOVEDADES.md` con una PR normal (`scripts/clear-novedades.sh`) ahora que la 0.1.6 está publicada.
- Ranking de CINTIA (pendiente según el README).
- Reinicio A+B+Inicio+Selección desactivado en partida diaria (limitación documentada).
- Antes del primer uso de la publicación en un solo paso: crear el secreto `CONTENT_REPO_TOKEN` (pasos en `docs/publicacion.md`).
- El banco dorado solo se regenera (`test_golden.py --regenerar`) cuando un cambio de equipos es intencionado; ese cambio debe ir en su propia PR y explicado.

## Reglas rápidas
1. Las semillas `900001`–`900004` son de la ROM `-Debug`.
2. Equipos rivales solo en `overlay/data/dailymax_rivals.party`.
3. Antes de publicar: `content/NOVEDADES.md`. Un push a main no publica nada.
4. Compilar: `powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1`; servir con `node scripts/serve.mjs`.
5. Validadores: `python3 tests/rival_distribution.py`, `bash scripts/run-gen3-tests.sh Gen3`, `bash scripts/run-gen3-tests.sh Gen4`, `bash scripts/verify-content.sh`.
6. Solo UNA instancia de mGBA con servidor GDB a la vez (`tests/teams/rom_dump.py` usa el puerto 2345); si no, `ConnectionResetError`.
