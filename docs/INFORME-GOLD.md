# Informe: Daily Gold en el motor común (bloque 7.11)

28 de diciembre de 2026. Rama `gold-motor-comun`, PR en borrador. Parte de la rama de Daily Red (PR #11).

**Resultado:** Daily Gold compila y se juega sobre el motor común, y GOLD decide como en el Gold actual. No se ha cambiado nada del motor ni de Red, Steven o Cintia. No se ha publicado nada.

**Pendiente:** la PR #11 (Red) no está terminada. Cuando lo esté hay que traer sus cambios, resolver lo apuntado abajo y repetir todas las pruebas. Hasta entonces esta PR no está lista para revisar como definitiva.

## Qué funciona

| Comprobación | Resultado |
|---|---|
| Compilación desde cero, ROM normal y de pruebas | @BUILD@ |
| Validadores de 3.ª gen, nombres, castellano y movimientos de Esmeralda | Los cuatro bien |
| IA de GOLD frente a la ROM publicada (0.1.18) | Iguales las 2.892 situaciones fijas y 600 al azar. @IA@ |
| Equipo de GOLD, leído en combate en las dos ROM | Iguales especies, orden, movimientos, estadísticas, naturalezas, IV y EV. Objetos, los mismos |
| Partida ganada (daily) y perdida (llorón) | Las dos llegan al final y dejan el estado correcto para el lanzador |
| Banco dorado | @BANCO@ |
| Pack de prueba | @PACK@ |
| CI | @CI@ |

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

Nada que haya obligado a cambiarlo: todo lo de Gold está en `rooms/gold/`. Lo que ya había y Gold usa: el generador con reglas por room, la IA de Rojo Fuego como módulo, el combate con un solo rival y los ganchos comunes.

### Apuntado para el motor, sin tocar

| Qué | Por qué | Mientras tanto |
|---|---|---|
| Punto de extensión en `firered_ai` | Gold retoca la IA común; hoy lo hace cambiando el archivo ya copiado al juego | Los cambios exigen encontrar cada línea una sola vez: si la IA común cambia, la compilación falla y avisa |
| `SHARED_FROM` admite una sola room | Gold comparte con Steven, pero las pruebas de IA, el banco y la simulación son como los de Red | Copias adaptadas en `rooms/gold` |
| Cambiar el equipo de un rival y añadir un mapa | Red y Gold hacen lo mismo con dos funciones casi iguales | Cada una en su `hooks.py` |
| Fondos de combate de Rojo Fuego | El motor no los trae: el de Lorelei se ve como el normal | Gold usa el de Glacia, el equivalente de hielo de Esmeralda |
| Límite de procesos al compilar | `make` usa todos los núcleos | Gold acepta `JOBS=n`; las demás rooms, no |
| `single_rival` | Su texto dice que solo lo usa Red | Falta actualizar el comentario |

También faltan, y son archivos compartidos con Red, que los está cambiando ahora: añadir Gold a las rooms de la CI, con su prueba de IA y su banco, y mencionarlo en la documentación general.

## Simulación: ¿es el mismo reto?

100.000 equipos por columna, con las semillas `dailyoro:` de días seguidos desde el 1 de enero de 2000.

@SIM@

**El criterio de intentos no se cumple, y no es por el porte:** el Gold actual tampoco lo cumple, porque su suelo de estadísticas es más alto que el de Red. Los intentos son las veces que el juego sortea seis Pokémon hasta llegar al suelo. En el peor día del primer año (843 intentos, en llorón) el arranque tarda unos 26 fotogramas más, 0,4 segundos. Lo he dejado así: bajarlos exigiría cambiar el suelo, es decir, el reto. En llorón, el 0,017 % de los equipos agota los 1000 intentos, dentro del límite.

**El equipo de un mismo día no será el mismo** en el Gold actual y en el nuevo. Cambian la numeración de las especies de Hoenn y los movimientos, como en Red.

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

En WSL: `scripts/build.sh --room gold --clean`. Para ponerle un día: `python rooms/gold/tools/rom_de_un_dia.py build/gold/rom.gba 2026-12-31 daily` (o `lloron`).

Para repetir las comprobaciones:

```sh
python3 rooms/gold/tools/simular.py dailyred.gba.gz build/gold/rom.gba        # la del Gold actual y la nueva
scripts/build.sh --room gold --debug
cd rooms/gold/_legacy
python3 tests/teams/test_banco.py ../../../build/gold/rom-debug.gba ../../../build/gold/rom-debug.elf          # muestra; con --full, entero
python3 tests/ai/test_ia.py ../../../build/gold/rom-debug.gba ../../../build/gold/rom-debug.elf --expansion pokeemerald-expansion
```
