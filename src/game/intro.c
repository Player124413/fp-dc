/* The GalaxyTrail splash of the original, before the title screen (D-139).
 *
 * The original's boot is a frame of its own: json frame 1, the objects of the 'game_startup' group - introsky, the
 * star field (45 bgstar objects), the GalaxyTrail logo (gtlogo1), and the beam / sparkle-trail objects the events
 * create at run time (FreedomPlanet-Decompilation, events_2.cpp, group_game_startup_1: the logo becomes visible while
 * the beam crosses the screen, SOUND_GALAXYTRAIL_65 plays). The port had none of it: it went straight to the menu.
 *
 * Rather than port six object classes, the frame is imported as a UI scene (tools/import_ui.py "intro 1", the same
 * exporter the menus use: ARGB atlases, no palette) and played here:
 *     fade in over the sky + star field, the logo slides in with the jingle, hold, fade out into fe_enter().
 * Everything is optional by construction: no intro data (or no logo sprite in it) means no splash and the menu comes
 * up exactly as before, and any button skips it. That is deliberate - a splash that cannot draw must never leave a
 * black screen, which is the one thing a boot screen must not do. */
#include <stdio.h>
#include <string.h>
#include "intro.h"
#include "ui.h"

enum { IN_OFF, IN_PLAY, IN_FADE };
#define T_LOGO 50                      /* the logo starts sliding in */
#define T_IN   45                      /* ... over this many frames */
#define T_HOLD 190                     /* the fade to the menu starts */
#define T_FADE 32
#define T_SKIP 20                      /* the press that launched the game is not a skip */
#define T_FADEIN 24

static ui_banks_t b;
static ui_scene_t s;
static int state = IN_OFF, t, fade, logo = -1, snd = -1, started;
static int stars[64], nstars;

int intro_playing(void) { return state != IN_OFF; }

static void intro_free(void) {
    if (s.o) ui_free(&s);
    if (b.n) ui_banks_free(&b);
    logo = -1; nstars = 0;
}

int intro_begin(void) {
    if (started) return -1;                        /* once per session: a relaunch goes straight to the menu */
    started = 1;
    if (ui_banks_load(&b, "intro", 2) < 0) {
        plat_log("intro splash: no ui/intro_ui0 in the data (the frame 1 import), the title screen follows\n");
        return -1;                                      /* banks after the first are optional (ui.c) */
    }
    if (ui_load(&s, "intro_1", &b) < 0) { ui_banks_free(&b); plat_log("intro splash: ui/intro_ui0 is there but ui/intro_1.ui is not\n"); return -1; }
    for (int i = 0; i < s.nobj; i++) {
        ui_obj_t *o = &s.o[i];
        /* the splash shows the sky, the stars and the logo; the frame's other objects belong to the intro cutscene that
         * follows a "new game" (Brevon's ship, the mech flyby), not to the logo screen */
        int keep = !strncmp(o->cls, "gtlogo1", 7) || !strncmp(o->cls, "bgstar", 6) || !strncmp(o->cls, "introsky", 8) ||
                   !strncmp(o->cls, "quickbackdrop", 13) || !strncmp(o->cls, "levelparallaxpiece", 18);
        o->vis = keep;
        if (!strncmp(o->cls, "gtlogo1", 7) && logo < 0) { logo = i; o->vis = 0; }
        else if (keep && !strncmp(o->cls, "bgstar", 6) && nstars < (int)(sizeof stars / sizeof *stars)) stars[nstars++] = i;
    }
    if (logo < 0) { intro_free(); plat_log("intro splash: frame 1 has no gtlogo1 object, skipped\n"); return -1; }
    snd = snd_load("sfx/s65.wav");                 /* SOUND_GALAXYTRAIL_65 (events_2.cpp, event 13_0) */
    if (snd < 0) snd = snd_load("story/sfx/s65.wav");
    state = IN_PLAY; t = 0; fade = 0;
    G.mode = MODE_INTRO;
    plat_log("intro splash: %d objects, logo %d, %d stars, sound %d\n", s.nobj, logo, nstars, snd);   /* the log the user copies */
    return 0;
}

void intro_update(const input_t *in) {
    if (state == IN_OFF) return;
    t++;
    ui_tick(&s);
    for (int k = 0; k < nstars; k++) s.o[stars[k]].dx -= (k & 1) ? 0.35f : 0.2f;   /* the star field drifts right to left */
    if (logo >= 0) {
        ui_obj_t *o = &s.o[logo];
        if (t < T_LOGO) o->vis = 0;
        else {
            int k = t - T_LOGO;
            o->vis = 1;
            o->dx = k < T_IN ? -(float)(T_IN - k) * 3.2f : 0.f;                    /* slides in from the left */
            if (k == 1 && snd >= 0) snd_play(snd, 230, 128);
        }
    }
    if (state == IN_PLAY && (t >= T_HOLD || (in->pressed && t > T_SKIP))) { state = IN_FADE; fade = 0; }
    if (state == IN_FADE && ++fade >= T_FADE) {
        intro_free();
        state = IN_OFF;
        G.mode = MODE_FRONTEND;                    /* fe_enter() loads the title and sets the mode itself */
        if (fe_enter() < 0) plat_log("intro: the front end did not load\n");
    }
}

void intro_draw(void) {
    if (state == IN_OFF) return;
    r_begin();
    ui_draw(&s, 107.f, 120.f, 0, 7);               /* the frame is 640x480: centred on the 426x240 screen */
    int cover = 0;                                  /* fade in from black, fade out to it */
    if (t < T_FADEIN) cover = 255 - t * 255 / T_FADEIN;
    if (state == IN_FADE) { int c = 255 * fade / T_FADE; if (c > cover) cover = c; }
    if (cover > 0) r_rect(0, 0, SCREEN_W, SCREEN_H, ((uint32_t)cover << 24));
    r_end();
}
