# Notas para agentes

## Leer primero

1. [`README.md`](README.md) — funcionamiento, equipos, pruebas y publicación
2. [`docs/pending.md`](docs/pending.md) — estado y pendientes

**Producto:** Daily Cintia (`dailycintia:`). **Símbolos C / ROM / carpeta:** siguen `dailymaximo` / `DAILYMAX-*`.

## Novedades y publicación (a mano)

Un push a main NO publica nada. El pack se publica solo lanzando a mano el workflow «Release content pack»
(o con una etiqueta `content-v*` puesta a propósito); crea un BORRADOR que se publica a mano.
Antes de lanzarlo, rellenar `content/NOVEDADES.md` (solo líneas `- …`, máx. 8, lo que el jugador note, en castellano).
Sin bullets, el workflow falla a propósito. Después se vacía con una PR normal (`scripts/clear-novedades.sh`).

## Compilar

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1
# o: scripts/get-expansion.sh && scripts/build.sh / bash scripts/_docker_build.sh
```

→ `web/game/dailymaximo.gba.gz`. Base: HoL + overlay (`scripts/apply-dailymaximo.sh`).

La release se crea como borrador en `dailycintia` y en `dailycintia-content` (secreto `CONTENT_REPO_TOKEN`, ver `docs/publicacion.md`).
