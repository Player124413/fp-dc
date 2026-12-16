#ifndef FP_INTRO_H
#define FP_INTRO_H
#include "../fp.h"

/* The GalaxyTrail splash (D-139): the original's startup frame (json frame 1, the 'game_startup' group of
 * events_2.cpp / FreedomPlanet-Decompilation) played before the title - the star field, then the GalaxyTrail logo
 * with the game's own jingle (SOUND_GALAXYTRAIL_65), then a fade into the front end. */
int  intro_begin(void);              /* 0: the splash is running (MODE_INTRO); -1: no splash data, go to the title */
void intro_update(const input_t *in);
void intro_draw(void);
int  intro_playing(void);

#endif
