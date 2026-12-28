# Informe: Daily Gold en el motor común (bloque 7.11)

28 de diciembre de 2026. Rama `gold-motor-comun`, PR en borrador. Parte de la rama de Daily Red (PR #11).

**Resultado:** Daily Gold compila y se juega sobre el motor común, y GOLD decide como en el Gold actual. En el motor solo hay un punto de extensión nuevo; las ROM de Red, Steven y Cintia no cambian ni un byte. No se ha publicado nada.

Antes de publicar falta lo mismo que en Red: subir el lanzador a la 3.2.1 y cambiar en él el protocolo de Gold, y leer cada día del historial con su versión.

## Qué funciona

| Comprobación | Resultado |
|---|---|
| Compilación desde cero, ROM normal y de pruebas | Bien. La de pruebas sale igual byte a byte en dos compilaciones |
| Validadores de 3.ª gen, nombres, castellano y movimientos de Esmeralda | Los cuatro bien |
| IA de GOLD frente a la ROM publicada (0.1.18) | Ninguna diferencia en 8.992 situaciones: 2.892 fijas y 6.100 al azar. La CI repite 4.392 |
| Equipo de GOLD, leído en combate en las dos ROM | Iguales especies, orden, movimientos, estadísticas, naturalezas, IV y EV. Objetos, los mismos |
| Partida ganada (daily) y perdida (llorón) | Las dos llegan al final y dejan el estado correcto para el lanzador |
| Banco dorado | 365 fechas × 2 modos desde el 1 de noviembre de 2026, las mismas que las otras rooms. Leído entero de dos formas, jugando la partida y con la herramienta oficial: idéntico. Las 730 fechas cumplen las reglas y todos los movimientos se pueden aprender |
| Pack de prueba | `verify-pack` lo da por válido, con los mismos avisos que el de Red: hace falta el lanzador 3.2.1 y cambiar el protocolo de Gold en el catálogo |
| CI | En verde: Gold, Red, Steven, Cintia y la semilla común. Las ROM de Red, Steven y Cintia salen byte a byte iguales que en la PR #11, y sus bancos no cambian |

## Inventario: qué tiene Gold distinto de Red

Origen: `elhortelanoo/dailygold` 0.1.18 (commit `7914bf0`), una ROM de Rojo Fuego.

| | Red | Gold | Dónde queda en Gold |
|---|---|---|---|
| Semilla | `dailyred:AAAA-MM-DD` | `dailyoro:AAAA-MM-DD` | `room.json` |
| Suelo de BST | 2700 | 2850 | `room.json` |
| Modo llorón | 2800 | No existía; 2900, ya decidido | `room.json` |
| Legendarios, IV, EV y objetos | — | Las mismas reglas | `room.json` |
| Movimientos del jugador | Nivel y MT/MO | Además, tutores y movimientos huevo de Rojo Fuego; Comesueños, solo por nivel | `overlay/src/dailymaximo_team.c` |
| Rival | RED | GOLD: Gyarados variocolor, Ampharos, Heracross, Umbreon, Ho-Oh y Typhlosion | `overlay/data/dailymax_rivals.party` |
| IA | La de Rojo Fuego | La de Rojo Fuego con unas 470 líneas de retoques | `hooks.py` y `overlay/include/gold_ai.h` |
| Escena | Cima nevada | Sala de Lorelei, sin puertas ni otros personajes | `overlay/data/maps/DailyGold_Room` |
| Textos | De RED | De GOLD, «ELITE FOUR de CAMPEONES» | `overlay/include/dailymax_texts.h` |
| Color y retrato | `#d85a4a` | `#f0c050` y el `gold.png` publicado, byte a byte | `room.json` y `content/assets` |

## Qué necesita del motor

Casi nada: lo de Gold está en `rooms/gold/`. Usa lo que ya había: el generador con reglas por room, la IA de Rojo Fuego como módulo, el combate con un solo rival y los ganchos comunes.

Lo que fui apuntando y cómo ha quedado tras traer los cambios de Red:

| Apuntado | Estado |
|---|---|
| Gold retoca la IA común y no había una forma prevista de hacerlo | **Resuelto:** `firered_ai.patch()`. Red no lo usa. Si la IA común cambia, la compilación de Gold falla y avisa |
| La CI no conocía Gold | **Resuelto:** compila Gold y pasa su prueba de IA, su banco y la comprobación de tutores y huevos |
| Comentarios del motor que decían «solo Red» | **Resuelto** |
| Fondo de combate de Lorelei, que el motor no trae | **Decidido:** Gold usa el de Glacia, el de hielo de Esmeralda |
| Cambiar el equipo del rival y añadir un mapa: Red y Gold tienen dos funciones casi iguales | **Pendiente:** unificarlo obliga a tocar `rooms/red` |
| Prueba de IA, simulación y ROM de un día: copias adaptadas de las de Red | **Pendiente**, por lo mismo. La prueba de IA de Gold crea menos Pokémon por situación y va unas 6 veces más rápida; a Red le valdría |
| Límite de procesos al compilar | Gold acepta `JOBS=n`; **pendiente** en las demás |
| `release-room.yml` no ofrece Gold | Sin tocar, a propósito: no toca publicar. Red ya lo tiene preparado; para Gold basta con añadirlo a la lista |

## Simulación: ¿es el mismo reto?

100.000 equipos por columna, con las semillas `dailyoro:` de días seguidos desde el 1 de enero de 2000.

| Medida | Gold actual, daily (2850) | Gold nuevo, daily (2850) | Diferencia | Criterio | ¿Cumple? | Gold nuevo, llorón (2900) |
|---|---:|---:|---:|---|---|---:|
| BST medio | 2924.50 | 2924.43 | -0.002 % | ±1 % | sí | 2967.57 |
| Equipos con legendario | 12.512 % | 12.512 % | +0.000 puntos | ±0,5 puntos | sí | 12.527 % |
| Intentos medios | 54.99 | 54.72 | -0.28 | ≤ 40 | NO | 101.57 |
| Agotan los 1000 intentos | 0.0000 % | 0.0000 % | +0.0000 puntos | ≤ 0,1 % | sí | 0.0170 % |

Las 730 fechas del banco dan en la simulación las mismas seis especies que en la ROM.

**El criterio de intentos no se cumple, y no es por el porte:** el Gold actual tampoco lo cumple, porque su suelo de estadísticas es más alto que el de Red. Los intentos son las veces que el juego sortea seis Pokémon hasta llegar al suelo. En el peor día del primer año (843 intentos, en llorón) el arranque tarda unos 26 fotogramas más, 0,4 segundos. Lo he dejado así: bajarlos exigiría cambiar el suelo, es decir, el reto. En llorón, el 0,017 % de los equipos agota los 1000 intentos, dentro del límite.

**El equipo de un mismo día no será el mismo** en el Gold actual y en el nuevo. Cambian la numeración de las especies de Hoenn y los movimientos, como en Red.

## Qué no está probado

- **Dentro del lanzador:** solo se ha probado en emulador, no en navegador ni en móvil.
- **Dificultad real:** la simulación mide los equipos, no cuántas partidas se ganan.

## Movimientos del jugador

Los de nivel y MT/MO salen de Esmeralda, como en las demás rooms. A eso Gold suma lo que ya daba: los 15 tutores de Rojo Fuego, los de los iniciales de Kanto (Planta Feroz, Anillo Ígneo e Hidrocañón) y los movimientos huevo de la propia especie, sin Comesueños. Son 3.011 movimientos más, repartidos en 372 especies. Los genera `rooms/gold/tools/frlg_extra.py` a partir de `pret/pokefirered`.

## IA

Los retoques de Gold que se han llevado al motor nuevo:

- Tiene en cuenta las inmunidades por tipo y por habilidad conocida, y no malgasta ataques que no harían nada.
- Estallido pierde fuerza con los PS; Demolición cuenta con romper las pantallas; Paranormal hace el doble a un rival minimizado.
- Gyarados y Heracross no pierden el turno en Danza Dragón o Danza Espada si pueden caer.
- Umbreon da prioridad a Tóxico, y usa Deseo y Protección según sus PS; Ampharos usa Pantalla de Luz si ha visto un ataque especial.
- Entre dos ataques que rematan, elige el que menos falla.

La prueba da a las dos ROM las mismas situaciones y los mismos números al azar, y compara el cambio de Pokémon, el ataque, el sustituto, la puntuación de los cuatro ataques y los números al azar gastados. Las situaciones fijas incluyen las de `tests/gold-ai.mjs` del Gold original.

## Diferencias con el Gold actual

| Diferencia | Qué he hecho |
|---|---|
| **Absorbe Fuego de Typhlosion.** El Gold actual lo anuncia, pero por un fallo solo lo tiene si sale el primero, y nunca sale el primero | En el nuevo lo tiene siempre, como anuncia el juego. Un ataque de fuego ya no le hace daño |
| **Fondo del combate.** El motor no trae el de Lorelei | El de Glacia, también de hielo |
| **Modo llorón** | Nuevo, con suelo 2900 |
| Garra Rápida y momento en que sale el sustituto | Los del motor nuevo, igual que en Red |

## Cómo probar la ROM

En `build/gold/` de la carpeta de este worktree (`orca/workspaces/hortelanos-rooms/gold`), con el día 28 de diciembre ya puesto:

- `gold-2026-12-28-daily.gba`
- `gold-2026-12-28-lloron.gba`

Sube, habla con GOLD y juega. Al terminar, la pantalla se queda en negro: es lo normal, ahí el lanzador cierra la partida.

Para compilarla de nuevo, en WSL: `scripts/build.sh --room gold --clean`. Para ponerle otro día: `python rooms/gold/tools/rom_de_un_dia.py build/gold/rom.gba 2026-12-31 daily` (o `lloron`).

Para repetir las comprobaciones:

```sh
python3 rooms/gold/tools/simular.py dailyred.gba.gz build/gold/rom.gba        # la del Gold actual y la nueva
scripts/build.sh --room gold --debug
cd rooms/gold/_legacy
python3 tests/teams/test_banco.py ../../../build/gold/rom-debug.gba ../../../build/gold/rom-debug.elf          # muestra; con --full, entero
python3 tests/ai/test_ia.py ../../../build/gold/rom-debug.gba ../../../build/gold/rom-debug.elf --expansion pokeemerald-expansion
```
