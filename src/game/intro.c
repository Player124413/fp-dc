/* The GalaxyTrail splash of the original, before the title screen (D-139, D-143).
 *
 * The original's boot is a frame of its own: json frame 1 - the star field (45 bgstar objects) and the GalaxyTrail logo
 * (gtlogo1 / gtlogo2) with SOUND_GALAXYTRAIL_65 (FreedomPlanet-Decompilation, events_2.cpp, group_game_startup_1: the logo
 * appears while the beam crosses and the jingle plays). The port had none of it: it went straight to the menu.
 *
 * Rather than port the beam / sparkle / sky classes, the frame is imported as a UI scene (tools/import_ui.py "intro 1",
 * the same ARGB exporter the menus use) and only the parts of it that *are* the logo screen are drawn: the stars behind,
 * the two logo objects in front. Frame 1 also holds the whole 90-second startup cutscene (introsky, introscene1/2, the
 * Brevon ship and its mech, a solid 'quickbackdrop' panel filling the bottom half): those belong to the cutscene a "new
 * game" plays, and drawing them under the logo covers it - which is what the first version did.
 *
 * The frame is 640x480 and its view box is not part of the export, so the camera is put on the logo instead of guessing:
 * the splash is black, stars, logo, and the logo belongs in the middle of the screen wherever the frame placed it.
 * Everything is optional by construction: no intro data (or no logo in it) means no splash and the menu as before, and
 * any button skips it - a boot screen must never be able to leave a black screen. */
#include <stdio.h>
#include <string.h>
#include "intro.h"
#include "ui.h"

enum { IN_OFF, IN_PLAY, IN_FADE };
#define T_LOGO 40                      /* the logo starts to appear */
#define T_IN 22                        /* ... fading in over this many frames */
#define T_HOLD 190                     /* the fade to the menu starts */
#define T_FADE 32
#define T_SKIP 20                      /* the press that launched the game is not a skip */
#define T_FADEIN 24

static ui_banks_t b;
static ui_scene_t s;
static int state = IN_OFF, t, fade, snd = -1, started;
static int stars[64], nstars, logos[8], nlogos, camx, camy;

int intro_playing(void) { return state != IN_OFF; }

static void intro_free(void) {
    if (s.o) ui_free(&s);
    if (b.n) ui_banks_free(&b);
    nstars = nlogos = 0;
}

/* the screen rectangle of a logo object's current frame */
static int obj_box(int i, float *x0, float *y0, float *x1, float *y1) {
    ui_obj_t *o = &s.o[i];
    const frame_t *f = o->an.b ? anim_frame(&o->an) : NULL;
    if (!f || f->w <= 0) return 0;
    *x0 = o->x; *y0 = o->y; *x1 = o->x + f->w; *y1 = o->y + f->h;
    return 1;
}

int intro_begin(void) {
    if (started) return -1;                        /* once per session: a relaunch goes straight to the menu */
    started = 1;
    if (ui_banks_load(&b, "intro", 2) < 0) {
        plat_log("intro splash: no ui/intro_ui0 in the data (the frame 1 import), the title screen follows\n");
        return -1;                                 /* banks after the first are optional (ui.c) */
    }
    if (ui_load(&s, "intro_1", &b) < 0) {
        ui_banks_free(&b);
        plat_log("intro splash: ui/intro_ui0 is there but ui/intro_1.ui is not\n");
        return -1;
    }
    for (int i = 0; i < s.nobj; i++) {
        ui_obj_t *o = &s.o[i];
        int is_logo = !strncmp(o->cls, "gtlogo1", 7) || !strncmp(o->cls, "gtlogo2", 7);
        int is_star = !strncmp(o->cls, "bgstar", 6);
        o->vis = 0;                                /* the frame's cutscene objects stay out of the splash */
        if (is_logo && nlogos < (int)(sizeof logos / sizeof *logos)) logos[nlogos++] = i, o->vis = 1;
        else if (is_star && nstars < (int)(sizeof stars / sizeof *stars)) stars[nstars++] = i, o->vis = 1;
    }
    if (!nlogos) { intro_free(); plat_log("intro splash: frame 1 has no gtlogo object, skipped\n"); return -1; }
    float x0 = 1e9f, y0 = 1e9f, x1 = -1e9f, y1 = -1e9f;
    for (int k = 0; k < nlogos; k++) {
        float a, b_, c, d;
        if (!obj_box(logos[k], &a, &b_, &c, &d)) continue;
        if (a < x0) x0 = a;
        if (b_ < y0) y0 = b_;
        if (c > x1) x1 = c;
        if (d > y1) y1 = d;
    }
    if (x1 <= x0 || y1 <= y0) { intro_free(); plat_log("intro splash: the logo has no picture, skipped\n"); return -1; }
    camx = (int)((x0 + x1) / 2 - SCREEN_W / 2);    /* the logo's own placement decides the view (no view box in the export) */
    camy = (int)((y0 + y1) / 2 - SCREEN_H / 2);
    snd = snd_load("sfx/s65.wav");                 /* SOUND_GALAXYTRAIL_65 (events_2.cpp, event 13_0) */
    if (snd < 0) snd = snd_load("story/sfx/s65.wav");
    state = IN_PLAY; t = 0; fade = 0;
    G.mode = MODE_INTRO;
    plat_log("intro splash: %d stars, %d logo objects, camera %d,%d, %d banks, sound %d\n",
             nstars, nlogos, camx, camy, b.n, snd);
    return 0;
}

void intro_update(const input_t *in) {
    if (state == IN_OFF) return;
    t++;
    ui_tick(&s);
    for (int k = 0; k < nstars; k++) s.o[stars[k]].dx -= (k & 1) ? 0.35f : 0.2f;   /* the star field drifts right to left */
    if (t == T_LOGO && snd >= 0) snd_play(snd, 230, 128);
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
    int cover = 0;                                  /* fade in from black, fade out to it */
    if (t < T_FADEIN) cover = 255 - t * 255 / T_FADEIN;
    if (state == IN_FADE) {
        int c = 255 * fade / T_FADE;
        if (c > cover) cover = c;
    }
    int la = 0;                                     /* the logo's own fade, after the stars are in */
    if (t > T_FADEIN) {
        la = (t - T_FADEIN) * 255 / T_IN;
        if (la > 255) la = 255;
    }
    if (cover < 255) {                              /* (at full black draw nothing: the logo would still burn through) */
        for (int k = 0; k < nstars; k++)                        /* the stars behind the logo, drawn one by one: the */
            ui_draw_obj(&s, &s.o[stars[k]], (float)camx, (float)camy, 0xffffffff);   /* frame's layers place them under it */
        if (la) for (int j = 0; j < nlogos; j++)
            ui_draw_obj(&s, &s.o[logos[j]], (float)camx, (float)camy, ((uint32_t)la << 24) | 0xffffff);
    }
    if (cover > 0) r_rect(0, 0, SCREEN_W, SCREEN_H, ((uint32_t)cover << 24));
    r_end();
}
