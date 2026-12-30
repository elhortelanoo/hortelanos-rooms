# Mundo de Campeones: avance

Juego aparte de los dailies: eliges campeón y peleas contra otros. Parte de Hall of Legends, de [amoi-builds](https://github.com/amoi-builds/halloflegends), con su permiso. Rama `mundo-de-campeones`, desde `bd7efc0`.

| Paso | Estado |
|---|---|
| 1. Que compile sin daily | Compila y arranca en los dos idiomas. **Pendiente del visto bueno de Javier** |
| 2. Arranque y reglas de 4.ª generación | Sin empezar |
| 3. 16 campeones | Sin empezar |
| 4. Menús | Sin empezar |
| 5. Español e inglés | Sin empezar |
| 6. Pack y créditos | Sin empezar |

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
