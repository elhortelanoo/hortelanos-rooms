# Informe: Daily Red en el motor común (bloque 7.10)

28 de diciembre de 2026. Rama `red-motor-comun`, PR #11 en borrador.

**Resultado:** Daily Red compila y se juega sobre el motor común, y es el mismo reto que el actual según los cuatro criterios de la simulación. No se ha publicado nada ni se ha tocado el lanzador, el ranking ni el banco dorado. Tus respuestas del 28 de diciembre ya están aplicadas. Antes de publicar falta el trabajo del lanzador y el banco definitivo.

## Qué funciona

| Comprobación | Resultado |
|---|---|
| Compilación desde cero, ROM normal y de pruebas | Bien |
| Validadores de 3.ª gen, nombres, castellano y movimientos de Esmeralda | Los cuatro bien |
| 20 fechas por modo (1–20 nov 2026), leídas dos veces de la ROM | Iguales. En una fecha por modo, la partida real da el mismo equipo que la lectura en lote |
| Objetos y potenciadores de tipo frente a `elhortelanoo/dailyred` | Los mismos y en el mismo orden; los 21 legendarios también |
| Equipo de RED | Idéntico al leído en combate de la ROM 0.2.3: especies, orden, objetos, movimientos, naturalezas, IV, EV y estadísticas |
| Escena | La cima nevada funciona, con el mismo mapa que el Red actual. No ha hecho falta la sala del Campeón |
| Música | En combate suena la de campeón de Rojo Fuego (`mus_rg_vs_champion`) |
| Partida ganada y perdida | Las dos llegan al final y dejan el estado correcto para el lanzador |
| Steven y Cintia | Sus ROM salen byte a byte iguales que en `main` (`6d2d550d…` y `3dc2d8a4…`) |
| Pack de prueba sin variantes | `verify-pack` lo da por válido, con los avisos del apartado «Pack y lanzador» |
| CI | En verde en el commit `8f86698`: Red, Steven y Cintia. Muestra del banco dorado idéntica: Steven 20/20 y Cintia 22/22 fechas en cada modo. El trabajo de Red tarda 32 minutos; convendría repartirlo |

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

La simulación da las mismas especies que las ROM reales: 40 de 40 equipos del Red nuevo y 10 de 10 del actual.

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
- **Banco dorado definitivo de Red:** a la espera de que lo pidas.
- **Prueba dentro del lanzador:** solo se ha probado en mGBA. No hay prueba en navegador ni en móvil.
- **Dificultad real del combate:** la simulación mide los equipos, no cuántas partidas se ganan.

## Decisiones de Javier, ya aplicadas

| Tema | Decisión |
|---|---|
| IA de RED | «Basic Trainer», las mismas tres reglas que en el Red actual |
| Sello | Red no lleva: el pack no declara variantes del rival |
| Lanzador mínimo | 3.2.1 |
| Presentación con retratos, «ENTRENADOR RED» y color `#d85a4a` | Se quedan |
| Retrato | El `red.png` publicado hoy, byte a byte y en la misma ruta del pack |
| Excepción `portedFrom` | Se queda. Ahora es más estricta: el retrato tampoco puede cambiar |
| Novedades | Las tres líneas acordadas |

## IA: qué cambia frente al Red actual

**La básica es la que más se parece al original, pero no es idéntica.** En los dos motores los cambios de Pokémon van aparte de las tres reglas de la IA, así que he leído el código y además he hecho jugar a un jugador automático que pulsa botones al azar, con las mismas semillas en las tres ROM.

| | Red actual | IA básica | IA avanzada |
|---|---:|---:|---:|
| Combates | 24 | 23 | 20 |
| Turnos | 407 | 406 | 388 |
| Cambios voluntarios de RED | 4 | 0 | 42 |
| Cambios por combate | 0,17 | 0 | 2,1 |
| Pokémon de RED derrotados por combate | 1,29 | 1,61 | 1,40 |

Son pocos combates y el jugador es malo. Sirve para ver cuánto cambia RED de Pokémon, no para medir la dificultad.

| Situación | Red actual | IA básica nueva |
|---|---|---|
| Un compañero resiste tu último ataque y tiene un golpe supereficaz | Puede cambiar, si el que está en combate no tiene uno | **No cambia nunca** |
| Ninguno de sus movimientos te afecta | Sin regla propia | **Cambia siempre que puede** |
| Canto Mortal en el último turno | Cambia | Cambia |
| Superguarda y no tiene golpe supereficaz | Suele cambiar | Cambia |
| Sustituto cuando le derrotas a uno | Uno con golpe supereficaz, pero por un fallo del juego original prefiere al **más débil** a tus tipos | Uno con golpe supereficaz que **resista** tus tipos |

Lo que se puede notar: RED ya no hace ese cambio defensivo ocasional, más o menos uno cada seis combates en la prueba, y elige mejor al sustituto. No he añadido código para imitar el original. La regla del cambio defensivo se podría recuperar solo para RED, si la echas en falta al jugar.


## Pack y lanzador

**Un pack sin variantes vale.** El esquema permite omitir el bloque `rival`, aunque no admite una lista vacía, así que el generador lo omite. Con el pack real de Red, el código de la rama web del lanzador no busca variantes, no pinta sello, no da avisos y no cuenta a Red en el logro de variantes.

`verify-pack` acepta el pack, pero hoy **no se podría publicar** por dos cosas que se cambian en el lanzador:

1. La web declara la versión 3.2.0 y el pack pide la 3.2.1.
2. El catálogo todavía dice que Daily Red usa el protocolo antiguo (`dailyred-conf-v2+status-v1`).

Para poder empaquetar y verificar una room recién portada he cambiado dos herramientas:

- `verify-pack.mjs` aplica la excepción `portedFrom` y convierte el punto 2 en aviso.
- `package.sh` usa los nombres conocidos de Steven si el lanzador aún no tiene los del juego. La base es la misma, y el extractor falla si no coinciden con la ROM.

**Aparte de Red:** `verify-pack` rechazaría también el próximo pack de Steven o de Cintia. Compara `engine.rooms`, el commit con el que se hizo el pack, que cambia en cada versión. Ya pasa en `main`; no lo he tocado.

## Cómo probar la ROM

En `build/red/` de tu carpeta `hortelanos-rooms` hay cuatro ROM para abrir en mGBA, con el día 28 de diciembre ya puesto. Los equipos son los mismos con las dos IA:

| Modo | IA básica (la elegida) | IA avanzada (solo para comparar) |
|---|---|---|
| Daily | `red-2026-12-28-daily-ia-basica.gba` | `red-2026-12-28-daily-ia-avanzada.gba` |
| Llorón | `red-2026-12-28-lloron-ia-basica.gba` | `red-2026-12-28-lloron-ia-avanzada.gba` |

La IA avanzada solo existe en esas ROM locales; no está en el repositorio.

Sube las escaleras, habla con RED y juega. Al terminar, la pantalla se queda en negro: es lo normal, ahí el lanzador cierra la partida.

Para otro día: `python rooms/red/tools/rom_de_un_dia.py build/red/rom.gba 2026-12-31 daily` (o `lloron`).

Para compilarla de nuevo, en WSL: `scripts/build.sh --room red --clean`. La CI también deja la ROM sin fecha como artefacto `rom-red`.

Para repetir las comprobaciones, en WSL:

```sh
python3 rooms/red/tools/simular.py dailyred.gba.gz build/red/rom.gba        # la del Red actual y la nueva
scripts/build.sh --room red --debug
python3 rooms/red/_legacy/tests/teams/test_fechas.py build/red/rom-debug.gba build/red/rom-debug.elf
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
- **IA:** Gold retoca bastante la de Rojo Fuego (unas 470 líneas) y tiene pruebas propias en `tests/gold-ai.mjs` y `tests/eruption.mjs`. En el motor nuevo la IA es otra: hay que comprobar esos casos, no copiar el código.
- **Suelo del modo llorón:** 2900, ya decidido.
- **Numeración de Hoenn:** el mismo problema que en Red.
