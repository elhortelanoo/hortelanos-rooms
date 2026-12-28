#ifndef GUARD_FR_AI_H
#define GUARD_FR_AI_H

// IA de Rojo Fuego para combates individuales contra entrenadores. La activa engine/hooks/mods/firered_ai.py.

struct FrAiHistory
{
    u16 usedMoves[8];   // Últimos movimientos del jugador, como el original: no se borran al cambiar de Pokémon.
    u8 ability;         // Última habilidad del jugador que se ha visto.
    u8 itemEffect;      // Efecto (numeración de Rojo Fuego) del último objeto del jugador que se ha visto.
};

extern struct FrAiHistory gFrAiHistory;
extern u16 gFrAiTurnRandom;

bool32 FrAi_IsActive(enum BattlerId battler);
void FrAi_ResetHistory(void);
void FrAi_StartTurn(void);
void FrAi_RecordAbility(enum BattlerId battler, enum Ability ability);
void FrAi_RecordItemEffect(enum BattlerId battler, enum HoldEffect holdEffect);
bool32 FrAi_TrySwitch(enum BattlerId battler);
u32 FrAi_ChooseMove(enum BattlerId battler);
u32 FrAi_ChooseMon(enum BattlerId battler);

#endif // GUARD_FR_AI_H
