# Mundo de Campeones: avance

Juego aparte de los dailies: eliges campeón y peleas contra otros. Parte de Hall of Legends, de [amoi-builds](https://github.com/amoi-builds/halloflegends). Rama `mundo-de-campeones`, desde `bd7efc0`.

| Paso | Estado |
|---|---|
| 1. Que compile sin daily | Compila y arranca en los dos idiomas. Visto bueno de Javier |
| 2. Arranque y reglas de 4.ª generación | Hecho |
| 3. 16 campeones | Hecho |
| 4. Menús | Hecho |
| 5. Español e inglés | Hecho. [Frases](CAMPEONES-FRASES.md) con el visto bueno de Javier |
| 6. Pack y créditos | Hecho |
| Pruebas finales | Hechas |

[Parte 2](#parte-2-liga-de-sinnoh-y-salas-del-combate):

| Paso | Estado |
|---|---|
| 1. Las cinco salas de Sinnoh | Hecho. Visto bueno de Javier el 31/12/2026 |
| 2. Dos rivales por sala en el múltiple | Hecho |
| 3. El Combate, en una sala al azar | Hecho |
| 4. Variocolor | Hecho |
| 5. Menús y textos | Hecho |
| Pruebas de la parte 2 | Hechas |

## Parte 3: el Arcade

| Paso | Estado |
|---|---|
| 1. Partida entera | Hecho |
| 2. Mapa entre combates | Hecho |
| 3. VS, ¿CONTINUAR? y sellos | Hecho |
| 4. Diálogos | Hecho: 224 cruces y 16 escenas, comprobados al compilar |
| 5. Los cuatro primeros escenarios | Hecho. El Combate sortea ya entre catorce salas |
| 6. Textos en los dos idiomas y créditos | Hecho |
| Pruebas de la parte 3 | Hechas |

## Parte 4: los escenarios y el aviso al launcher

| Paso | Estado |
|---|---|
| 1. Un escenario y un fondo de VS por campeón | Hecho. El Combate sortea ya entre 25 salas |
| 2. Aviso al launcher | Hecho: [protocolo](PROTOCOLO-MUNDO.md) |
| 3. Pack de prueba y ROM definitivas | Hecho |
| Pruebas de la parte 4 | Hechas |

## Parte 6: cambios tras probarlo Javier

| Paso | Estado |
|---|---|
| 1. El rival empieza con un Pokémon al azar | Hecho |
| 2. Menú principal | Hecho: [captura](img/campeones/parte6-menu.png) |
| 3. ROM y pack 0.1.2 | Hecho, sin publicar |
| Pruebas | Hechas |

- **Sorteo:** en cada combate, al crear el equipo rival (`scripts/rival.py`). Individual, uno de los seis; doble, dos distintos; múltiple, uno de los tres de cada rival. El sorteado cambia su puesto con el primero y el resto no se mueve. El equipo del jugador no pasa por ahí.
- No se usa `AI_FLAG_RANDOMIZE_PARTY_INDICES`: el Hall of Legends no crea los equipos por esa vía, y la marca iría en los datos de entrenador, que son también los del jugador.
- **Reparto**, 600 combates por formato creando los equipos con la función de la ROM, contra Lance (y Steven en el múltiple). Individual: de 90 a 114 veces cada uno en español y de 84 a 120 en inglés. Doble: de 83 a 123, nunca el mismo en los dos puestos. Múltiple: de 176 a 218 cada uno de los tres. Lance sale siempre con sus seis, tres Dragonite incluidos.
- **Menú:** cuatro píxeles entre recuadros, y también encima del primero y debajo del último. LIGA es más alto por su frase. SELECT sigue abriendo los créditos, sin anunciarse.

ROM y pack del commit `cf4e153`, compilados desde cero. Sustituyen a los de la parte 4. `check-campeones.py` y `verify-pack.sh` pasan.

| Archivo | Bytes | SHA-256 |
|---|---|---|
| `build/campeones/rom.gba` | 33554432 | `097ced37c85d2611f8497fbf03778f1cc17ac2ead87691c9413f289eb5b01aae` |
| `build/campeones/rom-en.gba` | 33554432 | `92a591fb38c29dff6ad74c93a52e3508e207030f3caf8df1c8f055c30226197d` |
| `dist/mundodecampeones/mundodecampeones-content.zip` (0.1.2) | 19702078 | `66c815ec9c715ca08ca4036b3ac9479cba145f73332ff9a17d531685ba43e5c2` |

**Jugado con el código de `da773a3`** (compilación rápida; después solo cambian los textos de los créditos), con un jugador automático que cambia los PS:

- Dos Arcades enteros: uno en español con una derrota y «¿Continuar?» (sello de plata) y otro en inglés sin perder (sello de oro). Nuestro equipo sale en su orden en todos los combates.
- Tres Ligas enteras: individual y múltiple en español, doble en inglés. En cada sala, los Pokémon y objetos del rival son los suyos y cambia quién sale.
- Tres Combates enteros: individual y múltiple ganados en español, doble perdido en inglés.
- Tres derrotas más con «¿Continuar?»: en dos cambió el primero del rival y en la otra volvió a tocar el mismo, como puede pasar en un sorteo.
- Los cuatro dailies, recompilados en los dos idiomas con `da773a3`, salen idénticos.

## Parte 7: músicas

| Paso | Estado |
|---|---|
| 1. Menús | Hecho |
| 2. Liga, Combate y Arcade | Hecho |
| 3. Música de combate en el Arcade | Hecho |
| 4. Helio con Giratina Origen | Hecho |
| 5. ROM y pack 0.1.5 | Publicado en la web |
| Pruebas | Hechas |

- **Dónde se cambian:** menús, `MUSIC_MENU` y `MUSIC_SELECT`, al principio de `overlay/src/hall_of_legends_select.c`. Combates, `overlay/src/hall_of_legends_musica.c`. Salas y sitios del Arcade, la tabla de `scripts/salas.py`.
- **Las 17 de Johto y Sinnoh** vienen de Pokémon Heart & Soul, de Lil Dill, que no nombra a los autores de las adaptaciones. `scripts/importa_musicas.py` copia solo esas canciones, sus instrumentos y las muestras y notas que usan. Ocupan 0,9 MB; a la ROM le quedan unos 12 MB.
- Van al final de la lista de canciones, así que las demás conservan su número y sus instrumentos.
- **Más voces:** estas canciones necesitan hasta 12 voces y 14 pistas; el motor usa 5 y 10. Las 12 voces solo se ponen mientras suena una de ellas, y se cortan las que ya no se oyen. Las pistas están en EWRAM para no quitarle sitio a la pila.
- **Volumen:** con el de Heart & Soul casi todas saturaban aquí. Están bajadas al nivel de las de combate del motor.
- **Arcade:** en la sala y en el diálogo suena la del sitio; en el combate, la del rival en el modo Combate, salvo Azul y Lance (`MUS_RG_VS_GYM_LEADER`) y Plubio (`MUS_VS_GYM_LEADER`). Al acabar vuelve la del sitio. Hasta la 0.1.3, la del sitio seguía durante el combate.
- Pueblo Caelestis: en `pret/pokeplatinum` comparte canción con Ciudad Vetusta, como se suponía.

**Lo publicado (0.1.5) se compiló desde `d71c210`**, que respecto a `d43878f` solo cambia este documento. Desde `main`, la ROM inglesa sale idéntica y la española cambia (`e344d2dff11e2abe22692dd26ea3620acb9719c42fdb079807d034a028b10ebc`) solo por los nombres y descripciones en castellano de 15 objetos. Comprobado: sin esos textos sale la publicada.

ROM y pack compilados desde cero. Sustituyen a los de la parte 6. `check-campeones.py` y `verify-pack.sh` pasan.

| Archivo | Bytes | SHA-256 |
|---|---|---|
| `build/campeones/rom.gba` | 33554432 | `b2ca34674cfd1244c9392cbb6ebbf085f9cede3989f377d43534f6dc47e7f526` |
| `build/campeones/rom-en.gba` | 33554432 | `36585ec0b6542bc10dbed4fb524c728cbb2573ea4d940283db6fcf0d7865f562` |
| `dist/mundodecampeones/mundodecampeones-content.zip` (0.1.5) | 21263937 | `7404e992ca4009196956c7a76335cabcc12b150f8c34ea34dbc8eba20c800c5b` |

**Probado** en el emulador, leyendo en cada fotograma qué canción suena y si vuelve a empezar. Juega un programa que cambia los PS:

- Menús a la ida y a la vuelta, con los créditos, en los dos idiomas.
- Los 16 rivales en Combate, en los dos idiomas, ganando y perdiendo, más ocho combates dobles y múltiples.
- Tres Ligas ganadas y dos perdidas, entre los tres formatos. Un Arcade entero ganado, y dos con derrotas y «¿Continuar?».
- Estado del emulador guardado en mitad de un combate y cargado en otro proceso: sigue la misma canción.
- Las 17 canciones: ninguna pista se queda muda, sin silencios ni saturación. Ocho de las antiguas suenan al mismo volumen que en la 0.1.2.
- Gritos y efectos: los mismos en tres combates con la canción nueva y con la antigua, salvo dos efectos menos en uno.
- **Velocidad:** con las canciones nuevas se pierden unos 5 fotogramas más de cada 1500, una décima de segundo cada 25.
- Los cuatro dailies, recompilados en los dos idiomas, salen idénticos.

**Probado con la 0.1.4**, lo que cambia en el Arcade. Lo anterior se jugó con la 0.1.3:

- Los 16 rivales en los dos idiomas, ganando y perdiendo con «¿Continuar?» (64 recorridos): sala, diálogo, combate y después.
- Tres partidas recuperadas en la sala y tres en mitad del combate: suena la que toca.
- Una Liga entera, tres Combates y los menús: sin cambios.
- Los cuatro dailies, recompilados en los dos idiomas, salen idénticos.

**Helio con Giratina Origen (0.1.5).** Sustituye a Dialga y a Palkia en Combate, Liga y Arcade, así que ya no tiene un segundo entrenador. La build es la «Mixed» de Smogon (Ubers, 4.ª generación), con los cuatro ataques y el reparto de EV más usados. Cambian cuatro cajas de texto: dos de una escena de Cintia y los cruces de Helio con Giovanni y con Débora. Probado tocando los PS:

- Helio como jugador y como rival en Combate (tres formatos), Liga y Arcade. Como jugador, un Arcade entero en cada idioma.
- Giratina conserva la forma Origen y la Griseosfera al atacar, al salir y volver, en el menú de equipo, en la ficha y al recuperar una partida. Ni Desarme ni Truco se la quitan. Sombra Vil pega un 20 % más con ella.
- Las cuatro cajas, en los dos idiomas: caben en dos líneas.
- Los cuatro dailies, recompilados en los dos idiomas, salen idénticos.

## Paso 1: que compile sin daily

- Room `rooms/campeones/`, con `KIND=free` en `room.env`. Id de pack: `mundodecampeones`.
- Con `KIND=free`, `scripts/build.sh` y `scripts/stage-engine.sh` se saltan lo que solo tiene un daily: `DAILYMAX_DEBUG`, `dailymax_texts.h`, `daily_rules.c` y la semilla. Sin `KIND`, la room es un daily y todo sigue igual.
- No lleva semilla, equipos al azar, escena de daily, HORTE ni protocolo con el launcher.
- Es el Hall of Legends tal cual. La ROM española lleva ya los textos generales del juego; los menús y las frases propios siguen en inglés hasta el paso 5.

```
scripts/build.sh --room campeones --lang es     build/campeones/rom.gba
scripts/build.sh --room campeones --lang en     build/campeones/rom-en.gba
```

### SHA-256 de los dailies antes de empezar

Compilados desde cero en `bd7efc0`, en WSL, con GCC 14.2.1. Al acabar tienen que salir idénticos.

| Room | Español | Inglés |
|---|---|---|
| cintia | `3dc2d8a4a66708720a2e757290eaf7dcfb777955b7743f671ba69e66c24572e3` | `0e4c47be8eaef0a6d763b6fcfc70c3c9814f170515668ebca5688725deae8969` |
| gold | `c87ceae61da6b2693d0ee34356d5f8544db0e5fb42ae0d2f377e86a4a0e57b5a` | `5dc37301a2cfb5239d5354b0ce4cb502bcf9e62b06fc0792830deef35b35ad2b` |
| red | `5fcf6e40a4c2cdb79105c0739699a262d02c3a973f9dbfbf15d84736354bb8d4` | `2df49c9f538a870415b799a4f483085cae0a0385823a7420b488a667eb91596b` |
| steven | `6d2d550dac55818af4e08bf7452b867b26918709b8621b9352297f1fe5e86564` | `908c610b51109b0169a7b7e48c124a2479ee09d9b9690e6d83964c82d8b35dc7` |

Recompilados desde cero con los cambios del paso 1 (`f6192c7`): **las ocho ROM salen idénticas**.

### Arranque

Jugado en el emulador (mGBA), con las dos ROM: introducción, portada, selección, sala del Campeón y combate individual RED contra RED hasta el primer turno. No se ha acabado ningún combate.

![ROM española](img/campeones/paso1-es.png)
![ROM inglesa](img/campeones/paso1-en.png)

CI de este paso ([ejecución](https://github.com/elhortelanoo/hortelanos-rooms/actions/runs/52844180310)): los cuatro dailies en verde en los dos idiomas, con el banco dorado por muestra.

## Paso 2: arranque y reglas de 4.ª generación

- Tras el copyright se pasa directo al menú.
- Reglas de 4.ª generación de Daily Cintia (`gen4.py`) y los arreglos generales de `engine/hooks/mods/`. No lleva nada que sea solo de Cintia ni que mire si hay daily.
- Los equipos están en un solo archivo, `rooms/campeones/overlay/data/equipos.party`, copiado del documento de equipos. Para cambiar uno se edita ese archivo y nada más.
- Todos llevan las mismas banderas de IA que Daily Cintia. El estilo de combate es siempre SET.
- `check-campeones.py` se ejecuta en cada compilación. Lee la ROM ya hecha y la compara con ese archivo dato a dato: especie, sexo, objeto, habilidad, naturaleza, EV, IV, ataques, tipo de Poder Oculto y dificultad. Compara también las habilidades y la Roca del Rey con las de Platino. No limita los ataques a los de Platino.
- **Añadido que no estaba en el encargo:** amistad 255 para todos. Sin ella, Retribución pega con potencia 1.

Resultado: los 16 equipos salen idénticos en las dos ROM.

![Paso 2, inglés arriba y español abajo](img/campeones/paso2.png)

### Cambios de equipos del 30 y 31/12/2026

El archivo `equipos.party` se saca con un script del documento de Javier (versión del 31/12/2026) y se comparan los 16 equipos, no solo los que cambian.

- Pokémon nuevos: Machamp (Azul), Rhyperior (Giovanni), Umbreon (Gold), Magnezone y Weavile (Silver), Swampert y Sharpedo (Plubio), Salamence y Raichu (Aura), Dusclops y Azumarill (Blasco), Tangrowth y Froslass (Maya).
- Tríos nuevos: Giovanni, Silver, Débora, Steven, Plubio, Aura, Maya y Helio.
- Dentro de un equipo no se repite objeto. Entre los dos compañeros del formato múltiple, sí: probado en el emulador.
- **Mineral Evolutivo (Dusclops): funciona.** Mismo golpe, con y sin el objeto, cinco veces cada uno: el especial baja de 166 a 109 de media y el físico de 87 a 61 (sin contar un golpe crítico). Son unas defensas ×1,5. En la ficha sale como «MINERAL EVOLUTIVO». Su descripción está en castellano en la ROM, pero ninguna pantalla del juego la enseña.

## Paso 3: los 16 campeones

- Orden por región: Red, Azul, Giovanni, Lance · Gold, Silver, Blanca, Débora · Steven, Plubio, Aura, Blasco · Cintia, Maya, Israel, Helio.
- Blanca, Débora y Helio son nuevos: retrato, sprite, cara, equipo y frases.
- Helio lleva a Giratina Origen en todos los modos desde la 0.1.5.

## Paso 4: menús

Menú principal, formato, selección de 16 con «?» y créditos con SELECT. B vuelve atrás y se recuerda la última elección. Queda sitio para una tercera opción (Arcade).

![Menús en castellano](img/campeones/paso4-menus-es.png)
![Menús en inglés](img/campeones/paso4-menus-en.png)

Un combate por formato: individual, doble y múltiple.

![Combates en castellano](img/campeones/paso4-combates-es.png)
![Combates en inglés](img/campeones/paso4-combates-en.png)

## Paso 5: español e inglés

- Las 64 frases, con su fuente, en [CAMPEONES-FRASES.md](CAMPEONES-FRASES.md). Hay 10 traducidas por mí: las cuatro de Gold, las cuatro de Maya y las de victoria de Aura y Blasco.
- Los objetos que los dailies no usan estaban en inglés. Se traducen solo en esta room, en `overlay/data/objetos.json`.
- También estaban en inglés OPCIONES, los bolsillos de la mochila y el pueblo de la ficha. Se traducen en `overlay/data/menus.json`.
- En la pausa había dos «SALIR» seguidos. El que deja la partida se llama ahora «AL MENÚ».

## Paso 6: pack y créditos

- `scripts/package.sh --room campeones --version X.Y.Z` hace el zip: las dos ROM, `licenses.txt` y el manifiesto con `"kind": "free"`.
- El esquema de los dailies tiene que ser igual que el del launcher, y el launcher no se toca. Por eso el juego libre tiene el suyo, `docs/pack-v2-free.schema.json`, y `verify-pack.sh` elige según el `room.json`. Un daily no pasa por el del juego libre, ni al revés: lo comprueba `tests/test_pack_manifest.mjs`.
- El launcher todavía no sabe abrir un pack libre. Es de otra parte.
- La CI compila la room en los dos idiomas, sin banco dorado.

## Pruebas finales

ROM del commit `0934179`, compiladas desde cero en WSL con GCC 14.2.1:

| ROM | SHA-256 |
|---|---|
| Español | `beed52d0bbc5d6117ce4ce22fd37bce9211ece0d38c5ed25761c4560c1745236` |
| Inglés | `6b3f5e132cfe17b7f06b69686351c54b32f73982b1813476e9af882cb401f365` |

**Los cuatro dailies, recompilados desde cero en los dos idiomas con el commit `5b64db1`, salen idénticos** a los del paso 1.

Jugado en el emulador (libmgba, sin ventana) por un jugador automático. **Para acabar los combates se tocan los PS:** en las victorias el rival queda a 1 PS y los nuestros se curan; en las derrotas, al revés. Prueba que el juego funciona, no lo difícil que es.

- Combate de los tres formatos, ganado y perdido, volviendo al menú. Se hizo con los equipos anteriores al cambio del 30/12.
- Los 16 campeones como jugador y como rival en combate individual, ganando y perdiendo, en los dos idiomas: 64 combates. Se han revisado en captura las frases de los 16.
- 12 Ligas enteras: tres formatos, dos idiomas, ganadas y perdidas. Hall de la Fama visto en los tres formatos.
- 32 combates múltiples: trío y objetos de los 16, como jugador y como rival, leídos de la memoria del juego.
- «?», salir a mitad en Combate y Liga, última elección recordada, SET bloqueado en OPCIONES, créditos, ficha del Pokémon y mochila.

Varias de estas pruebas son de compilaciones algo anteriores a la definitiva. Después de ellas solo han cambiado textos y el número de Pokédex del Hall de la Fama, y eso se ha vuelto a mirar en la ROM definitiva.

Comprobado leyendo la ROM, sin jugarlo: equipos completos (17 de 17, con el tipo de Poder Oculto), habilidades de 4.ª generación, nombre y descripción de todos los objetos, habilidades y ataques de los equipos.

Sin comprobar: consola real, la dificultad jugando de verdad y el launcher.

CI del commit `5b64db1` ([ejecución](https://github.com/elhortelanoo/hortelanos-rooms/actions/runs/52853541269)): todo en verde. Los cuatro dailies, con el banco dorado por muestra, y este juego, en los dos idiomas.

### Retoques del 31/12/2026 (`0934179`)

- Blasco lleva Azumarill en lugar de Magneton. Jugados cuatro combates individuales con su equipo nuevo, como jugador y como rival.
- Antes de la Liga solo pone «VS». En los créditos se quita «con su permiso».
- Las demás pruebas de arriba son de antes de estos retoques. Los dailies no se han recompilado: no se ha tocado nada fuera de `rooms/campeones` y `docs`.

## Parte 2: Liga de Sinnoh y salas del Combate

### Paso 1: las cinco salas

- `scripts/sinnoh.py` convierte las salas (solo se usa a mano) y `scripts/salas.py` las mete en el juego al compilar.
- El tileset original tiene 505 tiles y en Rojo Fuego caben 384. Se quedan las 213 que usan estas salas, más una negra.
- Las salas convertidas coinciden, píxel a píxel, con la imagen de referencia.
- Las luces de las paredes y de la fila de focos siguen animadas. Al ganar se apagan los focos y se abre la puerta, como en el original.
- La sala del Campeón no tiene puerta de entrada: al entrar, el último tramo de escalera deja de poder pisarse.
- Ganada la Liga, la puerta del Campeón se abre y se entra andando al Hall de la Fama. Antes el juego te llevaba solo.
- Música y fondo de combate: los que tenía cada una de las cinco salas de Kanto. La música cambió en la [parte 7](#parte-7-músicas).
- `ROOMS`, en `salas.py`, es la tabla de salas: mapa y casillas de rivales y Pokémon. El paso 3 sale de ella.
- Las salas van en un grupo de mapas propio. En el de Kanto, la del Campeón era la número 127, que el motor reserva, y su puerta no llevaba a ella.
- Seis Ligas ganadas de principio a fin, Hall de la Fama incluido: los tres formatos en los dos idiomas. Las juega un jugador automático con el rival a 1 PS.

![Las cinco salas en el juego: individual y múltiple, al hablar con el rival y ante la puerta abierta](img/campeones/parte2-salas-sinnoh.png)

### Paso 2: dos rivales por sala en el múltiple

- Se sortean diez campeones distintos, sin los dos tuyos. En individual y doble siguen siendo cinco.
- Un rival, en (6, 7); dos, en (6, 7) y (7, 7). Se puede rodear a los rivales para llegar a la puerta, también con el compañero detrás.

### Paso 3: el Combate, en una sala al azar

- Once salas: cinco de Kanto, cinco de Sinnoh y la cima de Daily Red. No se repite la del combate anterior.
- **Para añadir un escenario (Arcade):** una fila en `ROOMS`, en `rooms/campeones/scripts/salas.py`, y, si el mapa es nuevo, su diseño en `overlay/data/salas/layouts/`. El sorteo cuenta las filas solo. Si un mapa se repite, no compila.
- La sala no cambia el combate: la nieve de la cima no mete granizo. Su fondo de combate es el de montaña, como en Daily Red.
- La cima es un exterior: se ve de día o de noche según el reloj, igual que en Daily Red.
- La sala de Lance empieza al pie del campo, sin el pasillo largo. Ya solo se usa en el Combate.

![Las otras seis salas del Combate, individual y múltiple](img/campeones/parte2-salas-combate.png)

### Paso 4: variocolor

- Gyarados de Gold, Metagross de Steven, Gardevoir de Blasco y Spiritomb de Cintia, con `Shiny: Yes` en `equipos.party`. `check-campeones.py` comprueba que lo son esos cuatro y ninguno más.
- En la sala solo salen fuera los Pokémon del rival. Los del jugador se ven variocolor en el combate.

![Gyarados, Metagross, Gardevoir y Spiritomb: en la sala, como rival y como jugador](img/campeones/parte2-variocolor.png)

### Paso 5: menús y textos

- Antes de la Liga múltiple salen dos siluetas distintas y un solo «ALTO MANDO».
- Al ganar: «¡Victoria de CINTIA en la Liga!», y luego el aviso del Hall de la Fama.
- La Liga se describe con la frase de Javier: «Derrota a un Alto Mando y su campeón aleatorio». Vale para los tres formatos. El formato múltiple dice lo mismo en Combate y en Liga: «Dos entrenadores por bando, 3 y 3».
- El menú de los objetos seguía en inglés en la ROM española: ahora dice USAR, TIRAR, REGISTRAR y DAR.

### Pruebas de la parte 2

Todo lo jugado lo juega un jugador automático en el emulador, sin ventana.

**Jugado tocando los PS** (el que tiene que perder se queda a 1 PS):

- 14 Ligas: los tres formatos en los dos idiomas, ganadas y perdidas, y dos múltiples ganadas más, con otros campeones. En cada sala se comprueban en la memoria del juego los rivales, sus Pokémon, sus objetos y cuáles son variocolor. En el múltiple se alterna hablar con el de la izquierda y con el de la derecha.
- Relevos en el múltiple: cuando un compañero se queda sin Pokémon salen los del otro, en los dos bandos y los dos idiomas.
- Un Combate acabado en cada una de las once salas, ganando o perdiendo, en español. Siempre se vuelve al menú.
- Mochila en la Liga múltiple: Restaurar Todo cura en los dos idiomas.

**Jugado sin tocar los PS:**

- Combate en las once salas y los tres formatos (el múltiple, hablando con cada uno de los dos rivales) hasta el primer turno: 44 partidas. Nadie encima de otro ni en una pared, y ningún efecto de tiempo. Cada formato, en un idioma: individual en español, doble en inglés y múltiple en los dos.
- Salir a mitad de la Liga múltiple y volver a entrar: rivales nuevos y todos en su sitio.
- Los cuatro variocolor, como jugador y como rival. Para que salieran los primeros se cambió el orden del equipo en la memoria.

**Sorteos**, ejecutando las funciones de la propia ROM, en los dos idiomas:

- 1.000 de la Liga múltiple y 1.000 de la individual: ningún repetido y nunca uno de los tuyos. Salen los 16.
- 1.000 de sala: salen las once (entre 76 y 104 veces cada una) y nunca dos veces seguidas la misma.

**Leído, sin jugarlo:** `check-campeones.py` compara en la ROM los equipos completos, variocolor incluido.

Estas pruebas son de la compilación de trabajo. Las seis derrotas en español e inglés, los relevos y los Combates acabados llevan ya el menú de objetos traducido; el resto es de antes, y ese texto es lo único que ha cambiado después.

ROM del commit `8cc8147`, compiladas desde cero en WSL con GCC 14.2.1. `check-campeones.py` pasa en las dos y el pack de prueba es válido.

| ROM | SHA-256 |
|---|---|
| Español | `dec676172540e7e0fcc87599ecfdd24bab960cb2f5ba57c69ca88d4948747306` |
| Inglés | `8808cd60e319ee2dc31df37488fe48984f004bbcc373b459bf8cfde11d996fa5` |

**Los cuatro dailies, recompilados desde cero en los dos idiomas con ese commit, salen idénticos.** La frase de la Liga se ha cambiado después de esas ROM: entra en las de la parte 3.

## Parte 3: cómo está hecho y qué se ha probado

- Todo el estado de una partida de Arcade está en `gHoLArcade` (`overlay/src/hall_of_legends_arcade.c`): campeón, los rivales, por cuál vas, ganados, si has continuado y el orden del equipo. La parte 4 tiene que leer de ahí.
- Textos del Arcade: `overlay/data/arcade.json`, copiado sin tocar. `scripts/arcade.py` corta la compilación si falta una frase o una caja pasa de dos líneas.
- Mapa, VS y sellos: `scripts/arcade_gfx.py` a partir de `overlay/graphics/campeones/arcade/`.
- Escenarios: `scripts/escenarios.py` (a mano) deja un tileset propio por escenario. La rama que hace un primario propio, para los escenarios con muchas paletas, está escrita pero ninguno de estos tres la usa: **sin probar**.
- Capturas: [mapa](img/campeones/parte3-mapa.png), [VS](img/campeones/parte3-vs.png), [continuar](img/campeones/parte3-continuar.png), [sellos](img/campeones/parte3-sellos.png) y [escenarios](img/campeones/parte3-escenarios.png).

**Jugado tocando los PS:**

- Partidas enteras en los dos idiomas: sin perder (sello de oro), perdiendo una vez y continuando (plata), dos derrotas, cuenta atrás agotada, dejarlo en ¿CONTINUAR? y derrota en el último combate.
- El último combate con los 16 campeones, con su escena comparada con el fichero.
- Cura: equipo envenenado, sin PP y con caídos, entero en el combate siguiente y al continuar.
- Dejarlo desde el mapa y desde la pausa, en los dos idiomas, y empezar otra partida limpia.
- Helio en el Arcade (tuyo y rival), en el Combate y en la Liga, con su equipo anterior a la 0.1.5.
- Un Combate acabado en cada una de las 14 salas y los tres formatos (42), y una Liga individual y otra múltiple enteras.

**Ejecutando las funciones de la propia ROM:** 1.000 sorteos del Arcade por cada campeón (dos rivales por región, ninguno repetido y nunca tú), los 224 cruces y las 16 escenas en los dos idiomas comparados con el fichero, y los sorteos de sala (salen las 14).

**Leído en el código:** todas las pantallas dicen «8» combates.

ROM del commit `58cd0f2`, compiladas desde cero. `check-campeones.py` pasa en las dos y el pack de prueba es válido.

| ROM | SHA-256 |
|---|---|
| Español | `618a5ee1aab1a48a8da3dbbda6a026656978d87f160e65b25ed1dd03efcaa756` |
| Inglés | `45cdf36b128ed6427cf4e3e424e7186c175669d15ed1ba6dfcc6aab437b6ac09` |

**Los cuatro dailies, recompilados desde cero en los dos idiomas con ese commit, salen idénticos.**

## Decisiones de la noche (parte 3)

- El equipo conserva el orden que le des entre combate y combate del Arcade.
- El mundo entero sale solo antes del primer combate. Al llegar al sitio se sigue con A.
- El VS pasa solo a los cuatro segundos o con A. Sus imágenes son las del escenario de cada región.
- En el mapa se han borrado todos los rótulos en inglés, también los de las regiones. Los puntos de los sitios del fichero no se han movido.
- Las imágenes del mapa van a 64 colores.
- La confirmación del Arcade enseña «8 RIVALES». El aviso de los créditos se ha movido a la línea del nombre.
- El sello lleva el retrato del campeón.
- La pregunta de dejarlo desde el mapa empieza en NO.
- La frase de derrota solo sale en la derrota definitiva.
- Músicas: las de Rojo Fuego (Islas Sete para el mapa, encuentro con el rival para el VS, Torre Pokémon para continuar y Hall de la Fama para el sello).
- En la Cueva Meteoro y en la Torre Hojalata algunos Pokémon del rival quedan sobre casillas que no se pisan; se ven bien.
- La pregunta de dejar el Arcade empieza en NO también desde la pausa.
- La Columna Lanza se juega más abajo, entre dos columnas.
- «Volver a la batalla» en la mochila: con «el combate» quedaría «a el».

### Arreglos tras la revisión de la parte 3

- Diálogos cortados por la derecha: el compilador leía mal los anchos de la «l», la «n» y la «p». La compilación falla ya si una línea pasa de 208 px. Ninguna frase ha cambiado.
- Mapa: sin fogonazo blanco al cambiar de distancia (queda como mucho un fotograma oscuro) y sin parpadeo de las caras tras el aviso.
- Menú en español, pregunta de salir sobre el mapa, rótulo del sitio, filetes del sello, mochila en español, texto de salir en inglés y guion bajo de `Cesare_CBass`.
- Torre Hojalata, cueva y Columna Lanza: Pokémon recolocados.
- Comprobado jugando en los dos idiomas. Las 41 frases de la lista de la revisión, medidas en pantalla.
- Las ROM de `build/campeones/` y los SHA-256 de arriba son anteriores a estos arreglos: se rehacen al cerrar la parte 4.

## Parte 4: cómo está hecho el paso 1

- `scripts/escenarios.py` convierte los once mapas nuevos. Recorta cada uno a su zona, tapa lo que estorba (la mesa del despacho, las macetas de Trigal y las rocas de Arrecípolis) y deja pisable solo la zona. El agua no se pisa, tampoco la de la orilla. Donde la cámara enseñaba negro fuera del mapa (gimnasio de Azul, despacho de Giovanni y gimnasio de Plubio) se ha alargado el mapa con casillas que no se pisan.
- El primario propio, que no se había usado, lo llevan cuatro: el despacho, la Guarida Dragón, Ciudad Endrino y Pueblo Caelestis. Funciona.
- Animaciones: el agua de la Guarida Dragón y de la playa, la lava de Endrino y las cascadas de Arrecípolis. El Lago Veraz se queda fijo: su agua no usa cuadros animados.
- `ROOMS`, en `salas.py`: una fila por escenario y `ARCADE_ARENAS` con el de cada campeón. Las coordenadas van en las del mapa original.
- VS: un fondo por campeón (`scripts/vs.py`, a mano). Se ve la franja central de cada uno, detrás del entrenador.
- Créditos: una pantalla nueva con los escenarios, y `licenses.txt`.
- Capturas: [los 16 escenarios](img/campeones/parte4-escenarios.png) y [los 16 VS](img/campeones/parte4-vs.png).

**Jugado en el emulador:**

- Las 16 salas, llegando por el Arcade como primer rival (español) y como último (inglés): mapa correcto, se habla con el rival y empieza el combate.
- Las 11 salas nuevas en el Combate en los tres formatos (en el múltiple, hablando con cada uno de los dos rivales). Un combate acabado en cada sala y formato, tocando los PS.
- En las 16 salas del Arcade se ha andado casilla a casilla: se llega a todas las de la zona y a ninguna de fuera.

En Blasco e Israel algunos Pokémon del rival quedan justo fuera de la zona, sobre suelo del mapa: la comprobación automática los marca como «en pared» porque ahí no se puede andar, pero se ven bien.

## Decisiones de la noche (parte 4)

- Los escenarios al aire libre (playa, Pueblo Caelestis, Lago Veraz y Pueblo Hojaverde) se ven de día o de noche según el reloj, como la cima. Los fondos del VS son siempre de día.
- Silver: se pelea en la franja de la plataforma por delante del templo (26–36, 37–39). Más abajo los personajes quedaban tapados por el tejado.
- Plubio: los rivales en la fila 6, para que asome la tarima.
- Aura: se pelea en la arena de la playa de Calagua, con el mar de la orilla a la derecha.
- Blasco: la zona se ha movido una o dos casillas para no chocar con las paredes.
- Azul: a la derecha del gimnasio hay un muro y suelo del propio gimnasio donde antes se veía negro.
- Giovanni: los huecos negros entre despachos son ahora suelo, y la pared del fondo va de lado a lado.
- Música y fondo de combate: los del juego que más se parecen (gimnasios con el de gimnasio; Aura, Lilycove; Cintia, Fortree; Maya, Verdanturf; Israel, Littleroot). La música cambió en la [parte 7](#parte-7-músicas).

## Parte 4: arreglos tras la revisión

| Fallo | Arreglo |
|---|---|
| Con B justo en un fotograma, el mapa del Arcade no sumaba el punto de guardado | Una marca por visita al mapa: suma una vez, pase lo que pase con B y NO |
| Con el mapa quieto, cada 18 minutos volvía a sumar (el contador de fotogramas da la vuelta) | La misma marca. En las demás pantallas la vuelta solo hace que los botones tarden un instante en responder |
| En Aura se estaba de pie sobre el agua poco profunda | La zona es la arena de al lado. Ningún agua se pisa |
| Franjas negras en las salas de Azul, Giovanni y Plubio | Tapadas |
| «AL MENÚ» en Combate y Liga empezaba en SÍ | Empieza en NO en los tres modos y los dos idiomas |

Jugado en el emulador: en las salas de Azul, Giovanni, Plubio y Aura, los tres formatos, hablando con los dos rivales, con un combate acabado (tocando los PS) y andando casilla a casilla; B en los fotogramas 15 a 40 del mapa y el mapa quieto 132.000 fotogramas; las tres preguntas de dejarlo, respondiendo A sin mover y después SÍ.

## Parte 4: el aviso al launcher

- Bloque de 36 bytes en EWRAM con la firma `MUNDOCAMP-STATE1`. Detalle en [PROTOCOLO-MUNDO.md](PROTOCOLO-MUNDO.md). Código: `overlay/src/hall_of_legends_mundo.c` y `scripts/mundo.py`.
- Jugado en el emulador tocando los PS y leyendo el bloque después de cada pulsación: Arcade ganado sin perder y continuando, perdido dos veces, derrota en el último combate, cuenta agotada, dejarlo en ¿CONTINUAR?, desde el mapa y desde la pausa; Combate ganado, perdido y dejado; Liga ganada, perdida y dejada; dos partidas seguidas; reinicio por botones.
- Estado del emulador guardado en el mapa del Arcade y en la sala de la Liga, proceso cerrado, cargado en uno nuevo y partida acabada: el bloque sigue bien.

Decisiones:

- ¿CONTINUAR? y el VS cuentan como «1» (Arcade entre combates).
- Continuar tras una derrota no pasa por el mapa, así que no suma punto de guardado.
- Si se reinicia la consola los dos contadores vuelven a 0.

## Parte 4: ROM definitivas y pack de prueba

Commit `85a91bd` (con los arreglos de la revisión), compiladas desde cero en WSL con GCC 14.2.1. `check-campeones.py` pasa en las dos.

| Archivo | Bytes | SHA-256 |
|---|---|---|
| `build/campeones/rom.gba` | 33554432 | `01506ea085731342ffd95d905d83aa4aa3989cad0cadd6b0ca386d975a634c12` |
| `build/campeones/rom-en.gba` | 33554432 | `04c49cd4a7b925ffd25a903aba642e680698c0c3c0cec2c3a6e3fd0540a610dc` |
| `dist/mundodecampeones/mundodecampeones-content.zip` (0.1.0) | 19700673 | `21dc64b74334defd11ed896b3df287266ee3e49e7d583d3e4ca28961e0df94a7` |

- El pack pasa `verify-pack.sh`. No está publicado ni en el repo (`dist/` está ignorado).
- **Los cuatro dailies, recompilados desde cero en los dos idiomas con ese commit, salen idénticos.** El banco dorado por muestra lo pasa la CI.
- Con estas ROM se han vuelto a jugar las 16 salas del Arcade en los dos idiomas (en español como primer rival, en inglés como último), hasta el inicio del combate. Las capturas de los 16 escenarios se han hecho con ellas, con el reloj del emulador puesto de día.
- El Arcade entero y la Liga se jugaron con las ROM anteriores a los arreglos (`f70e831`).

Sin comprobar: consola real, la dificultad jugando de verdad y el launcher.

**Jugado después con estas mismas ROM**, tocando los PS: un Arcade entero en español (Red, sin perder, sello de oro), otro en inglés (Helio, una derrota y continuar, sello de plata), una Liga individual en español y una múltiple en inglés. Todo bien, con los rivales, equipos y objetos de la Liga comprobados sala por sala.
