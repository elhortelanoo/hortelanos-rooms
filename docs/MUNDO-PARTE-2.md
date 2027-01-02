# Mundo de Campeones, parte 2: avance

Rama `mundo-parte-2` (juego) y `mundo-parte-2-web` (web). Nada publicado ni fusionado.

| Parte | Estado |
|---|---|
| A. Puente y medallas | lado del juego hecho; web en su rama |
| B. Campeones 16 a 19 | lado del juego hecho y probado (pack 0.2.0 en local) |
| C. El número 20 | lado del juego hecho y probado (pack 0.2.0 en local) |
| D. Álbum y web | programada en la web; pasada de pruebas a medias |
| E. Récords | sin empezar |

## Por dónde va y qué toca después (2 de enero de 2027, 12:30, corte para reiniciar el PC)

Hecho: A, B y C cerradas en los dos lados. D programada en `mundo-parte-2-web` (`b0c0c30`), con CI en verde.
La D no está cerrada: su pasada completa se cortó a propósito con 61 de 89 casos pasados y 0 fallos. Entre los 61 están todos los de Mundo de Campeones. Faltan 28: partidas a medias de los dailies.

Toca, en orden:

1. Terminar la pasada de la D. En el worktree de la web, la misma orden sigue donde iba (`<D>` = `C:\Users\Javier\AppData\Local\Temp\claude\s\170127113613\scratchpad\d`):

       node scripts/pasada-completa.mjs --commit b0c0c30 --pack <D>\pack.zip --elf <D>\elf\rom.elf --out <D>\pasada

   Si Windows ha vaciado la carpeta temporal: el pack es `dist/mundodecampeones/mundodecampeones-content.zip` (SHA `7e8f8403…`), y los ELF, registros y resultados están copiados en `build/pasada-d/` de este worktree (fuera de git). Con una carpeta nueva, `--solo` admite solo los casos que faltan.
2. Revisar el cambio y las capturas `d-` de la D, que aún no ha revisado nadie más que quien la programó, y cerrarla.
3. Parte E (récords), en su rama `mundo-parte-2-records`, sobre el último commit de la D y con su propia PR en borrador. El plan está en `build/plan-de.md`.
4. Traer lo último de `main` y de `web`, resolver choques y repetir las pruebas de lo mezclado, incluidos los cuatro dailies.
5. Revisión de todos los cambios de principio a fin, como si fueran de otra persona, y corregir.
6. Poner al día las descripciones de las PR (juego #18, web #78; borradores en `build/pasada-d/pr-*.md`), con la CI en verde.
7. Escribir `docs/PUBLICAR-MUNDO-PARTE-2.md`: servidor, juego y web, en ese orden, y la vuelta atrás.
8. Informe en `C:\Users\Javier\Downloads\mundo-parte-2-informe.md`.

**No apagar el PC**, ni al terminar: Javier lo ha anulado el 2 de enero de 2027.

Para el informe: la espalda del número 20 no tiene autor en los créditos; en español, los combates múltiples muestran «sent out» en inglés (ya en la 0.1.5); nadie ha escuchado las músicas nuevas.

## Contrato de la parte A entre juego y web

### Configuración en la ROM, `MUNDOCAMP-CONF01` (32 bytes, little-endian, alineado a 4, una sola vez)

| Byte | Tipo | Qué es | ROM sin tocar |
|---|---|---|---|
| 0–15 | texto | firma, sin cero final | |
| 16 | u32 | versión | 1 |
| 20 | u32 | sellos dorados, un bit por número (0–20) | 0 |
| 24 | u32 | desbloqueos ya anunciados, un bit por número | 0 |
| 28 | u32 | número de partida que se retoma con una derrota | 0 |

- La web la escribe sobre una copia, después de calcular `romSha` y antes de lanzar.
- El último campo solo se rellena al retomar un guardado marcado, con el número de partida que trae ese guardado. Si el estado no llega a cargarse, hay que reiniciar el emulador con ese campo a 0: el contador de partidas empieza de nuevo y podría coincidir.
- El juego trata esa partida como continuada: sello plateado y sin otro continuar. La web lo comprueba además por su cuenta.

### Estado, `MUNDOCAMP-STATE1` versión 2 (44 bytes)

Bytes 0–24 y 28–35 como en la versión 1. Byte 25: derrota. 26: último anunciado, 255 si ninguno. 27: 0. 36 u16: turnos. 38 u16: debilitados. 40 u32: 0. Turnos = suma de `battleTurnCounter` tal como lo deja el motor, igual para todos.

### Direcciones de memoria en el pack

- `symbols/mundo.json` (español) y `symbols/mundo-en.json`. En el manifiesto: `symbols` arriba y `locales.en.symbols`.
- Salen del ELF en cada compilación. Direcciones finales, no base más desplazamiento:

```json
{ "format": "mundo-v1", "romSha256": "…",
  "addresses": { "mundo": 0, "frame": 0, "heldKeys": 0, "inBattle": 0, "mainFunc": 0, "choose": 0, "chosen": 0,
                 "turn": 0, "rng": 0, "battleMons": 0, "outcome": 0 } }
```

- `mundo` = `gHoLMundo`; `frame` = `gMain.vblankCounter2`; `heldKeys` = `gMain.heldKeysRaw`; `inBattle` = byte de `gMain` con ese bit (máscara 2); `mainFunc` = `gBattleMainFunc`; `choose` y `chosen` = `HandleTurnActionSelectionState` y `SetActionsAndBattlersTurnOrder`, con el bit Thumb; `turn` = `gBattleResults.battleTurnCounter`; `rng` = `gRngValue`.
- La web compara `romSha256` con la ROM descargada. Si no cuadra o falta, no se puede retomar a medias.

### Marca de la partida en la web

- Cada partida lleva un identificador propio de la web; el número del juego se repite al reiniciar.
- La marca se escribe de forma síncrona en localStorage y también en IndexedDB, y se arrastra en todos los guardados siguientes. Vale la más grave de las dos.
- `lost`: byte 25 a 1, o combate ya jugado (elegida la primera acción) que no se puede retomar. Da sello plateado, o ninguna medalla.
- `reopened`: se cerró después de empezar un combate y antes del siguiente punto de guardado. Puede dar sello, nunca récord.

## Lado del juego de la parte A (hecho)

- `MUNDOCAMP-CONF01`, estado versión 2, desbloqueos en RAM y `symbols/` según el contrato de arriba; detalle en `docs/PROTOCOLO-MUNDO.md`.
- Sin cambios en `engine/`: los ganchos están en `rooms/campeones/scripts/mundo.py`.
- Con cero dorados, 46 pantallas comparadas píxel a píxel con la 0.1.5 en cada idioma (con la misma semilla): iguales.
- En este juego no se puede huir ni rendirse contra un entrenador: el gancho de rendición está puesto pero no se puede probar.
- Últimos a la vez: Explosión, retroceso y Vidasfera dan empate (derrota); veneno y arena los resuelve el más rápido, y si cae antes el rival la victoria es tuya y el byte 25 se queda a 0.
- Las pruebas en emulador se han hecho con un arnés de libmgba sin ventanas, fuera del repositorio.

### Con `main` traído (0.1.5 publicada, `d05715e`)

Fusión `e063ef4`. Pack 0.2.0 solo en local.

| Archivo | SHA-256 |
|---|---|
| `build/campeones/rom.gba` | `89414fc5d63bdd59ecdd31b2aaa90fcc26df6b7f126b0fb16e83ae1d59e5dfa1` |
| `build/campeones/rom-en.gba` | `4ad608ed30e19429532341186f94f94dfd98c92e87efeab48b5f9914aed6e28c` |
| `dist/mundodecampeones/mundodecampeones-content.zip` | `5a5626083d9fea87c67a16a2f362559c85ec6b262098fad90da1afe0f5a8d108` |

- Libre: ROM 12.984.208 bytes (es) y 13.015.760 (en); EWRAM 33.248; IWRAM 4.920.
- Referencia compilada desde `origin/main`: la inglesa es la publicada (`36585ec0…`); la castellana (`e344d2df…`) no es la publicada (`b2ca3467…`), como ya explica `MUNDO-DE-CAMPEONES.md` (nombres de objetos).
- Contra esa referencia, con cero dorados y la misma semilla: 46 pantallas iguales en cada idioma.
- Los cuatro daily, en los dos idiomas, dan la misma ROM desde `origin/main` que desde esta rama.
- Una derrota de Liga en inglés: byte 25 a 0 hasta la sexta caída y a 1 en ese fotograma.
- Una pasada de prueba en inglés perdió el séptimo combate con los rivales a 1 PS: sin causa confirmada (18 combates repetidos, todos ganados).

## Lado del juego de la parte B (hecho)

Campeones 16 a 19 en los tres modos, con sus escenarios, músicas, dibujos, segunda página de selección, mapa del Arcade, pantalla de quien se une, créditos y licencias. Sin cambios en `engine/` ni en los dailies. Con 16 desbloqueados no cambia ninguna pantalla.

### Lo que tiene que saber la web

- El byte 26 se escribe ya: al cerrar cada pantalla de quien se une, de uno en uno (detalle en `docs/PROTOCOLO-MUNDO.md`). La web no lo ha visto llegar nunca: hay que probarlo con este pack.
- Los anunciados que la web ponga en la configuración no vuelven a salir.

### Decisiones

- El Rocío Bondad sigue las reglas de 4.ª generación, solo en esta sala.
- «?» solo en la página 1; sortea entre todos los desbloqueados.
- Mapa del Arcade con 17 o más: diez por fila a 19 px, la segunda centrada.
- La página nueva de créditos solo sale con más de 16 desbloqueados.

### Cómo se ha probado

Arnés de libmgba sin ventanas, fuera del repositorio. Los desbloqueos se ponen por la configuración de la ROM, como la web.

- **Sorteos:** con 0, 15, 16, 17, 18, 19 y 20 dorados y en los dos idiomas, 1.000 llamadas a cada función de sorteo de la ROM (Arcade, sala, «?» y Liga): ningún bloqueado ni su sala, y todos los desbloqueados salen.
- **Píxeles:** 57 pantallas iguales a las de la 0.1.5 con 0 y con 15 dorados, en los dos idiomas, con la misma semilla.
- **Cadena:** jugada entera en una sesión en cada idioma (del sello que abre el 16 al 19 ganado), y una partida guardada antes y retomada en otro proceso. Los combates se ganan dejando a los rivales con 1 PS.
- **Plateado, salir en «¿CONTINUAR?» y retomada marcada** con 17: no desbloquean.
- **Frases:** 82 cajas de escenas, 360 cruces y 20 generales de cada ROM, iguales a sus datos.
- **Modos y formatos:** los cuatro nuevos como jugador y rival en Combate y Liga (tres formatos) y en el Arcade, hasta el primer turno. Como rivales del Arcade, forzando el primer rival en memoria.
- **Escenarios:** pisadas todas las casillas alcanzables de los cuatro y comparadas con `map.bin` (la sala, forzada).
- **Música:** picos sin saturar; el mismo turno tarda como mucho 3 fotogramas más de 670 que con las músicas de antes.

### Sin probar o pendiente

- El pack dentro del launcher o en un navegador, y en consola real.
- El efecto del Rocío Bondad dentro de un combate (solo está leída la opción compilada).
- Los cruces no se han visto en pantalla uno a uno; están comparados en la ROM.
- Ya pasaba en la 0.1.5: en la ROM castellana, en un múltiple, el aviso de que salen los dos rivales sigue en inglés («sent out»).

### Pack de la parte B

0.2.0, solo en local, desde `87eff6c` con compilación limpia.

| Archivo | SHA-256 |
|---|---|
| `build/campeones/rom.gba` | `6bf828bf8ea8f7af1e57373fa877b294569b069e8d587a0590d60001909b4379` |
| `build/campeones/rom-en.gba` | `92bb32744da7626928eebea0e7f6b32ee9b97d9dfc67d2fd353b83510eb7b8c5` |
| `dist/mundodecampeones/mundodecampeones-content.zip` | `b87b3b274ed3466aac46b05ba2c03ee4d29e4aaf6e96609769ab98c89a995169` |

- Libre: ROM 12.629.224 bytes (es) y 12.660.248 (en); EWRAM 33.248; IWRAM 4.920.
- `verify-pack.sh`, `verify-free-pack.mjs`, `test_mundo_pack.mjs`, `test_pack_manifest.mjs` y `check-campeones.py` (20 equipos) pasan.

## Lado del juego de la parte C (hecho)

El número 20: solo como jugador, solo en el Arcade, con los dorados 0–19. Sin cambios en `engine/`.

- Aparece en la segunda página al elegir tu campeón para el Arcade. Con 19 dorados o menos no hay nada suyo a la vista. No sale en «?», ni como rival o compañero, ni en Combate ni en la Liga.
- Su pantalla de quien se une sale al ganar el dorado del 19, y también a quien llega con los 20 ganados.
- Forma su equipo antes de empezar: campeón y uno de sus seis Pokémon, seis veces, con objeto, habilidad y ataques a la vista. No se repite especie (cuenta la especie base), sí objetos y legendarios. B deshace el último. El equipo se recuerda hasta cerrar el juego.
- No tiene sitio en el mapa ni escenario propio: su primer viaje empieza en el primer rival y su mitad del VS es un recorte del campamento.

### Lo que tiene que saber la web

- Estado: «tu campeón» puede ser 20; byte 26 puede ser 20; dorado en el bit 20. No hay medalla de Liga para él.
- Caras del 16 al 20 (24 × 32, del propio juego) y sus nombres en los dos idiomas: `build/caras/` del worktree, fuera de git.

### Pulsaciones

Desde su casilla: 1 para entrar, 12 para seis Pokémon del mismo campeón y 1 en EMPEZAR (14 en total), más las de mover el cursor. Con el equipo recordado, 2.

### Cómo se ha probado

- Los 120 Pokémon creados por la función de la ROM, dato a dato contra `equipos.party` (especie, objeto, habilidad, naturaleza, sexo marcado, variocolor, nivel, amistad, ataques, EV, IV y dueño).
- Partida entera en la ROM: equipo, cambio de orden en la sala, estado a mitad de combate y en el mapa cargado en otro proceso, perder y continuar (sello plateado) y otra sin perder (dorado, bit 20). Los combates se ganan dejando a los rivales con 1 PS.
- Seis legendarios, seis con el mismo objeto, especie repetida rechazada y deshacer.
- Las pruebas se hacen solo con botones: el mando táctil de la web no se ha probado.
- Ningún equipo tiene dos formas de una misma especie: esa regla está solo leída.

### Pack de la parte C

0.2.0, solo en local, desde `31248e7` con compilación limpia. Los cuatro dailies, en los dos idiomas, salen idénticos a los de `main`.

| Archivo | SHA-256 |
|---|---|
| `build/campeones/rom.gba` | `106fb443738819bbbe56a4e77cfa8a07b0f2db3757effdcbf59ea474bb7130c6` |
| `build/campeones/rom-en.gba` | `cb5304fc47d906867676ac05144c8245f5d01d8330cd4a30a0e86629d126ae2c` |
| `dist/mundodecampeones/mundodecampeones-content.zip` | `7e8f8403b7f52ad9375874e807e85edd5962b6372ec2e4bee5a79a2bb9463e2f` |

- Libre: ROM 12.581.968 bytes (es) y 12.612.976 (en); EWRAM 33.204; IWRAM 4.920.
- `verify-pack.sh`, `verify-free-pack.mjs`, `test_mundo_pack.mjs`, `test_pack_manifest.mjs` y `check-campeones.py` pasan.
