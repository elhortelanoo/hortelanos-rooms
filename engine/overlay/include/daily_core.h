#ifndef GUARD_DAILY_CORE_H
#define GUARD_DAILY_CORE_H

#include "global.h"
#include "dailymaximo.h"

// Núcleo común de las rooms (engine/overlay/src/daily_core.c). Lo que sigue es lo que el código de cada room
// (overlay/src/dailymaximo.c) puede pedirle al núcleo y lo que el núcleo le exige a la room.

extern struct DailyMaxRomConfig const gDailyMaxRomConfig;

// Del núcleo para la room.
u32 DailyCore_GetInjectedSeed(void);    // la semilla que inyectó el cliente en la ROM (lectura volátil)
u32 DailyCore_GetDaySeed(void);         // la semilla del día de esta partida (la del cliente; desde el título, una al azar)
u32 DailyCore_GetTeamSeed(void);        // la del generador del equipo del jugador (llorón: derivada de la del día)
u8 DailyCore_GetRequestedMode(void);    // DAILYMAX_MODE_* que pidió el cliente
u8 DailyCore_GetResult(void);           // DAILYMAX_RESULT_* de la partida
void DailyCore_SetActive(void);         // la room lo llama al preparar su partida (SetupRun)
void DailyCore_SelectBatchSeed(u32 seed, u8 mode);   // solo ROM de pruebas: pone la semilla del día de un equipo del lote

// De la room para el núcleo.
void DailyRoom_SetupRun(void);          // prepara gHoLRun (combate individual o por parejas) y llama a DailyCore_SetActive
#if DAILYMAX_DEBUG
void DailyRoom_DebugBeforeTeam(void);   // ROM de pruebas: lote de equipos y decisiones del día, antes de generar el equipo
#endif

#endif // GUARD_DAILY_CORE_H
