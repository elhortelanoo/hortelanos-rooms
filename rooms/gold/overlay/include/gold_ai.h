// Lo que la IA de GOLD hace distinto de la de Rojo Fuego (elhortelanoo/dailygold 0.1.18, battle_ai_script_commands.c).
// Se incluye dentro de src/fr_ai.c (rooms/gold/hooks.py): usa sus funciones y su estado.

static bool32 HasTwoAbilitiesInFireRed(enum Species species);

// La habilidad del jugador que se ha visto o la única que puede tener su especie; si no, ninguna.
static enum Ability Gold_KnownAbility(u32 battler)
{
    enum Species species = gBattleMons[battler].species;

    if (GetBattlerSide(battler) == B_SIDE_OPPONENT)
        return gBattleMons[battler].ability;
    if (gFrAiHistory.ability != ABILITY_NONE)
        return gFrAiHistory.ability;
    return HasTwoAbilitiesInFireRed(species) ? ABILITY_NONE : gSpeciesInfo[species].abilities[0];
}

static bool32 Gold_AbilityBlocksMove(u32 move, u32 defender)
{
    u32 type = GetMove(move)->type;

    switch (Gold_KnownAbility(defender))
    {
    case ABILITY_FLASH_FIRE:
        return type == FR_TYPE(TYPE_FIRE) && !(gBattleMons[defender].status1 & STATUS1_FREEZE);
    case ABILITY_VOLT_ABSORB: // En 3.ª gen no para Onda Trueno.
        return type == FR_TYPE(TYPE_ELECTRIC) && GetMove(move)->power != 0;
    case ABILITY_WATER_ABSORB:
        return type == FR_TYPE(TYPE_WATER) && GetMove(move)->power != 0;
    case ABILITY_SOUNDPROOF:
        switch (move)
        {
        case MOVE_GROWL: case MOVE_ROAR: case MOVE_SING: case MOVE_SUPERSONIC: case MOVE_SCREECH: case MOVE_SNORE:
        case MOVE_UPROAR: case MOVE_METAL_SOUND: case MOVE_GRASS_WHISTLE: case MOVE_HYPER_VOICE:
            return TRUE;
        }
        return FALSE;
    default:
        return FALSE;
    }
}

// Tipos y habilidad: si es inmune, sAi.damage queda en cero.
static void Gold_ApplyTypeAndAbility(u32 move, u32 attacker, u32 defender)
{
    if (TypeCalc(move, attacker, defender) & RESULT_NO_EFFECT || Gold_AbilityBlocksMove(move, defender))
        sAi.damage = 0;
}

static void Gold_EstimateDamage(u32 move, u32 attacker, u32 defender)
{
    CalcDamage(move, attacker, defender);
    Gold_ApplyTypeAndAbility(move, attacker, defender);
}

// Con el azar de este turno. Solo una inmunidad da cero.
static s32 Gold_SimulatedDamage(u32 slot)
{
    s32 damage = sAi.damage * sAi.simulatedRng[slot] / 100;

    return sAi.damage != 0 && damage == 0 ? 1 : damage;
}

static bool32 Gold_TargetCanFaintUser(void)
{
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = gBattleMons[sAi.target].moves[i];

        if (move == MOVE_NONE || gBattleMons[sAi.target].pp[i] == 0 || GetMove(move)->power <= 1)
            continue;
        Gold_EstimateDamage(move, sAi.target, sAi.user);
        if (sAi.damage >= gBattleMons[sAi.user].hp)
            return TRUE;
    }
    return FALSE;
}

// Con la vida baja o ante un golpe mortal, Gyarados no pierde el turno en Danza Dragón (ni Heracross, ya subido, en
// Danza Espada) si le queda un ataque.
static bool32 Gold_ShouldAttackNow(void)
{
    const struct BattlePokemon *user = &gBattleMons[sAi.user];

    if (!(user->species == SPECIES_GYARADOS && (user->hp * 4 <= user->maxHP || Gold_TargetCanFaintUser()))
     && !(user->species == SPECIES_HERACROSS && user->statStages[STAT_ATK] > DEFAULT_STAT_STAGE && Gold_TargetCanFaintUser()))
        return FALSE;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (user->moves[i] != MOVE_NONE && user->pp[i] != 0 && sAi.score[i] > 0 && GetMove(user->moves[i])->power != 0)
            return TRUE;
    }
    return FALSE;
}

static bool32 Gold_IsStatusBlocked(void)
{
    return gBattleMons[sAi.target].status1 || gBattleMons[sAi.target].volatiles.substitute
        || GetSideStatus(sAi.target) & FR_SIDE_STATUS_SAFEGUARD;
}

// Tóxico de Umbreon, Pantalla de Luz, Deseo y Protección.
static void Gold_ScoreSupportMoves(u32 limitations)
{
    const struct BattlePokemon *user = &gBattleMons[sAi.user], *target = &gBattleMons[sAi.target];
    bool32 wishPending = gBattleStruct->wish[sAi.user].counter != 0;

    if (user->species == SPECIES_UMBREON && !Gold_IsStatusBlocked() && target->ability != ABILITY_IMMUNITY
     && !IsOfType(sAi.target, FR_TYPE(TYPE_STEEL)) && !IsOfType(sAi.target, FR_TYPE(TYPE_POISON))
     && target->hp * 4 > target->maxHP && user->hp * 2 > user->maxHP)
    {
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
        {
            if (user->moves[i] == MOVE_TOXIC && !(limitations & (1u << i)))
            {
                sAi.score[i] = 127;
                break;
            }
        }
    }
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (limitations & (1u << i))
            continue;
        if (user->moves[i] == MOVE_LIGHT_SCREEN && !(GetSideStatus(sAi.user) & FR_SIDE_STATUS_LIGHTSCREEN))
        {
            u32 revealed = gFrAiHistory.lastMoves[B_SIDE_PLAYER];

            if (revealed != MOVE_NONE && revealed != MOVE_UNAVAILABLE && GetMove(revealed)->power != 0)
                sAi.score[i] = GetMove(revealed)->type > FR_TYPE_MYSTERY && user->hp * 2 > user->maxHP ? 101 : 98;
        }
        if (user->moves[i] == MOVE_WISH && !wishPending)
        {
            bool32 canFinish = FALSE;

            for (u32 j = 0; j < MAX_MON_MOVES; j++)
            {
                if (limitations & (1u << j) || GetMove(user->moves[j])->power <= 1)
                    continue;
                Gold_EstimateDamage(user->moves[j], sAi.user, sAi.target);
                if (Gold_SimulatedDamage(j) >= target->hp)
                    canFinish = TRUE;
            }
            if (canFinish || user->hp == user->maxHP)
                sAi.score[i] = 97;
            else if (user->hp * 2 <= user->maxHP)
                sAi.score[i] = 106;
        }
        if (user->moves[i] == MOVE_PROTECT && wishPending && user->hp < user->maxHP && user->volatiles.consecutiveMoveUses == 0)
            sAi.score[i] += 3;
    }
}

// Ataques que no harían nada: solo se usan si no queda otra cosa.
static u32 Gold_IneffectiveMoves(void)
{
    const struct BattlePokemon *user = &gBattleMons[sAi.user];
    enum Ability ability = Gold_KnownAbility(sAi.target);
    bool32 statusBlocked = Gold_IsStatusBlocked();
    u32 mask = 0;

    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = user->moves[i];
        bool32 ineffective = FALSE;

        if (GetMove(move)->power > 1)
        {
            Gold_EstimateDamage(move, sAi.user, sAi.target);
            ineffective = sAi.damage == 0;
        }
        switch (move)
        {
        case MOVE_TOXIC:
            ineffective = statusBlocked || ability == ABILITY_IMMUNITY
                       || IsOfType(sAi.target, FR_TYPE(TYPE_POISON)) || IsOfType(sAi.target, FR_TYPE(TYPE_STEEL));
            break;
        case MOVE_THUNDER_WAVE:
            ineffective = statusBlocked || ability == ABILITY_LIMBER || IsOfType(sAi.target, FR_TYPE(TYPE_GROUND));
            break;
        case MOVE_WISH:
            ineffective = gBattleStruct->wish[sAi.user].counter != 0;
            break;
        case MOVE_RECOVER:
            ineffective = user->hp == user->maxHP;
            break;
        case MOVE_LIGHT_SCREEN:
            ineffective = (GetSideStatus(sAi.user) & FR_SIDE_STATUS_LIGHTSCREEN) != 0;
            break;
        }
        mask |= ineffective << i;
    }
    return mask;
}

static u32 Gold_MoveAccuracy(u32 move)
{
    s32 stage = gBattleMons[sAi.user].statStages[STAT_ACC] - gBattleMons[sAi.target].statStages[STAT_EVASION];
    u32 accuracy = GetMoveAccuracy(move);

    if (accuracy == 0) // No falla nunca.
        return 100;
    stage = min(max(stage, -6), 6);
    accuracy = stage >= 0 ? accuracy * (3 + stage) / 3 : accuracy * 3 / (3 - stage);
    return min(accuracy, 100);
}

// Desempate entre ataques: el más seguro de los que rematan; si ninguno remata, Gyarados usa el que más daño hace.
static void Gold_PreferAttack(void)
{
    const struct BattlePokemon *user = &gBattleMons[sAi.user];
    s32 damage[MAX_MON_MOVES], bestDamage = -1, targetHp = gBattleMons[sAi.target].hp;
    s8 bestScore = 0;
    u32 bestAccuracy = 0;
    bool32 hasFinisher = FALSE;

    for (u32 i = 0; i < MAX_MON_MOVES; i++)
        bestScore = max(bestScore, sAi.score[i]);
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = user->moves[i];

        damage[i] = -1;
        if (sAi.score[i] != bestScore || bestScore == 0 || move == MOVE_NONE || user->pp[i] == 0 || GetMove(move)->power <= 1)
            continue;
        Gold_EstimateDamage(move, sAi.user, sAi.target);
        damage[i] = Gold_SimulatedDamage(i);
        bestDamage = max(bestDamage, damage[i]);
        if (damage[i] > 0 && damage[i] >= targetHp)
        {
            hasFinisher = TRUE;
            bestAccuracy = max(bestAccuracy, Gold_MoveAccuracy(move));
        }
    }
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (damage[i] < 0)
            continue;
        if (hasFinisher ? damage[i] < targetHp || Gold_MoveAccuracy(user->moves[i]) < bestAccuracy
                        : user->species == SPECIES_GYARADOS && damage[i] < bestDamage)
            sAi.score[i] = bestScore - 1;
    }
}

// Sustituye al final de BattleAI_ChooseMoveOrAction. Como el original: al superar a uno anterior, el nuevo máximo entra
// dos veces en la lista, así que pesa el doble en los empates.
static u32 Gold_PickMove(u32 limitations)
{
    u8 best[MAX_MON_MOVES + 1];
    u32 count = 0, ineffective, candidates = ~limitations & 0xF;
    s32 bestScore = 0;
    bool32 attackNow;

    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (limitations & (1u << i))
            sAi.score[i] = 0;
    }
    attackNow = Gold_ShouldAttackNow();
    Gold_ScoreSupportMoves(limitations);
    ineffective = Gold_IneffectiveMoves();
    if (candidates & ~ineffective)
        candidates &= ~ineffective;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (!(candidates & (1u << i)))
            sAi.score[i] = 0;
    }
    Gold_PreferAttack();

    for (u32 i = 0; i < MAX_MON_MOVES; i++)
    {
        u32 move = gBattleMons[sAi.user].moves[i];

        if (!(candidates & (1u << i)) || (attackNow && (move == MOVE_SWORDS_DANCE || move == MOVE_DRAGON_DANCE)))
            continue;
        if (count != 0 && bestScore < sAi.score[i])
        {
            count = 1;
            best[0] = i;
            bestScore = sAi.score[i];
        }
        if (count == 0)
            bestScore = sAi.score[i];
        if (bestScore == sAi.score[i])
            best[count++] = i;
    }
    return count == 0 ? 0 : best[Random() % count];
}
