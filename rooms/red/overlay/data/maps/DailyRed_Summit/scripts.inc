@ Daily Red: cima nevada (el mapa de elhortelanoo/dailyred). RED espera de espaldas; al hablarle empieza el combate.
@ Los textos están en include/dailymax_texts.h.

DailyRed_Summit_MapScripts::
	map_script MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE, DailyRed_Summit_OnWarp
	.byte 0

DailyRed_Summit_OnWarp::
	map_script_2 VAR_TEMP_1, 0, DailyRed_Summit_EventScript_TurnPlayerNorth
	.2byte 0

DailyRed_Summit_EventScript_TurnPlayerNorth::
	turnobject LOCALID_PLAYER, DIR_NORTH
	end

DailyRed_Summit_EventScript_Red::
	lock
	faceplayer
	special DailyMax_BufferIntro
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	@ Aquí se consume el intento del día.
	special DailyMax_OnBattleStart
	special BattleSetup_StartHallOfLegendsBattle
	@ VAR_RESULT = TRUE si has ganado. Se guarda YA, antes de cualquier mensaje.
	special DailyMax_OnBattleEnd
	call_if_eq VAR_RESULT, TRUE, DailyRed_Summit_EventScript_WonFanfare
	special DailyMax_BufferResult
	msgbox gStringVar4, MSGBOX_DEFAULT
	closemessage
	fadescreen FADE_TO_BLACK
	special DailyMax_FinishDaily
	@ El cliente cierra el juego; mientras tanto no se puede hacer nada más.
DailyRed_Summit_EventScript_Hold::
	delay 60
	goto DailyRed_Summit_EventScript_Hold
	end

DailyRed_Summit_EventScript_WonFanfare::
	playfanfare MUS_OBTAIN_BADGE
	return
