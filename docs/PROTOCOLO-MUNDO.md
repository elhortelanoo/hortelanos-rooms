# Protocolo de Mundo de Campeones: lo que el launcher puede leer

El juego mantiene un bloque fijo de 36 bytes en la RAM. El launcher **solo lee**: el juego no mira lo que haya escrito nadie, no recibe semilla ni configuración. Código: `rooms/campeones/overlay/src/hall_of_legends_mundo.c`.

## Cómo encontrarlo

- Buscar los 16 bytes `MUNDOCAMP-STATE1` (ASCII, sin cero final) en EWRAM (`0x02000000`, 256 KB). IWRAM (`0x03000000`, 32 KB) puede buscarse también: hoy no está ahí.
- Está alineado a 4 bytes y la firma aparece **una sola vez** en la RAM. En la ROM también está: no hay que buscarlo ahí.
- La dirección no cambia mientras corre la ROM, pero puede cambiar de una versión a otra: se busca, no se apunta a mano.
- Durante el primer instante tras arrancar (antes de que salga el menú) todavía no existe.

## Los campos

Posiciones desde el primer byte de la firma. Los `u32` van en little-endian.

| Byte | Tipo | Qué es | Valores |
|---|---|---|---|
| 0–15 | texto | firma | `MUNDOCAMP-STATE1` |
| 16 | u8 | versión del bloque | 1 |
| 17 | u8 | dónde estás | 0 menús, 1 Arcade entre combates, 2 escenario o sala, 3 combate, 4 pantalla final |
| 18 | u8 | modo | 0 Combate, 1 Liga, 2 Arcade |
| 19 | u8 | formato | 0 individual, 1 doble, 2 múltiple |
| 20 | u8 | tu campeón | 0–15 |
| 21 | u8 | tu compañero | 0–15, o 255 si no hay |
| 22 | u8 | combates ganados en esta partida | 0–9 |
| 23 | u8 | 1 si has continuado | 0, 1 |
| 24 | u8 | resultado | 0 en curso, 1 ganada, 2 perdida, 3 dejada |
| 25–27 | u8 | reservado | 0 |
| 28 | u32 | número de partida | empieza en 0 al encender |
| 32 | u32 | puntos de guardado | empieza en 0 al encender |

Campeones, fijos para siempre: 0 Red, 1 Azul, 2 Giovanni, 3 Lance, 4 Gold, 5 Silver, 6 Blanca, 7 Débora, 8 Steven, 9 Plubio, 10 Aura, 11 Blasco, 12 Cintia, 13 Maya, 14 Israel, 15 Helio.

Mientras el número de partida sea 0 no ha empezado ninguna: el resto de campos está a cero y no significa nada.

## Cuándo cambia cada campo

| Momento | Qué se escribe |
|---|---|
| Sale el menú (al encender y después de cada partida) | La primera vez crea el bloque. Pone dónde = 0. Si la partida seguía en curso, resultado = 3. |
| Empieza una partida (tras elegir campeón) | modo, formato, campeones; ganados, continuado y resultado a 0; número de partida + 1. |
| Pantallas del Arcade (mapa, VS, ¿CONTINUAR?) | dónde = 1 |
| Se carga un escenario o una sala | dónde = 2 |
| Empieza un combate | dónde = 3 |
| Acaba un combate | dónde = 2; ganados + 1 si se ha ganado; resultado si la partida queda decidida. |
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

1. Al crear el bloque, la versión primero y la firma al final, de atrás adelante: su primer byte es lo último. Quien encuentra la firma encuentra el bloque listo.
2. Al empezar una partida, con dónde = 0: modo, formato, campeones, ganados, continuado y resultado; el número de partida, **después**.
3. Al acabar un combate: ganados antes que resultado.
4. Al continuar: continuado = 1 antes de volver a la sala.

Cada escritura es de un campo suelto, así que una lectura que caiga justo en medio puede ver unos campos nuevos y otros viejos. Para evitarlo:

- Leer los 36 bytes de una vez.
- Volver a leerlos al menos un fotograma después. Si las dos lecturas son iguales y la firma está entera, son buenas; si no, repetir.
- Atribuir el resultado al número de partida que venga en esa misma lectura.

Si el emulador permite leer entre fotogramas, con eso basta.

## Reinicios

El reinicio por botones (A + B + START + SELECT) y apagar y encender borran la RAM: el bloque vuelve a crearse con los dos contadores a 0. Una firma que desaparece, o un número de partida que baja sin haber cargado un estado, significa que se ha reiniciado.

## Cambios

Un cambio incompatible sube la versión del byte 16. Lo que ya significa cada número no se reutiliza.
