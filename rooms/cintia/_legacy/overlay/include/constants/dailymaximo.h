#ifndef GUARD_CONSTANTS_DAILYMAXIMO_H
#define GUARD_CONSTANTS_DAILYMAXIMO_H

enum {
    DAILYMAX_PHASE_EXPLORING,
    DAILYMAX_PHASE_BATTLE,
    DAILYMAX_PHASE_RESULT,
    DAILYMAX_PHASE_FINISHED,
};

enum {
    DAILYMAX_RESULT_NONE,
    DAILYMAX_RESULT_WON,
    DAILYMAX_RESULT_LOST,
};

// Modo de la room, en gDailyMaxRomConfig.padding[0] (lo escribe el cliente). Cualquier valor distinto de 1 = daily.
// La ROM devuelve el modo que ha usado en el bloque de estado (DAILYMAX-STATUS1), offset 22.
#define DAILYMAX_MODE_DAILY   0
#define DAILYMAX_MODE_LLORON  1
// Sal con la que se deriva la semilla de equipo del modo llorón: MixSeed(semillaDelDia ^ sal).
#define DAILYMAX_LLORON_SEED_SALT 0x4C4C4F52u

// Fondo de combate del evento especial (entrenador TRAINER_DAILYMAX_SPECIAL, id 639 en scripts/patch-dailymaximo-hooks.py):
// UN solo valor, fácil de cambiar. Tiene que ser un entorno con gráficos
// (BATTLE_ENVIRONMENT_SIDNEY, _PHOEBE, _CAVE, _GROUDON, ...); los que dicen «not fully implemented» en battle.h no valen.
#define DAILYMAX_SPECIAL_BATTLE_ENVIRONMENT  BATTLE_ENVIRONMENT_PHOEBE

// Reserved seed bit for optional challenge status (off in v1; see docs/status-al-entrar.md).
#define DAILYMAX_SEED_STATUS_BIT 0x100

// ROM DE PRUEBAS (scripts\build-wsl.ps1 -Debug). En la ROM normal vale 0 y todo lo de debajo NO se compila.
// El script de compilación lo pone a 1 solo en la copia de WSL, nunca en el repo.
#ifndef DAILYMAX_DEBUG
#define DAILYMAX_DEBUG 0
#endif

// Semillas de prueba (solo ROM de pruebas, con ?seed=NNN):
//   900001 = tu equipo es 1 Magikarp: pierdes enseguida (forzar DERROTA).
//   900002 = la rival lleva un solo Pokémon con 1 PS y dormido: ganas con cualquier golpe (forzar VICTORIA).
#define DAILYMAX_DEBUG_SEED_LOSE 900001u
#define DAILYMAX_DEBUG_SEED_WIN  900002u
// Evento especial (se juega con estas semillas sin esperar a un día de evento):
//   900003 = evento especial: ganas con cualquier golpe (rival con un Pokémon a 1 PS y dormido).
//   900004 = evento especial: pierdes enseguida (tu equipo es 1 Magikarp).
#define DAILYMAX_DEBUG_SEED_SPECIAL_WIN   900003u
#define DAILYMAX_DEBUG_SEED_SPECIAL_LOSE  900004u

#endif // GUARD_CONSTANTS_DAILYMAXIMO_H
