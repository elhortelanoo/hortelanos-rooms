#include "global.h"
#include "hall_of_legends.h"
#include "constants/songs.h"

// Mundo de Campeones: which song plays in battle. The one of each room is in its map (rooms/campeones/scripts/salas.py).

// Versus: the opponent's, from their own game
static const u16 sRivalMusic[HOL_CHAR_COUNT] =
{
    [HOL_CHAR_RED]      = MUS_HG_VS_CHAMPION,
    [HOL_CHAR_BLUE]     = MUS_RG_VS_CHAMPION,
    [HOL_CHAR_GIOVANNI] = MUS_RG_VS_GYM_LEADER,
    [HOL_CHAR_LANCE]    = MUS_HG_VS_CHAMPION,
    [HOL_CHAR_ETHAN]    = MUS_HG_VS_TRAINER,
    [HOL_CHAR_SILVER]   = MUS_HG_VS_RIVAL,
    [HOL_CHAR_WHITNEY]  = MUS_HG_VS_GYM_LEADER,
    [HOL_CHAR_CLAIR]    = MUS_HG_VS_GYM_LEADER,
    [HOL_CHAR_STEVEN]   = MUS_VS_CHAMPION,
    [HOL_CHAR_WALLACE]  = MUS_VS_CHAMPION,
    [HOL_CHAR_MAY]      = MUS_VS_RIVAL,
    [HOL_CHAR_WALLY]    = MUS_VS_TRAINER,
    [HOL_CHAR_CYNTHIA]  = MUS_DP_VS_CHAMPION,
    [HOL_CHAR_DAWN]     = MUS_DP_VS_TRAINER,
    [HOL_CHAR_BARRY]    = MUS_DP_VS_RIVAL,
    [HOL_CHAR_CYRUS]    = MUS_DP_VS_GALACTIC_BOSS,
    [HOL_CHAR_LEAF]     = MUS_RG_VS_TRAINER,
    [HOL_CHAR_KRIS]     = MUS_HG_VS_SUICUNE,
    [HOL_CHAR_BRENDAN]  = MUS_VS_RIVAL,
    [HOL_CHAR_LUCAS]    = MUS_DP_VS_DIALGA_PALKIA,
};

u32 HoL_GetBattleMusic(void)
{
    u32 rival = HoL_GetLeagueRoomOpponent(0); // in a tag battle, the first opponent

    switch (gHoLRun.runType)
    {
    case HOL_RUN_ELITE_FOUR: // the room decides, whoever is in it
        return gHoLRun.room == HOL_ROOM_CHAMPION ? MUS_DP_VS_CHAMPION : MUS_DP_VS_ELITE_FOUR;
    case HOL_RUN_ARCADE:
        // As in Versus, but for these three: in the Arcade they fight as Gym Leaders
        switch (rival)
        {
        case HOL_CHAR_BLUE:
        case HOL_CHAR_LANCE:
            return MUS_RG_VS_GYM_LEADER;
        case HOL_CHAR_WALLACE:
            return MUS_VS_GYM_LEADER;
        }
        return sRivalMusic[rival];
    default:
        return sRivalMusic[rival];
    }
}
