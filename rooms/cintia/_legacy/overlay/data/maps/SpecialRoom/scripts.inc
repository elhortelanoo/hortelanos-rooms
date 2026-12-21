@ Daily Cintia: sala del evento especial (copia oscura de la sala de Agatha, mismo diseño y mismos gráficos).
@ No tiene entradas ni salidas ni encuentros ni eventos propios: solo se llega con el teletransporte de
@ DailyMax_Special_EventScript_Start (data/scripts/dailymax_agatha.inc), un día de cada DAILYMAX_SPECIAL_ODDS.
@ Todo va por script: el jugador no anda libremente en ningún momento.
@
@ Escena (continúa aquí lo que empezó en la sala de Agatha):
@  1. Llegada a oscuras (la sala pide Destello: círculo de luz alrededor del jugador).
@  2. El otro entrenador, ya colocado y de espaldas, ve al jugador (exclamación sobre los dos) y habla.
@  3. Mira alrededor, acaba mirando al jugador (otra exclamación) y habla de nuevo.
@  4. Combate individual (aquí se gasta el intento): mismas reglas de Daily Red que en la sala de Agatha.
@  5. Resultado guardado, frase final, fundido y espera (la web cierra el juego).

SpecialRoom_MapScripts::
	map_script MAP_SCRIPT_ON_TRANSITION, SpecialRoom_OnTransition
	map_script MAP_SCRIPT_ON_LOAD, SpecialRoom_OnLoad
	map_script MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE, SpecialRoom_OnWarp
	map_script MAP_SCRIPT_ON_FRAME_TABLE, SpecialRoom_OnFrame
	.byte 0

SpecialRoom_OnTransition::
	@ El motor borra la música guardada al cargar el mapa: se vuelve a fijar aquí (la misma que en la sala de CINTIA).
	savebgm MUS_RG_POKE_TOWER
	special DailyMax_SetupSpecialRoom
	end

SpecialRoom_OnLoad::
	call PokemonLeague_EventScript_CloseEntry
	end

SpecialRoom_OnWarp::
	map_script_2 VAR_TEMP_1, 0, SpecialRoom_EventScript_TurnPlayerNorth
	.2byte 0

SpecialRoom_EventScript_TurnPlayerNorth::
	turnobject LOCALID_PLAYER, DIR_NORTH
	end

SpecialRoom_OnFrame::
	map_script_2 VAR_TEMP_1, 0, SpecialRoom_EventScript_Scene
	.2byte 0

SpecialRoom_EventScript_Scene::
	lockall
	setvar VAR_TEMP_1, 1
	delay 40
	@ Abre el círculo de luz (nivel 3) para que se vea al otro entrenador; animateflash ya espera a que termine.
	animateflash 3
	setflashlevel 3
	@ Exclamación (emote nativo) sobre el otro entrenador y sobre el jugador, a la vez.
	applymovement LOCALID_SPECIAL_ROOM_NPC, Common_Movement_ExclamationMark
	applymovement LOCALID_PLAYER, Common_Movement_ExclamationMark
	waitmovement LOCALID_SPECIAL_ROOM_NPC
	waitmovement LOCALID_PLAYER
	@ El icono sigue en pantalla un momento después de acabar el movimiento: se espera a que desaparezca antes de hablar.
	delay 50
	special DailyMax_BufferSpecialIntro
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ Mira a su alrededor y acaba mirando al jugador (al sur de él).
	delay 20
	turnobject LOCALID_SPECIAL_ROOM_NPC, DIR_WEST
	delay 24
	turnobject LOCALID_SPECIAL_ROOM_NPC, DIR_EAST
	delay 24
	turnobject LOCALID_SPECIAL_ROOM_NPC, DIR_NORTH
	delay 24
	turnobject LOCALID_SPECIAL_ROOM_NPC, DIR_WEST
	delay 24
	turnobject LOCALID_SPECIAL_ROOM_NPC, DIR_SOUTH
	delay 16
	applymovement LOCALID_SPECIAL_ROOM_NPC, Common_Movement_ExclamationMark
	waitmovement LOCALID_SPECIAL_ROOM_NPC
	delay 50
	special DailyMax_BufferSpecialIntro2
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ Combate: aquí se consume el intento del día
	special DailyMax_OnBattleStart
	special BattleSetup_StartHallOfLegendsBattle
	@ VAR_RESULT = TRUE si has ganado. Se guarda YA, antes de cualquier mensaje.
	special DailyMax_OnBattleEnd
	special DailyMax_BufferResult
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	fadescreen FADE_TO_BLACK
	special DailyMax_FinishDaily
	goto DailyMax_AgathasRoom_EventScript_Hold
	end

@ El objeto de la sala no hace nada si se le habla (no se puede, pero el motor pide un script).
SpecialRoom_EventScript_NoTalk::
	end
