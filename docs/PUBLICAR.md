# Publicar el pack de una room

1. Escribir las novedades en `rooms/<id>/_legacy/content/NOVEDADES.md` (en Red y Gold, `rooms/<id>/content/NOVEDADES.md`; una PR normal). Son para jugadores; si está vacío, el workflow falla.
2. Lanzar a mano **Release de una room (borrador)** (`release-room.yml`) desde `main`, con `room` y `version`. Con **ensayo** marcado hace todo menos crear el borrador, y deja el pack como artefacto de la ejecución.
3. Sale un **borrador** marcado como **pre-release**, con etiqueta `<pack>-v<versión>`, `<pack>-content.zip` y `SHA256SUMS`.
4. Publicar es cosa de una persona. Publicado como pre-release, ningún lanzador lo instala; la marca se quita cuando está probado.
5. Vaciar las novedades en una PR.

Ningún push publica nada.

## Qué lleva el zip

`game.manifest.json` (v2, generado desde `room.json`), `rom/dailymaximo.gba.gz`, `archive/symbols.json` (con `gBattleResults`), `archive/names-es.json` (sacado de esa ROM), `assets/maximo.png` y `licenses.txt`.

Una room con inglés (`rooms/<id>/locale/en/`; hoy, Gold) lleva además `rom/dailymaximo-en.gba.gz` y `archive/symbols-en.json`, declarados en `locales.en`. `rom.path`, `archive.symbols` y `names-es.json` son siempre los españoles.

El contrato es el del lanzador (`docs/PACK-V2.md` de `hortelanos-daily`); `docs/pack-v2.schema.json` es su copia y la CI comprueba que no se separen.

## A mano, para probar

Con la room ya compilada (`scripts/build.sh --room <id>`), en Linux o WSL y con `node`:

```
scripts/package.sh --room cintia --version 0.1.7      # Gold necesita antes también scripts/build.sh --room gold --lang en
scripts/verify-pack.sh dist/dailycintia 0.1.7
```

## Antes de que llegue a los jugadores

- El lanzador de la web tiene que declarar la versión de `compat.minLauncherVersion` (3.2.0). Hasta entonces `verify-pack.sh` avisa y `publish-pack` rechaza el pack.
- El catálogo del lanzador tiene que apuntar a este repo (`catalog/catalog-v2.preview.json`, sin activar).
