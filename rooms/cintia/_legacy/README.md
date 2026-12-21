# Daily Cintia

Un combate de Pokémon cada día contra **CINTIA** en la sala de Agatha. Recibes seis Pokémon aleatorios de nivel 100 de las cuatro primeras generaciones (493 especies). Quienes juegan en la misma fecha reciben el mismo equipo y se enfrentan al mismo equipo de CINTIA, uno de sus tres equipos según la semilla. Tú controlas a los seis Pokémon y tienes un intento diario.

**Juega en Hortelano’s Daily.** Abre el lanzador y selecciona el cartucho **Daily Cintia**. El lanzador descarga el contenido oficial en el primer arranque. Puedes consultar los equipos de días anteriores y volver a jugar esos combates en práctica, sin gastar el intento de hoy. El ranking de CINTIA sigue pendiente.

[ZIP portable para Windows x64](https://github.com/unaisdev/hortelanos-daily/releases/download/v2.2.3/Hortelanos.Daily_2.2.3_x64-portable.zip) · [Lanzador para Windows, Linux y macOS](https://github.com/unaisdev/hortelanos-daily/releases/latest) · [Pack oficial de Daily Cintia](https://github.com/elhortelanoo/dailycintia-content/releases/latest)

El juego está en **castellano de España**. Se construye sobre Hall of Legends y pokeemerald-expansion. Los combates los resuelve el motor de la ROM de Game Boy Advance, ejecutada con mGBA. [Hall of Legends](https://github.com/amoi-builds/halloflegends) · [pokeemerald-expansion](https://github.com/rh-hideout/pokeemerald-expansion) · [mGBA](https://github.com/mgba-emu/mgba)

- [Inicio rápido](#inicio-rápido)
- [Cómo funciona](#cómo-funciona)
- [Generación del equipo](#generación-del-equipo)
- [Equipos rivales](#equipos-rivales)
- [Flujo de desarrollo](#flujo-de-desarrollo)
- [Pruebas y depuración](#pruebas-y-depuración)
- [Jugar en local](#jugar-en-local)
- [Publicación del pack](#publicación-del-pack)
- [Créditos y licencias](#créditos-y-licencias)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Estructura del repositorio](#estructura-del-repositorio)

## Inicio rápido

### macOS

Para compilar necesitas Git, Python 3 y las herramientas de línea de comandos de Xcode (`xcode-select --install`). El script prepara el compilador ARM, GNU Make y libpng en `.toolchain/`, tanto en Intel como en Apple Silicon. Puedes construir la ROM desde el código fuente sin aportar una ROM comercial.

```sh
bash scripts/play.sh
```

El script prepara el árbol, compila la ROM, descarga el emulador y sirve el juego en `http://localhost:8080`. Con Node.js también puedes ejecutar el proceso paso a paso.

```sh
bash scripts/setup-macos.sh
bash scripts/get-expansion.sh
bash scripts/fetch-vendor.sh
bash scripts/build.sh
node scripts/serve.mjs
```

### Windows con WSL

Prepara Ubuntu en WSL con el compilador ARM y las dependencias del motor. El script sincroniza las fuentes con el árbol de compilación de WSL y copia los resultados al repositorio de Windows.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1
node scripts/serve.mjs
```

Puedes añadir `-Clean` para reconstruir desde cero o `-Debug` para generar una ROM de pruebas independiente. La compilación normal deja `web/game/dailymaximo.gba.gz` y `web/game/BUILD-INFO.txt`, con la versión de las fuentes y la huella de la ROM.

### Linux o Docker Desktop en Windows

En Linux, instala Python 3, GNU Make, el compilador ARM y las dependencias que indica la expansión. Después ejecuta `bash scripts/play.sh`. En Windows, con Docker Desktop, prepara primero el árbol con `bash scripts/get-expansion.sh`, compila con `bash scripts/_docker_build.sh` y descarga el emulador con `bash scripts/fetch-vendor.sh`. Puedes servir el resultado con `node scripts/serve.mjs`. [Dependencias de pokeemerald-expansion](https://github.com/rh-hideout/pokeemerald-expansion/blob/8fb02c6f2b81271e795d3f6aca61733fec739016/INSTALL.md)

## Cómo funciona

```text
pokeemerald-expansion + Hall of Legends + overlay + traducción al castellano
  → compilación FireRed → pokefirered.gba → dailymaximo.gba.gz
  → el cliente inyecta la semilla y el récord → Nostalgist.js y mGBA
  → el cliente lee el estado de la ROM en RAM → actualiza el historial
```

Emular la GBA conserva el motor de combate, las animaciones, el sonido y el código que usa el hardware de la consola. Nostalgist.js carga la ROM como bytes, envía los controles a mGBA y permite al cliente leer su memoria. El núcleo de mGBA funciona con su BIOS integrada y los archivos se pueden servir desde un servidor web estático. [Nostalgist.js](https://github.com/arianrhodsandlot/nostalgist) · [Licencias del reproductor](web/licenses.txt)

### El reto diario

- **Fecha y semilla.** El cliente calcula un hash FNV-1a de `dailycintia:AAAA-MM-DD` usando el día local. La ROM mezcla la semilla para elegir uno de los tres equipos de CINTIA. El mismo equipo puede repetirse varios días seguidos.
- **De la aplicación a la ROM.** `gDailyMaxRomConfig` contiene la firma `DAILYMAX-CONF-V1`, la semilla, las victorias y combates acumulados y un indicador de partida diaria. El cliente localiza la firma y escribe esos datos antes de arrancar.
- **De la ROM a la aplicación.** `DAILYMAX-STATUS1` identifica en RAM un bloque con la semilla, la fase (exploración, combate, resultado o final) y el desenlace. El cliente lo consulta y guarda el resultado cuando está disponible. El protocolo del lanzador es `dailymax-conf-v1+status-v1`.
- **Un intento por día.** Puedes salir antes de empezar el combate y volver con el mismo equipo. Tras comenzar, salir, recargar o reiniciar cuenta como derrota. Al terminar la escena final, la aplicación muestra el resultado y la cuenta atrás para el próximo reto.
- **Estadísticas.** Se registran victorias, derrotas, racha de victorias y racha diaria, con la clave `hortelano:dailycintia:stats`. En el lanzador las estadísticas de CINTIA tienen su propio almacenamiento, separado del de los demás juegos. Saltarse un día interrumpe las rachas.
- **Archivo y práctica.** El archivo del lanzador permite ver los Pokémon, sus movimientos y sus estadísticas para fechas anteriores. El modo práctica usa la semilla de la fecha elegida y no registra el resultado. En la web local, `?seed=9`, `?seed=1` y `?seed=4` abren una práctica contra los equipos 1, 2 y 3 de CINTIA.

### Recorrido y código

| Paso | Código |
| --- | --- |
| Con semilla, la ROM entra desde la pantalla de copyright. Sin semilla, pulsa Inicio en el título. | `CB2_DailyMax_StartFromCopyright` y `CB2_DailyMax_StartFromTitle` en [dailymaximo.c](overlay/src/dailymaximo.c). |
| Se crea al jugador HORTE, con texto rápido y estilo de combate fijo de partida, y se genera su equipo. | [dailymaximo.c](overlay/src/dailymaximo.c) y [dailymaximo_team.c](overlay/src/dailymaximo_team.c). |
| Entras en la sala de Agatha. Al hablar con CINTIA, saluda y empieza el combate. | [Escena de la sala](overlay/data/dailymax_agatha.inc) y [textos](overlay/include/dailymax_texts.h). |
| Empieza el combate individual contra el equipo de CINTIA que toca. El jugador controla a sus seis Pokémon y elige también los relevos. | [Equipos](overlay/data/dailymax_rivals.party) y [ganchos del motor](scripts/patch-dailymaximo-hooks.py). |
| La escena registra el resultado, muestra el mensaje final y funde a negro. El cliente vuelve a la pantalla del reto. | [Escena de la sala](overlay/data/dailymax_agatha.inc), [lectura de RAM](web/game-link.js) y [cliente web](web/app.js). |

Se aplican las mecánicas de **cuarta generación** (`GEN_LATEST` fijado en `GEN_4` por [patch-dailymaximo-hooks.py](scripts/patch-dailymaximo-hooks.py)): cada movimiento es físico o especial por sí mismo, no por su tipo, y los críticos infligen el doble de daño. Las sustituciones tras un KO pueden entrar durante el turno. [Mecánicas de ataques múltiples](docs/informe-movimientos-multiples.md) (auditoría heredada de Daily Steven, de 3.ª generación)

## Modos

El pack declara dos modos, **daily** y **llorón**, que se eligen desde el lanzador. Tienes una partida al día en cada uno. El combate y el equipo de CINTIA son los mismos; cambia el equipo del jugador. En el modo llorón el equipo tiene una suma de estadísticas base de 2800 o más, IV 31, una naturaleza que no baja su estadística buena y ataques que le sacan partido (al menos dos de la categoría buena cuando existen). El modo llorón guarda su propio historial y no cuenta para el ranking, las rachas ni las estadísticas. El daily no cambia. [Pruebas de los modos](tests/teams/test_modo_lloron.py)

## Generación del equipo

El generador vive en [dailymaximo_team.c](overlay/src/dailymaximo_team.c). Tiene su propio estado aleatorio, por lo que una misma semilla genera el mismo equipo con la misma versión de la ROM.

- **Especies.** Elige seis especies distintas entre las 493 de las generaciones I a IV, sin formas alternativas. El objetivo es una suma de estadísticas base de **2700 o más**. Si se agota el límite de 1000 intentos, conserva el equipo de mayor suma encontrado.
- **Legendarios y singulares.** Son 34: los 21 de 1.ª a 3.ª gen, los números 480-488 y 490-493 (Phione no cuenta). El sorteo se hace antes de seleccionar el resto del equipo. Uno de cada ocho equipos lleva uno, situado en un hueco aleatorio.
- **Movimientos.** Escoge hasta cuatro movimientos distintos entre los que la propia especie aprende por nivel o con las 92 MT y 8 MO de Pokémon Platino, sin heredar los de sus preevoluciones. Si la especie puede aprender un movimiento de daño, recibe al menos uno. Las especies con un repertorio corto reciben los disponibles. Los movimientos de huevo y de tutor quedan fuera del sorteo. Los datos salen de pret/pokeplatinum ([herramienta](tools/platinum_reference.py), [referencia](tests/reference/platinum_learnsets.json)).
- **Nivel, IV y EV.** Todos salen al nivel 100, con personalidad aleatoria e IV de 25 a 31. Se asignan 252 EV a cada una de sus dos estadísticas base útiles más altas, y los 6 restantes a PS o a la tercera si PS ya es una de las dos primeras. Ataque y Ataque Especial solo compiten por los EV si algún movimiento usa esa estadística según su categoría. Cuentan los de potencia variable (Giro Bola, Retribución…); no cuentan los de daño fijo, los que dejan KO de un golpe, los contraataques ni Paliza. La personalidad da la naturaleza, el género y la habilidad que correspondan, y admite Pokémon variocolor.
- **Objetos.** Cada Pokémon lleva un objeto de una lista fija de 24 (Restos, Cinta Elección, Vidasfera, Banda Aguante, bayas…), un potenciador del tipo de alguno de sus ataques, Cinta Fuerte si tiene algún ataque físico o Gafas Especiales si tiene alguno especial. Poder Oculto y Don Natural no piden potenciador.
- **Validación.** El motor comprueba nivel, PS, movimientos distintos y PP. Si se agotan los reintentos de un Pokémon, se aplica el repertorio inicial del motor para su nivel.

El mínimo de 2700 permite que una especie débil aparezca acompañada de otras que compensen la suma. En una simulación de 100.000 equipos la mediana es **2785** y el 17,9 % lleva algún Pokémon con menos de 300 de base ([simulación](docs/simulacion-bst.md)). El BST mide estadísticas base. La cobertura de tipos, la velocidad, los objetos y las combinaciones disponibles también influyen en cada enfrentamiento. El sorteo puede dar combinaciones poco cómodas, como una Cinta Elección junto a varios movimientos de estado.

### Consultar el equipo diario en macOS

Después de preparar el toolchain y el árbol, instala [mGBA 0.10.5 universal](https://mgba.io/downloads.html) en `.toolchain/mGBA.app` y ejecuta `bash scripts/build-debug-macos.sh`. Este comando compila y guarda la ROM de depuración y sus símbolos, y después restaura la ROM normal para jugar. A partir de ahí, `bash scripts/daily-team.sh` imprime la ficha completa del equipo generado para la fecha local. También acepta una fecha concreta, por ejemplo `bash scripts/daily-team.sh 2026-11-27`. El volcado usa mGBA/GDB y no cambia el resultado diario ni las estadísticas del juego.

## Equipos rivales

CINTIA lleva seis Pokémon de nivel 100 en un combate individual. Cada día toca uno de sus tres equipos, el mismo para todo el mundo. El primero de la lista abre el combate. Los movimientos, naturalezas, habilidades, EV e IV están definidos en [dailymax_rivals.party](overlay/data/dailymax_rivals.party).

| Equipo | Pokémon y objeto |
| --- | --- |
| 1 (Diamante/Perla) | Spiritomb (Tabla Terror), Roserade (Banda Aguante), Gastrodon (Restos), Lucario (Vidasfera), Milotic (Gafas Elección), Garchomp (Baya Ziuela) |
| 2 (Platino) | Spiritomb (Restos), Roserade (Lodo Negro), Lucario (Banda Aguante), Togekiss (Baya Ziuela), Milotic (Vidasfera), Garchomp (Pañuelo Elección) |
| 3 (nuevo) | Spiritomb (Restos), Porygon-Z (Vidasfera), Glaceon (Gafas Elección), Togekiss (Baya Ziuela), Lucario (Pañuelo Elección), Garchomp (Baya Anjiro) |

Los IV por debajo de 31 fijan el tipo de Poder Oculto. Para probar un equipo en local, usa `?seed=9` (equipo 1), `?seed=1` (equipo 2) o `?seed=4` (equipo 3).

Los tres equipos de CINTIA usan estas banderas de IA: `Basic Trainer`, `Omniscient`, `Smart Switching`, `Smart Mon Choices`, `PP Stall Prevention`, `Randomize Switchin` y `Prediction`. No llevan `HP Aware`. La IA de CINTIA amplía los ganchos originales del motor en [patch-dailymaximo-hooks.py](scripts/patch-dailymaximo-hooks.py): por ejemplo, el relevo predicho puntúa con el daño del Pokémon que entra y Fuego Fatuo puntúa según los ataques del rival.

## Flujo de desarrollo

1. Cambia las fuentes de Daily Cintia en `overlay/`, los textos de `locale/es/` o los ganchos del motor en `scripts/patch-dailymaximo-hooks.py`.
2. Si ya tienes preparado `pokeemerald-expansion/`, aplica los cambios con `bash scripts/apply-dailymaximo.sh` y compila con `bash scripts/build.sh`. En Windows puedes ejecutar de nuevo `scripts/build-wsl.ps1`.
3. Abre o recarga el servidor local. `scripts/serve.mjs` sirve el contenido con `Cache-Control: no-cache`.
4. Revisa y registra los cambios en las fuentes del repositorio. El árbol generado, la ROM comprimida y los recursos descargados se pueden reconstruir a partir de un clon limpio.

El build fija pokeemerald-expansion en `8fb02c6f2b81271e795d3f6aca61733fec739016`, aplica Hall of Legends, el contenido de Daily Cintia y la localización, y usa GCC ARM moderno. El resultado es la ROM de Daily Cintia. Puedes abrir `pokeemerald-expansion/pokefirered.gba` en mGBA y pulsar Inicio en el título si arrancas sin semilla. La página de `web/` usa HTML, CSS y módulos JavaScript sin una fase de empaquetado del frontend. [Guía de contribución y publicación](AGENTS.md)

## Pruebas y depuración

Antes de compilar, los validadores comprueban los nombres, la localización, que el contenido no pase de la cuarta generación (`scripts/check-gen4.py`) y las listas de aprendizaje. Las pruebas de mecánicas ejecutan el motor de batalla.

```sh
python3 tests/rival_distribution.py
bash scripts/run-gen3-tests.sh Gen3
bash scripts/run-gen3-tests.sh Gen4
bash scripts/verify-content.sh
```

- **Equipo de CINTIA.** La prueba usa semillas de cien años de calendario y comprueba el reparto entre los tres equipos, las rachas, la independencia del orden de consulta y que una segunda decisión por semilla no dependa de la primera. [Selección por semilla](overlay/include/dailymax_seed.h) · [Equipos](overlay/data/dailymax_rivals.party)
- **Combate.** La suite de Gen 3 cubre, entre otros casos, los ataques de área, los relevos al debilitarse un Pokémon y Carga.
- **Equipos.** `tests/teams/dump_teams.py` pide al propio juego los equipos de muchas semillas con el sistema de pruebas de la expansion, y `tests/teams/verify_teams.py` comprueba las reglas por su cuenta (necesitan el árbol y el compilador ARM en el `PATH`): `python3 tests/teams/dump_teams.py --days 3000 -o equipos.txt` y `python3 tests/teams/verify_teams.py equipos.txt --sample`. [Volcado](tests/teams/dump_teams.py) · [Validador](tests/teams/verify_teams.py)
- **Objetos, Amago y mecánicas de 4.ª.** Las pruebas «Gen4» (`overlay/test/gen4_*.c`) se lanzan con el prefijo `Gen4`.
- **Banco dorado de equipos.** `tests/golden/cintia-daily.json` y `tests/golden/cintia-lloron.json` guardan, para 365 fechas seguidas desde 2026-11-01 y en cada modo, el equipo completo del jugador (especie, movimientos, objeto, habilidad, naturaleza, IV, EV, nivel, personalidad) y las decisiones que la ROM toma con la semilla del día. `tests/teams/test_golden.py` regenera todo con la ROM de pruebas (`-Debug`) y lo compara entrada a entrada: si algo cambia, dice la fecha, el modo, el Pokémon y el campo. Es lo que garantiza que un cambio de motor deja los equipos idénticos.
  - **CI (cada PR):** muestra fija de ~20 fechas por modo repartidas por el año (con un par de días de la decisión interna marcada), más 2 fechas arrancando la partida de verdad. Workflow [Pruebas](.github/workflows/tests.yml); también corre antes de crear el borrador de un pack.
  - **Pasada completa (a mano, ~2 h):** lánzala antes de publicar un pack o de mover las rooms a otro motor: `python3 tests/teams/test_golden.py ROM-debug.gba.gz ELF --full --expansion CARPETA_pokeemerald-expansion` (ROM y ELF de `build-wsl.ps1 -Debug`; solo una mGBA a la vez). En GitHub: Actions → Pruebas → Run workflow → «completo».
  - **Regenerar** (`--regenerar`) solo cuando un cambio de equipos es intencionado, en su propia PR y explicado.
  - En CI también corren las pruebas `Gen4` y `verify_teams.py` (400 días).
- **Ciclo web.** `tests/web/cycle.mjs` comprueba el arranque, el resultado y el bloqueo del reto hasta el día siguiente en Chrome. Usa Node.js con WebSocket y, si Chrome está en otra ruta, configura la variable `CHROME`. [Prueba de navegador](tests/web/cycle.mjs)

En Windows, `powershell -ExecutionPolicy Bypass -File scripts\build-wsl.ps1 -Debug` genera `web/game/dailymaximo-debug.gba.gz`. Con el servidor en marcha, añade `?debug=1&seed=900001` para la derrota preparada (tu equipo es un solo Magikarp, contra el equipo 1) o `?debug=1&seed=900002` para la victoria preparada (CINTIA con un solo Pokémon a 1 PS, equipo 3). Añade `&daily=1` para probar el ciclo diario. Las estadísticas de depuración tienen su propia clave y esos casos se reservan para la ROM de pruebas.

En la consola de la web local, `dailyMaximo.emulator` muestra la instancia del emulador y `dailyMaximo.stats` devuelve las estadísticas. Para reiniciar únicamente el historial de ese servidor local, puedes eliminar la clave `hortelano:dailycintia:stats` de su `localStorage`.

## Jugar en local

Después de compilar y descargar los recursos, `node scripts/serve.mjs` sirve `web/` en `http://localhost:8080`. Pasa un puerto como argumento si quieres otro, por ejemplo `node scripts/serve.mjs 3000`. El navegador guarda las estadísticas por origen, de modo que puertos o perfiles diferentes llevan historiales separados.

- `http://localhost:8080/` abre el reto diario.
- `http://localhost:8080/?seed=9` abre una práctica contra el equipo 1.
- `http://localhost:8080/?seed=1` abre una práctica contra el equipo 2.
- `http://localhost:8080/?seed=4` abre una práctica contra el equipo 3.

## Publicación del pack

1. Escribe hasta ocho viñetas en castellano en [Novedades](content/NOVEDADES.md) y comprueba que el lanzador admite el protocolo `dailymax-conf-v1+status-v1`.
2. Ejecuta manualmente el workflow **Release content pack** indicando la versión `X.Y.Z`, o crea la etiqueta `content-vX.Y.Z`. El workflow compila desde limpio, ejecuta los validadores, las pruebas de Gen 3 y Gen 4 y el banco dorado de equipos, regenera los símbolos del archivo y prepara un borrador **en dos sitios**: en `elhortelanoo/dailycintia` (privado) y en `elhortelanoo/dailycintia-content` (público, de donde lee el lanzador). Para el segundo necesita el secreto `CONTENT_REPO_TOKEN` (ver [docs/publicacion.md](docs/publicacion.md)); sin él, el workflow falla antes de compilar.
3. Verifica el ZIP, `SHA256SUMS`, el manifiesto, la correspondencia entre `archive/symbols.json` y la ROM y la compatibilidad con el lanzador. Publica **los dos borradores** una vez revisados (el del repo `dailycintia-content` es el que ven los jugadores).
4. Vacía las novedades consumidas mediante una PR normal con `scripts/clear-novedades.sh`.

Un cambio en `main` por sí solo carece de disparador de publicación. Para empaquetar en local, compila y ejecuta `VERSION=X.Y.Z bash scripts/package-content.sh`. El resultado queda en `dist/content/` e incluye `dailycintia-content.zip`, una copia versionada y `SHA256SUMS`. [Workflow oficial](.github/workflows/release-content.yml)

## Créditos y licencias

Daily Cintia es un proyecto gratuito de fans e independiente de Nintendo, Creatures Inc., GAME FREAK inc. y The Pokémon Company. Pokémon y sus nombres, personajes y contenidos pertenecen a sus titulares.

- **amoi-builds**, por el formato diario de Daily Red y Hall of Legends. [Daily Red](https://github.com/amoi-builds/dailyred) · [Hall of Legends](https://github.com/amoi-builds/halloflegends)
- **Rom Hacking Hideout y sus colaboradores**, por pokeemerald-expansion, y **pret**, por las descompilaciones de Pokémon Esmeralda y Rojo Fuego. [Créditos de la expansión](https://github.com/rh-hideout/pokeemerald-expansion/blob/8fb02c6f2b81271e795d3f6aca61733fec739016/CREDITS.md) · [pret](https://github.com/pret)
- **Acimut**, por las tablas españolas de Rojo Fuego, rama `pret_europe` en el commit `6651454608dcc61356b60c20154214d773689730`. [Origen de la localización](locale/es/SOURCE.json)
- **Sprites de Hall of Legends**, recopilados en The Spriters Resource. Ethan por FourLeafSunny, Cynthia por lichen, Silver por Nx-Kun, mufasakong y Dragoon, Dawn por Kaori y Barry por Gridiron, Eevee, Zhen Lin, pika y Pipian. [Créditos completos del pack](content/licenses.txt)
- **Nostalgist.js, RetroArch (GPL-3.0) y mGBA (MPL-2.0)**, por el reproductor y el núcleo de emulación. Los créditos de los sprites y del resto de componentes figuran en las licencias del pack. [Licencias del contenido](content/licenses.txt) · [Licencias de la web](web/licenses.txt)

## Limitaciones conocidas

- **Hora local.** El reto cambia a medianoche en cada zona horaria. Dos personas en zonas distintas pueden pasar al siguiente equipo en momentos diferentes.
- **Historial local.** Las estadísticas se guardan en el navegador o en los datos locales del lanzador y dependen del perfil. Borrar esos datos borra también el historial asociado.
- **Reinicio.** La combinación A+B+Inicio+Seleccionar se desactiva durante una partida diaria. El intento queda consumido en cuanto empieza el combate.
- **Archivo.** Se pueden consultar y repetir fechas cerradas, hasta ayer. El equipo de hoy se ve al abrir el reto. Los símbolos del archivo deben corresponder exactamente a la ROM instalada.
- **Audio.** Algunos navegadores esperan una tecla o un clic antes de permitir sonido. Las pruebas automatizadas se centran en el estado del juego y la interfaz.
- **Ranking.** El ranking de CINTIA está pendiente. Puedes jugar el reto y usar el archivo histórico.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| [overlay/](overlay/) | C del reto, tablas de aprendizaje, escena, equipos, recursos gráficos y pruebas de batalla. El código mantiene el nombre interno `dailymaximo`. |
| [locale/es/](locale/es/) | Tablas y correcciones en castellano. |
| [patches/](patches/) | Parche de Hall of Legends sobre la versión fijada de la expansión. |
| [scripts/](scripts/) | Preparación del motor, herramientas, compilación, servidor y empaquetado. |
| [web/](web/) | Reproductor web, semilla diaria, comunicación con la ROM y estadísticas. |
| [tests/](tests/) | Pruebas del reparto de equipos, de los equipos y del ciclo web. |
| [content/](content/) | Manifiesto, licencias y novedades del pack. |
| [docs/](docs/) | Especificación, revisiones y documentación técnica del reto. |
