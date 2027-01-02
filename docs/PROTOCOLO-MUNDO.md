# Protocolo de Mundo de Campeones: el puente entre el juego y el launcher

Dos bloques con firma. El juego **escribe** su estado en RAM (`MUNDOCAMP-STATE1`) y el launcher lo lee; el launcher **escribe** en la ROM, ya en memoria y antes de arrancar, su configuración (`MUNDOCAMP-CONF01`) y el juego la lee. No hay semilla. Código: `rooms/campeones/overlay/src/hall_of_legends_mundo.c`.

## La configuración que escribe el launcher: `MUNDOCAMP-CONF01`

32 bytes en la ROM, alineados a 4, con la firma **una sola vez** en cada ROM. `u32` en little-endian.

| Byte | Tipo | Qué es | ROM sin tocar |
|---|---|---|---|
| 0–15 | texto | firma `MUNDOCAMP-CONF01`, sin cero final | |
| 16 | u32 | versión | 1 |
| 20 | u32 | sellos dorados, un bit por número de campeón (0–20) | 0 |
| 24 | u32 | desbloqueos ya anunciados, un bit por número | 0 |
| 28 | u32 | número de partida que se retoma con una derrota | 0 |

- Se busca la firma en la ROM y se escribe sobre una copia, **después** de calcular `romSha` (las partidas guardadas siguen valiendo).
- Byte 28: solo al retomar un guardado marcado, con el número de partida que trae ese guardado. Si el estado no llega a cargarse, hay que reiniciar el emulador con ese campo a 0. Lo mismo con un reinicio por botones: el contador de partidas vuelve a empezar y podría coincidir.
- El juego trata esa partida como continuada (byte 23 a 1): sello plateado y sin «¿CONTINUAR?».
- Dorados y anunciados se **suman** (OR) a lo que haya en RAM al arrancar, al volver al menú y al acabar un Arcade: un estado cargado trae la RAM antigua. El dorado que se acaba de ganar se apunta en RAM al momento.
- Con 16 dorados (0–15) se abre el 16; cada dorado abre el siguiente (16 → 17 … 19 → 20). Un sello plateado no cuenta.

## Cómo encontrarlo

- Buscar los 16 bytes `MUNDOCAMP-STATE1` (ASCII, sin cero final) en EWRAM (`0x02000000`, 256 KB). IWRAM (`0x03000000`, 32 KB) puede buscarse también: hoy no está ahí.
- Está alineado a 4 bytes y la firma aparece **una sola vez** en la RAM. En la ROM también está: no hay que buscarlo ahí.
- La dirección no cambia mientras corre la ROM, pero puede cambiar de una versión a otra: se busca, no se apunta a mano.
- Durante el primer instante tras arrancar (antes de que salga el menú) todavía no existe. La dirección de cada versión viene además en el pack (ver «Direcciones de memoria»).

## Los campos

Posiciones desde el primer byte de la firma. Los `u32` van en little-endian.

| Byte | Tipo | Qué es | Valores |
|---|---|---|---|
| 0–15 | texto | firma | `MUNDOCAMP-STATE1` |
| 16 | u8 | versión del bloque | 2 |
| 17 | u8 | dónde estás | 0 menús, 1 Arcade entre combates, 2 escenario o sala, 3 combate, 4 pantalla final |
| 18 | u8 | modo | 0 Combate, 1 Liga, 2 Arcade |
| 19 | u8 | formato | 0 individual, 1 doble, 2 múltiple |
| 20 | u8 | tu campeón | 0–20 |
| 21 | u8 | tu compañero | 0–20, o 255 si no hay |
| 22 | u8 | combates ganados en esta partida | 0–9 |
| 23 | u8 | 1 si has continuado | 0, 1 |
| 24 | u8 | resultado | 0 en curso, 1 ganada, 2 perdida, 3 dejada |
| 25 | u8 | derrota: 1 desde que pierdes un combate en esta partida | 0, 1 |
| 26 | u8 | último campeón anunciado como nuevo | 0–20, o 255 si ninguno |
| 27 | u8 | reservado | 0 |
| 28 | u32 | número de partida | empieza en 0 al encender |
| 32 | u32 | puntos de guardado | empieza en 0 al encender |
| 36 | u16 | turnos sumados en esta partida | suma de `gBattleResults.battleTurnCounter` de cada combate |
| 38 | u16 | Pokémon tuyos debilitados, sumados | suma de `gBattleResults.playerFaintCounter` |
| 40 | u32 | reservado | 0 |

Turnos y debilitados se suman al acabar cada combate, antes del siguiente punto de guardado, tal como los deja el motor: el turno en el que acaba el combate no cuenta, y en un combate múltiple los debilitados incluyen los de tu compañero.

El byte 26 se queda como está de una partida a otra. Se escribe al cerrar la pantalla que anuncia a cada campeón nuevo, que sale al cerrar el sello que lo abre o, si queda alguno abierto sin anunciar, al entrar al menú. Van de uno en uno, por orden de número, con al menos un segundo (60 fotogramas) entre escritura y escritura, y con «dónde» a 0 en las que salen al entrar al menú y a 4 mientras sigue el sello. Para el juego un campeón está anunciado si su bit está en el byte 24 de la configuración o si ya lo ha anunciado desde que se encendió: el launcher tiene que recordar cada byte 26 que vea. En esta versión hay del 16 al 19.

Campeones, fijos para siempre: 0 Red, 1 Azul, 2 Giovanni, 3 Lance, 4 Gold, 5 Silver, 6 Blanca, 7 Débora, 8 Steven, 9 Plubio, 10 Aura, 11 Blasco, 12 Cintia, 13 Maya, 14 Israel, 15 Helio; del 16 al 20, los que se desbloquean.

Mientras el número de partida sea 0 no ha empezado ninguna: el resto de campos está a cero y no significa nada.

## La derrota (byte 25)

Se pone cuando cae tu último Pokémon (no al llegar a la pantalla de después) y, por si acaso, en cualquier final que no sea ganar. No vuelve a 0 hasta la siguiente partida.

Si caen los últimos de los dos a la vez (Explosión, retroceso, Vidasfera) el motor da empate, que cuenta como derrota. Con veneno o tormenta de arena al final del turno se resuelve primero el más rápido: si cae antes el del rival, el combate está ganado, tu Pokémon ya no recibe el daño y el byte se queda a 0.

En este juego no se puede huir ni rendirse en un combate contra un entrenador.

## Cuándo cambia cada campo

| Momento | Qué se escribe |
|---|---|
| Sale el menú (al encender y después de cada partida) | La primera vez crea el bloque. Pone dónde = 0. Si la partida seguía en curso, resultado = 3. |
| Empieza una partida (tras elegir campeón) | modo, formato, campeones; ganados, continuado, resultado, derrota, turnos y debilitados a 0; número de partida + 1. |
| Cae tu último Pokémon | derrota = 1, en ese mismo fotograma. |
| Pantallas del Arcade (mapa, VS, ¿CONTINUAR?) | dónde = 1 |
| Se carga un escenario o una sala | dónde = 2 |
| Empieza un combate | dónde = 3 |
| Acaba un combate | dónde = 2; turnos y debilitados sumados; derrota = 1 si no se ha ganado; ganados + 1 si se ha ganado; resultado si la partida queda decidida. |
| Aceptas continuar en el Arcade | continuado = 1 |
| Sello del Arcade, o Hall de la Fama de la Liga | dónde = 4 |

Los campos de una partida acabada **se quedan en el bloque** hasta que empieza la siguiente: en el menú se puede leer cómo terminó.

### Resultado

Solo se escribe una vez, cuando ya es definitivo.

- **1 ganada:** al ganar el combate (Combate), al ganar al Campeón (Liga) o al ganar el último combate (Arcade).
- **2 perdida:** al perder en Combate o Liga. En el Arcade, al perder por segunda vez, o si tras la primera derrota no continúas (B o se acaba la cuenta).
- **3 dejada:** «AL MENÚ» desde la pausa, o salir desde el mapa del Arcade. Se escribe al llegar al menú.

Si se apaga la consola o se cierra el emulador a mitad, la partida se queda sin resultado.

### Puntos de guardado

El contador sube uno cada vez que el juego llega a un sitio bueno para guardar un estado:

- **Arcade:** el mapa, con el sitio del siguiente combate ya quieto y esperando tu botón. El equipo ya está curado. Sube una sola vez por cada llegada al mapa. Al continuar tras una derrota se va directo al VS, sin pasar por el mapa: no sube.
- **Liga:** cada una de las cinco salas, en cuanto recuperas el control.
- **Combate:** no tiene.

El contador no vuelve a cero al empezar otra partida. Para guardar un estado: esperar a que cambie.

Un estado del emulador guardado en un punto de guardado y cargado en otro proceso trae el bloque tal como estaba, y la partida sigue. Cargar un estado anterior hace retroceder los contadores: el launcher no debe suponer que solo suben.

## Orden de escritura y cómo leer sin ver nada a medias

El juego escribe así:

1. Al crear el bloque, la versión y el byte 26 primero y la firma al final, de atrás adelante: su primer byte es lo último. Quien encuentra la firma encuentra el bloque listo.
2. Al empezar una partida, con dónde = 0: modo, formato, campeones, ganados, continuado y resultado; el número de partida, **después**.
3. Al acabar un combate: ganados antes que resultado.
4. Al continuar: continuado = 1 antes de volver a la sala.

Cada escritura es de un campo suelto, así que una lectura que caiga justo en medio puede ver unos campos nuevos y otros viejos. Para evitarlo:

- Leer los 44 bytes de una vez.
- Volver a leerlos al menos un fotograma después. Si las dos lecturas son iguales y la firma está entera, son buenas; si no, repetir.
- Atribuir el resultado al número de partida que venga en esa misma lectura.

Si el emulador permite leer entre fotogramas, con eso basta.

## Direcciones de memoria en el pack

`symbols/mundo.json` (español) y `symbols/mundo-en.json`; en el manifiesto, `symbols` y `locales.en.symbols`. Salen del ELF en cada compilación (`scripts/pack-mundo-symbols.py`) y son direcciones finales:

```json
{ "format": "mundo-v1", "romSha256": "…",
  "addresses": { "mundo": 0, "frame": 0, "heldKeys": 0, "inBattle": 0, "mainFunc": 0, "choose": 0, "chosen": 0,
                 "turn": 0, "rng": 0, "battleMons": 0, "outcome": 0 } }
```

| Clave | Qué es |
|---|---|
| `mundo` | `gHoLMundo`, el bloque de estado |
| `frame` | `gMain.vblankCounter2` |
| `heldKeys` | `gMain.heldKeysRaw` |
| `inBattle` | byte de `gMain` con ese bit (máscara 2) |
| `mainFunc` | `gBattleMainFunc` |
| `choose`, `chosen` | `HandleTurnActionSelectionState` y `SetActionsAndBattlersTurnOrder`, con el bit Thumb |
| `turn` | `gBattleResults.battleTurnCounter` |
| `rng` | `gRngValue` |
| `battleMons`, `outcome` | `gBattleMons`, `gBattleOutcome` |

`romSha256` es el de la ROM sin tocar. `verify-pack.sh` falla si falta alguno de los dos, si no cuadra o si la firma de la configuración no está exactamente una vez.

## Reinicios

El reinicio por botones (A + B + START + SELECT) y apagar y encender borran la RAM: el bloque vuelve a crearse con los dos contadores a 0. Una firma que desaparece, o un número de partida que baja sin haber cargado un estado, significa que se ha reiniciado.

## Cambios

Versión 2 (pack 0.2.0): bytes 25, 26 y 36–43, los números de campeón 16–20 y `MUNDOCAMP-CONF01`. Los bytes 0–24 y 28–35 son los de la versión 1.

Un cambio incompatible sube la versión del byte 16. Lo que ya significa cada número no se reutiliza.
