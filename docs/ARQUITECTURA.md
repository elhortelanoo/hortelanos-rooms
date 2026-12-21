# Arquitectura de hortelanos-rooms

```
engine/        motor común: base.lock, daily_seed.h, daily_core.{h,c}, daily_team.{h,c} (generador de equipos), hooks/ (ganchos), validators/, patches/ (Hall of Legends), locale/es/ y overlay/graphics/ comunes; el resto llega por capas
rooms/<id>/    una carpeta por room; hoy cintia y steven, con su motor propio en _legacy/, sus ganchos en hooks.py y sus reglas en room.json
shared/seed/   especificación, implementaciones de referencia y vectores de la semilla
tests/         banco dorado y pruebas comunes (llegan al extraer el motor)
scripts/       build.sh, build-wsl.ps1, gen-room-config.py (reglas y manifiesto v2), package.sh y verify-pack.sh (docs/PUBLICAR.md)
templates/     plantilla de room nueva
docs/          este documento, PUBLICAR.md, PROTOCOL.md y pack-v2.schema.json (copias del lanzador)
.github/       ci.yml (matriz de rooms), golden-full.yml y release-room.yml (a mano)
```

## Estado: traslado literal («paso A»)

Cada room se copia tal cual a `rooms/<id>/_legacy/`, que es la raíz de su repo antiguo (sus scripts calculan rutas relativas a ella), y se compila con `scripts/build.sh --room <id>`. La comprobación más fuerte es que **la ROM sale con el mismo SHA-256 que la release de origen** (`rooms/<id>/baseline.json`): si coincide, el sistema de compilación está bien trasladado.

Si el SHA no coincidiera, se compara `build/<id>/BUILD-INFO.txt` y el compilador con los de la release. Si la diferencia fuera solo de rutas de compilación metidas en la ROM, el criterio de reserva es el banco dorado **completo** idéntico (365 fechas × 2 modos): `golden-full.yml`.

Más adelante el motor se saca por capas (una PR por capa; el banco dorado por muestra en verde en todas las rooms y, en el generador, el banco completo). Desde esa fase el SHA de la ROM cambia con cada capa y `baseline.json` deja de aplicar.

## Ganchos (capa B.4)

`patch-dailymaximo-hooks.py` de cada room se parte en:

```
engine/hooks/common.py        lo que Cintia y Steven aplicaban igual (arranque, menús, textos, fuentes...) y las utilidades
engine/hooks/gen3.py, gen4.py reglas, valores de config y ficha por generación (GEN_LATEST, Feint, cuatro líneas...)
engine/hooks/mods/            módulos opcionales: ai_spikes, ai_burn_score, ai_predicted_switchin, gen4_abilities,
                              gen4_kings_rock, summary_screen_gen4, resist_berry_popup (cada room elige los suyos)
rooms/<id>/hooks.py           solo lo propio de la room (Cintia: equipos de la rival por semilla y lo demás propio de su room;
                              Steven: rivales, compañeros y textos de dobles) y la lista ordenada de lo que aplica
```

`scripts/stage-engine.sh` copia `engine/hooks/` a `_legacy/scripts/hooks/` y `rooms/<id>/hooks.py` a
`_legacy/scripts/patch-dailymaximo-hooks.py` (ninguno se versiona dentro de `_legacy`), así `apply-dailymaximo.sh` no
cambia. Cada función de `common.py` recibe un `Ctx` (árbol del juego, raíz de la room y nombre para los comentarios del C).

La capa no cambia ningún byte del árbol del juego: el árbol parcheado con los ganchos viejos y con los nuevos sale
idéntico (`diff -r`) en las dos rooms, y volver a aplicar los ganchos no cambia nada. Por eso la ROM es la misma que la
de la capa B.3.

## Generador de equipos (capa B.6)

`engine/overlay/src/daily_team.c` es el generador del equipo del jugador de todas las rooms (era `dailymaximo_team.c`,
casi idéntico en Cintia y Steven). Lo que cambia de una room a otra entra por tres sitios:

```
rooms/<id>/room.json              reglas (bloque "team"): especies, movimientos, legendarios, objetos, potenciadores...
scripts/gen-room-config.py        room.json -> _legacy/overlay/src/daily_rules.c (gDailyRules); lo llama stage-engine.sh
rooms/<id>/_legacy/overlay/src/dailymaximo_team.c   datos de aprendizaje de la room (Platino / Esmeralda):
                                  DailyRoom_GetLearnableMoves
```

`ClassifyAttack` decide por generación (`"attacks": "type"` en 3.ª gen, `"category"` desde la 4.ª) qué movimiento usa el
Ataque o el At. Esp., cuál admite potenciador de tipo y cuál cuenta para la garantía del modo llorón.

**El orden de `legendaries` y `battleItems` en `room.json` es el de siempre y no se toca**: decide qué sale con cada
número aleatorio, así que cambiarlo cambia los equipos de todos los días y el banco dorado.

## Reglas
- Ningún push a `main` publica nada. Las releases se crean a mano, con etiqueta `<id>-v<versión>`.
- Solo la CI compila las ROMs que se publican: WSL sirve para trabajar, porque los SHA pueden diferir según el compilador.
- El banco dorado nunca se regenera para que una prueba pase.
