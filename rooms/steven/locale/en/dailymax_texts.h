#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// Daily Steven: textos de la ROM inglesa (scripts/build.sh --room steven --lang en). Sustituye a
// _legacy/overlay/include/dailymax_texts.h y define lo mismo que él: si cambias uno, mira el otro.
//    \n = salto de línea     \p = caja nueva (pulsar A)

// Los ganchos leen de aquí los nombres: no cambies el formato de estas líneas.
#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "STEVEN"
#define DAILYMAX_NAME_AURA    "MAY"
#define DAILYMAX_NAME_BLASCO  "WALLY"

#define DAILYMAX_TEXT_CLASS_BOSS      "ELITE FOUR of CHAMPIONS"
// En una sola línea no queda sitio para la flecha de continuar: {ZWS}, que no se ve, marca por dónde se puede partir.
#define DAILYMAX_TEXT_BOSS_WITH_CLASS DAILYMAX_NAME_BOSS " of the {ZWS}ELITE FOUR of {ZWS}CHAMPIONS"
#define DAILYMAX_TEXT_CLASS_PARTNER   "CHALLENGER"

// Antes del combate
#define DAILYMAX_TEXT_BOSS_TALK_1 \
    "Well, well… What do we have here?\p" \
    "It's not every day a Trainer capable of beating GOLD shows up."
#define DAILYMAX_TEXT_BOSS_TALK_2 \
    "I don't want to discourage you, but even if you beat me,\p" \
    "the next Trainer waiting for you\p" \
    "has only ever lost to the former Champion and the current one."
#define DAILYMAX_TEXT_BOSS_TALK_3 \
    "But hey, I'm not one to turn down a good battle.\p" \
    "So enough chit-chat…\p" \
    "Show me what you've got!"

// Entra el compañero de hoy
#define DAILYMAX_TEXT_AURA_ENTER \
    "It's no use.\pI lost again."
#define DAILYMAX_TEXT_BLASCO_ENTER \
    "I lost again…\pI'm starting to think I'll never beat her."

#define DAILYMAX_TEXT_AURA_AFTER_1 \
    "Oh! Were you two about to battle?\pCan I join in?"
#define DAILYMAX_TEXT_AURA_AFTER_2 \
    "… I don't see why not."
#define DAILYMAX_TEXT_BLASCO_AFTER_1 \
    "Don't say that, WALLY.\pOne day, one of us will beat her.\p" \
    "Why don't you join the battle, WALLY?"
#define DAILYMAX_TEXT_BLASCO_AFTER_2 \
    "Well, if you don't mind…"

// En combate (200 caracteres como mucho): _DEFEAT, al perder; _VICTORY, al ganar
#define DAILYMAX_TEXT_BOSS_DEFEAT \
    "Is it possible… that someone has finally appeared who can…?"
#define DAILYMAX_TEXT_BOSS_VICTORY \
    "You'd better give up…"

#define DAILYMAX_TEXT_AURA_DEFEAT \
    "I can't believe it!\pIf you win the next battle too, I'll just die!"
#define DAILYMAX_TEXT_AURA_VICTORY \
    "Wow! You're strong, but not as strong as us."

#define DAILYMAX_TEXT_BLASCO_DEFEAT \
    "Wow! You're even more impressive than MAY and STEVEN.\pAnd that's saying something!"
#define DAILYMAX_TEXT_BLASCO_VICTORY \
    "Thank you for the battle."

// Final. {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON \
    "You defeated " DAILYMAX_NAME_BOSS " and his partner!"
#define DAILYMAX_TEXT_RESULT_LOST \
    "Your whole team was defeated…"
#define DAILYMAX_TEXT_RECORD \
    "Record: {STR_VAR_1} win(s) in\n{STR_VAR_2} battle(s)."
#define DAILYMAX_TEXT_OUTRO_WON \
    "Come back tomorrow for a new battle!"
#define DAILYMAX_TEXT_OUTRO_LOST \
    "Try again tomorrow."

#endif // GUARD_DAILYMAX_TEXTS_H
