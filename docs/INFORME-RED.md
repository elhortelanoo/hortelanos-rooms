# Informe: Daily Red en el motor común (bloque 7.10)

28 de diciembre de 2026. Rama `red-motor-comun`, PR #11 en borrador.

**Resultado:** Daily Red compila y se juega sobre el motor común, y es el mismo reto que el actual según los cuatro criterios de la simulación. RED decide como en el Red actual y ya tiene su banco dorado definitivo. No se ha publicado nada ni se ha tocado el lanzador o el ranking. Antes de publicar falta el trabajo del lanzador.

## Qué funciona

| Comprobación | Resultado |
|---|---|
| Compilación desde cero, ROM normal y de pruebas | Bien |
| Validadores de 3.ª gen, nombres, castellano y movimientos de Esmeralda | Los cuatro bien |
| Banco dorado definitivo | 365 fechas × 2 modos desde el 1 de noviembre de 2026, las mismas que Steven y Cintia. Leído entero dos veces de la ROM de pruebas compilada en limpio: idéntico. Las 730 fechas cumplen las reglas y coinciden con la simulación |
| IA de RED | Decide lo mismo que la original en las 1.560 situaciones de la prueba de la CI |
| Objetos y potenciadores de tipo frente a `elhortelanoo/dailyred` | Los mismos y en el mismo orden; los 21 legendarios también |
| Equipo de RED | Idéntico al leído en combate de la ROM 0.2.3: especies, orden, objetos, movimientos, naturalezas, IV, EV y estadísticas |
| Escena | La cima nevada funciona, con el mismo mapa que el Red actual. No ha hecho falta la sala del Campeón |
| Música | En combate suena la de campeón de Rojo Fuego (`mus_rg_vs_champion`) |
| Partida ganada y perdida | Las dos llegan al final y dejan el estado correcto para el lanzador |
| Steven y Cintia | Sus ROM salen byte a byte iguales que en `main` (`6d2d550d…` y `3dc2d8a4…`) |
| Pack de prueba sin variantes | `verify-pack` lo da por válido, con los avisos del apartado «Pack y lanzador» |
| CI | En verde en el commit `340aad5`: Red, Steven y Cintia. Muestra del banco dorado idéntica en cada modo: Red 20/20 fechas, Steven 20/20 y Cintia 22/22. IA de RED: 1.560/1.560. El trabajo de Red tarda ahora 13 minutos |

Dos ajustes para que se comporte como el Red actual:

- **La nieve es solo decorado.** El motor nuevo empezaría el combate con granizo; en Red está desactivado.
- **El menú del equipo no ofrece movimientos de campo** (VUELO, TELETRANSPORTE…), que sacarían al jugador de la cima.

## Simulación: ¿es el mismo reto?

100.000 equipos por columna, con las semillas `dailyred:` de días seguidos desde el 1 de enero de 2000.

| Medida | Red actual, daily (2700) | Red nuevo, daily (2700) | Diferencia | Criterio | ¿Cumple? | Red nuevo, llorón (2800) |
|---|---:|---:|---:|---|---|---:|
| BST medio | 2800.73 | 2800.06 | -0.024 % | ±1 % | sí | 2882.01 |
| Equipos con legendario | 12.547 % | 12.547 % | +0.000 puntos | ±0,5 puntos | sí | 12.545 % |
| Intentos medios | 12.26 | 12.25 | -0.02 | ≤ 40 | sí | 31.36 |
| Agotan los 1000 intentos | 0.0000 % | 0.0000 % | +0.0000 puntos | ≤ 0,1 % | sí | 0.0000 % |

La simulación da las mismas especies que las ROM reales: 730 de 730 equipos del Red nuevo y 10 de 10 del actual.

Lo que compara es la elección de especies. Los movimientos cambian a propósito: antes salían de Rojo Fuego y ahora de Esmeralda. **El equipo de un mismo día no será el mismo** en el Red actual y en el nuevo, porque la numeración es distinta.

## Número interno de las especies

| Especie | Red actual | Red nuevo |
|---|---:|---:|
| Treecko | 277 | 252 |
| Torchic | 280 | 255 |
| Mudkip | 283 | 258 |
| Gardevoir | 394 | 282 |
| Aggron | 384 | 306 |
| Salamence | 397 | 373 |
| Metagross | 400 | 376 |
| Latios | 408 | 381 |
| Kyogre | 404 | 382 |
| Deoxys | 410 | 386 |

Del 1 al 251 coinciden todas. De las 135 de Hoenn solo coincide una (la 360, Wynaut). Las estadísticas base de las 386 son iguales en las dos ROM.

**Consecuencia:** si el historial o el ranking guardan estos números, los días antiguos de Red se leerían con Pokémon equivocados. Hay que distinguirlos por día antes de publicar.

## Qué no está hecho

- **Lanzador:** leer cada día del historial con su versión. Es la tarea previa que ya marca el diseño para 7.10, y queda fuera de este encargo.
- **Prueba dentro del lanzador:** solo se ha probado en mGBA. No hay prueba en navegador ni en móvil.
- **Dificultad real del combate:** la simulación mide los equipos, no cuántas partidas se ganan.

## Decisiones de Javier, ya aplicadas

| Tema | Decisión |
|---|---|
| IA de RED | La del Red actual, sobre la base «Basic Trainer» |
| Sello | Red no lleva: el pack no declara variantes del rival |
| Lanzador mínimo | 3.2.1 |
| Presentación con retratos, «ENTRENADOR RED» y color `#d85a4a` | Se quedan |
| Retrato | El `red.png` publicado hoy, byte a byte y en la misma ruta del pack |
| Excepción `portedFrom` | Se queda. Ahora es más estricta: el retrato tampoco puede cambiar |
| Novedades | Las tres líneas acordadas |

## IA: RED decide como en el Red actual

La lógica de Rojo Fuego está en el motor común como módulo opcional, `engine/hooks/mods/firered_ai.py`: qué ataque usa, cuándo cambia de Pokémon y a quién saca, con sus fallos. Solo la activa Red. En el equipo de RED se mantiene «Basic Trainer» como base, pero en este combate decide el módulo.

### Situaciones iguales

Las dos ROM, la publicada (0.2.3) y la nueva, resuelven las mismas situaciones: mismos equipos, PS, estados, características, clima, historial y números al azar. En cada una se comparan el cambio de Pokémon, el ataque, el sustituto, la puntuación de los cuatro ataques y cuántos números al azar se gastan.

| Tanda | Situaciones | Cambios distintos | Ataques distintos | Sustitutos distintos |
|---|---:|---:|---:|---:|
| Al azar, la mitad con el equipo de RED | 4.000 | 0 | 1 (Deoxys) | 0 |
| Casos fijos | 660 | 0 | 0 | 0 |

Los casos fijos cubren cada motivo de cambio y los que lo impiden, con 24 tiradas de azar cada uno. Los números son los mismos en las dos ROM:

| Caso | Cambia, de 24 |
|---|---:|
| Canto Mortal, último turno / queda uno | 24 / 0 |
| Superguarda, sin ataque eficaz / con él | 24 / 0 |
| Un compañero absorbe el agua, el fuego o la electricidad | 12 en cada uno |
| Cura Natural, dormido / tras recibir un ataque / con poca vida | 19 / 24 / 0 |
| Un compañero es inmune y tiene ataque eficaz | 12 |
| Un compañero resiste y tiene ataque eficaz | 4 |
| Ya tiene un ataque eficaz | 3 |
| Características subidas, atrapado, Arraigo, Sombra Trampa, Trampa Arena, Imán, sin compañeros | 0 en todos |

La elección tras una derrota se prueba con el equipo de RED ante diez rivales distintos y dos casos especiales: sin ataques eficaces y solo con ataques de estado. Siempre sale el mismo Pokémon que en el original.

### Diferencias encontradas

| Diferencia | Causa | Qué he hecho |
|---|---|---|
| Al suponer tu habilidad, sorteaba una segunda que en 3.ª gen no existe (Kangaskhan, Vaporeon) | IA | Corregida |
| Recordaba tu último ataque aunque RED ya hubiera actuado; el original lo olvida, y por eso cambia menos | IA | Corregida |
| Si un Pokémon no podía actuar, seguía contando su ataque anterior | IA | Corregida |
| Elegía sustituto sin saber qué ataque había derrotado al anterior | IA | Corregida |
| Deoxys tiene la forma Ataque en Rojo Fuego y la Normal en el motor nuevo, con otras estadísticas | Datos del motor | Sin tocar |
| Garra Rápida: el original sabe si se activará ese turno. El motor nuevo lo sortea más tarde, así que la IA usa su propia tirada, con la misma probabilidad | Mecánica del motor | Sin tocar |
| El sustituto sale al acabar el turno; en Rojo Fuego, justo tras la derrota | Mecánica del motor | Sin tocar |

No se han copiado el efecto de las medallas ni la Baya Enigma: en Daily Red no existen.

### 200 combates automáticos por versión

El jugador automático pulsa botones al azar. Los equipos no son los mismos en las dos ROM, porque cambian la numeración y los movimientos, así que aquí se comparan frecuencias.

| | Red actual | Red nuevo |
|---|---:|---:|
| Turnos | 3.251 | 3.602 |
| Cambios voluntarios de RED | 29 | 26 |
| Combates con algún cambio voluntario | 29 | 25 |
| Cambios forzados por el jugador (Rugido, Remolino) | 12 | 21 |
| Sustitutos tras una derrota | 267 | 297 |

| Sustituto elegido | Pikachu | Espeon | Snorlax | Venusaur | Charizard | Blastoise |
|---|---:|---:|---:|---:|---:|---:|
| Red actual | 3 | 68 | 63 | 49 | 47 | 37 |
| Red nuevo | 4 | 75 | 74 | 44 | 48 | 52 |

Esto mide el comportamiento, no la dificultad.


## Pack y lanzador

**Un pack sin variantes vale.** El esquema permite omitir el bloque `rival`, aunque no admite una lista vacía, así que el generador lo omite. Con el pack real de Red, el código de la rama web del lanzador no busca variantes, no pinta sello, no da avisos y no cuenta a Red en el logro de variantes.

`verify-pack` acepta el pack, pero hoy **no se podría publicar** por dos cosas que se cambian en el lanzador:

1. La web declara la versión 3.2.0 y el pack pide la 3.2.1.
2. El catálogo todavía dice que Daily Red usa el protocolo antiguo (`dailyred-conf-v2+status-v1`).

Para poder empaquetar y verificar una room recién portada he cambiado dos herramientas:

- `verify-pack.mjs` aplica la excepción `portedFrom` y convierte el punto 2 en aviso.
- `package.sh` usa los nombres conocidos de Steven si el lanzador aún no tiene los del juego. La base es la misma, y el extractor falla si no coinciden con la ROM.

**Steven y Cintia:** `verify-pack` ya acepta que `engine.rooms`, el commit con el que se hace el pack, cambie entre versiones. El resto de campos sigue protegido. La CI lo prueba con los packs publicados de las dos, campo a campo.

## Cómo probar la ROM

En `build/red/` de tu carpeta `hortelanos-rooms`, con el día 28 de diciembre ya puesto. **La buena es la IA original:**

- `red-2026-12-28-daily-ia-original.gba`
- `red-2026-12-28-lloron-ia-original.gba`

Siguen ahí las cuatro anteriores (`-ia-basica` y `-ia-avanzada`) para comparar, con los mismos equipos.

Sube las escaleras, habla con RED y juega. Al terminar, la pantalla se queda en negro: es lo normal, ahí el lanzador cierra la partida.

Para otro día: `python rooms/red/tools/rom_de_un_dia.py build/red/rom.gba 2026-12-31 daily` (o `lloron`).

Para compilarla de nuevo, en WSL: `scripts/build.sh --room red --clean`. La CI también deja la ROM sin fecha como artefacto `rom-red`.

Para repetir las comprobaciones, en WSL:

```sh
python3 rooms/red/tools/simular.py dailyred.gba.gz build/red/rom.gba        # la del Red actual y la nueva
scripts/build.sh --room red --debug
cd rooms/red/_legacy
python3 tests/teams/test_banco.py ../../../build/red/rom-debug.gba ../../../build/red/rom-debug.elf          # muestra; con --full, entero
python3 tests/ai/test_ia.py ../../../build/red/rom-debug.gba ../../../build/red/rom-debug.elf --expansion pokeemerald-expansion
```

## Anexo: inventario de Daily Gold (solo lectura)

`elhortelanoo/dailygold` 0.1.18, commit `7914bf0`. Parte del mismo código que Red, sobre Rojo Fuego.

| | Gold | Frente a Red |
|---|---|---|
| Semilla | `dailyoro:` | Propia |
| Protocolo | `dailyred-conf-v2+status-v1` | Igual |
| Suelo de BST | 2850, sin modo llorón | Red: 2700 |
| Legendarios, IV y objetos | Las mismas reglas | Igual |
| Movimientos | Nivel, MT/MO, **tutores y movimientos huevo**; Comesueños solo por nivel | Amplía el generador |
| Escena | Sala de Lorelei (el README dice «sala del Campeón») | Interior |
| Rival | GOLD: Gyarados variocolor, Ampharos, Heracross, Umbreon, Ho-Oh, Typhlosion (BST 3289) | Red: 2954 |

Lo que hará falta en 7.11:

- **Generador:** tutores, los tres tutores de los iniciales de Kanto y movimientos huevo, como opción de la room. Decidido: tutores de Rojo Fuego/Verde Hoja y movimientos huevo.
- **Rival:** naturalezas escritas a mano y un Typhlosion con Absorbe Fuego, que no es su habilidad normal. El README de Gold dice que las naturalezas no se pueden configurar, pero el código sí las fija.
- **IA:** Gold retoca bastante la de Rojo Fuego (unas 470 líneas) y tiene pruebas propias en `tests/gold-ai.mjs` y `tests/eruption.mjs`. La base de Rojo Fuego ya está en el motor común (`firered_ai.py`); faltan esos retoques y comprobar sus casos.
- **Suelo del modo llorón:** 2900, ya decidido.
- **Numeración de Hoenn:** el mismo problema que en Red.
