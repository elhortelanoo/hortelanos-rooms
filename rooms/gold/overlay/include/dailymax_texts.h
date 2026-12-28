#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// =============================================================================
//  DAILY GOLD - TEXTOS Y NOMBRES (único archivo que hay que editar)
//  Son los de Daily Gold de Rojo Fuego en castellano (elhortelanoo/dailygold,
//  data/maps/DailyRed_Summit/text.inc y los mensajes de combate de la ROM 0.1.18).
//    \n = salto de línea     \p = caja nueva (pulsar A)
//  Las frases de combate (…_DEFEAT y …_VICTORY) admiten 200 caracteres como mucho.
// =============================================================================

#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "GOLD"

// Clase de entrenador en los mensajes de combate: «GOLD de la ELITE FOUR de CAMPEONES», como en Rojo Fuego.
#define DAILYMAX_TEXT_CLASS_BOSS       "ELITE FOUR de CAMPEONES"
#define DAILYMAX_TEXT_BOSS_WITH_CLASS  DAILYMAX_NAME_BOSS " de la ELITE FOUR de CAMPEONES"

// Al hablar con GOLD
#define DAILYMAX_TEXT_INTRO         "Te estaba esperando HORTELANO.\pAsí que finalmente has podido derrotar a RED.\pPero bueno, siento decirte que hasta aquí has llegado.\pTe voy a derrotar igual que le derroté a él en su momento."
// En combate: lo que sale cuando GOLD pierde y cuando gana
#define DAILYMAX_TEXT_BOSS_DEFEAT   "¡Has derrotado a GOLD de la ELITE FOUR de CAMPEONES!"
#define DAILYMAX_TEXT_BOSS_VICTORY  "¡Este sitio te queda demasiado grande HORTELANO!"

// Final. {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON    "¡Has derrotado a ELITE FOUR " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_RESULT_LOST   "¡Han derrotado a todo tu equipo!"
#define DAILYMAX_TEXT_RECORD        "Récord\pVictorias: {STR_VAR_1}\nCombates: {STR_VAR_2}."
#define DAILYMAX_TEXT_OUTRO_WON     "¡Vuelve mañana!"
#define DAILYMAX_TEXT_OUTRO_LOST    "¡Inténtalo mañana!"

#endif // GUARD_DAILYMAX_TEXTS_H
