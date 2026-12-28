#ifndef GUARD_DAILYMAX_TEXTS_H
#define GUARD_DAILYMAX_TEXTS_H

// =============================================================================
//  DAILY RED - TEXTOS Y NOMBRES (único archivo que hay que editar)
//  Son los de Daily Red de Rojo Fuego en castellano (elhortelanoo/dailyred,
//  scripts/apply-dailyred-spanish-text.py).
//    \n = salto de línea     \p = caja nueva (pulsar A)
//  Las frases de combate (…_DEFEAT y …_VICTORY) admiten 200 caracteres como mucho.
// =============================================================================

#define DAILYMAX_NAME_PLAYER  "HORTE"
#define DAILYMAX_NAME_BOSS    "RED"

// Clase de entrenador en los mensajes de combate: «ENTRENADOR RED», como en Rojo Fuego.
#define DAILYMAX_TEXT_CLASS_BOSS       "ENTRENADOR"
#define DAILYMAX_TEXT_BOSS_WITH_CLASS  "ENTRENADOR " DAILYMAX_NAME_BOSS

// Al hablar con RED
#define DAILYMAX_TEXT_INTRO         "…\p…………"
// En combate: lo que dice RED cuando pierde y cuando gana
#define DAILYMAX_TEXT_BOSS_DEFEAT   "…"
#define DAILYMAX_TEXT_BOSS_VICTORY  "…………"

// Final. {STR_VAR_1} = victorias, {STR_VAR_2} = combates.
#define DAILYMAX_TEXT_RESULT_WON    "¡Has derrotado a " DAILYMAX_NAME_BOSS "!"
#define DAILYMAX_TEXT_LICENSE       "Has obtenido una\nLicencia de Campeón."
#define DAILYMAX_TEXT_RESULT_LOST   "¡Tu equipo ha caído!"
#define DAILYMAX_TEXT_RECORD        "Récord de victorias:\n{STR_VAR_1} de {STR_VAR_2}."
#define DAILYMAX_TEXT_OUTRO_WON     "¡Vuelve mañana!"
#define DAILYMAX_TEXT_OUTRO_LOST    "Vuelve a intentarlo mañana."

#endif // GUARD_DAILYMAX_TEXTS_H
