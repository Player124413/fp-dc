#!/usr/bin/env python3
"""The GalaxyTrail splash (D-139/D-143) checked on the host renderer, without any of the game's data.

The splash draws json frame 1's UI scene (tools/import_ui.py "intro 1"): the stars, the two GalaxyTrail logo objects and
nothing else - the frame also holds the whole startup cutscene (sky layers, the Brevon ship, a solid panel over the bottom
half), and drawing any of it covers the logo. This builds a *synthetic* stand-in for that scene - white stars, a cyan logo,
a green sky and a green solid panel that must never appear - plus the FPS2/FPTX bank it needs, runs host/fpdc_host on it
and reads the PPM frames the host dumps:

  * frame 0 is black (the fade-in) and the stars are drawn a moment later,
  * the logo is absent before its cue, fades in after it, and sits in the middle of the screen,
  * the frame's cutscene objects never reach the screen (no green pixel anywhere),
  * a press skips the splash (it ends much earlier than the timed one),
  * the last frames are black again (the fade into the menu) and the run never hangs on MODE_INTRO.

usage: check_intro.py [--keep]   (make -C tools/android intro)
Needs a C compiler for host/fpdc_host; without one the check says so and passes (the APK build does not need this).
"""
import glob
import os
import struct
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HOST = os.path.join(ROOT, 'host', 'fpdc_host')
T_LOGO, T_FADEIN, T_HOLD, T_IN = 40, 24, 190, 22          # src/game/intro.c
WHITE, CYAN, GREEN = 0xffff, 0x83ff, 0x83e0     # ARGB1555: bit 15 is the alpha


def tex(path):
    W = H = 64
    px = [0] * (W * H)

    def fill(x0, y0, w, h, argb):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                px[y * W + x] = argb
    fill(0, 0, 16, 16, WHITE)               # frame 0: a white star
    fill(0, 20, 40, 20, CYAN)               # frame 1: an opaque cyan block (the logo)
    fill(0, 44, 20, 20, GREEN)              # frame 2: green (the cutscene's sky / panel: must stay off screen)
    with open(path, 'wb') as f:
        f.write(b'FPTX' + struct.pack('<6H', W, H, 0, W, H, 0) + b''.join(struct.pack('<H', p) for p in px))


def bank(d):
    tex(os.path.join(d, 'ui', 'intro_ui0.tex'))
    frames = [(0, 0, 16, 16, 8, 8), (0, 20, 40, 20, 20, 10), (0, 44, 20, 20, 10, 10)]
    b = bytearray(b'FPS2' + struct.pack('<4H', len(frames), 3, 64, 64))
    for u, v, w, h, hx, hy in frames:
        b += struct.pack('<4H2h', u, v, w, h, hx, hy)
    for k, nm in enumerate((b'star', b'logo', b'junk')):
        b += nm.ljust(16, b'\0') + struct.pack('<2H2Bh', k, 1, 8, 0, -1)
    b += struct.pack('<3H', 0, 1, 2)
    open(os.path.join(d, 'ui', 'intro_ui0.spr'), 'wb').write(bytes(b))

    def obj(cls, x, y, layer, kind, ents, extra=b''):
        o = cls.encode()[:23].ljust(24, b'\0') + struct.pack('<2h4B', x, y, layer, kind, len(ents), 0)
        for a, dr, bk, ba in ents:
            o += struct.pack('<4BH', a, dr, bk, 0, ba)
        return o + extra
    # the cutscene's own objects of frame 1: a solid panel over the bottom half and two sky layers
    objs = [obj('quickbackdrop', 0, 240, 0, 2, [], struct.pack('<2H2I', 640, 240, 0xff00ff00, 0xff00ff00)),
            obj('introsky', 0, 0, 0, 1, [(2, 0, 0, 2)]),
            obj('introscene1', 0, 280, 2, 1, [(2, 0, 0, 2)])]
    for x, y in ((80, 60), (300, 140), (520, 400)):          # the star field
        objs.append(obj('bgstar', x, y, 0, 1, [(0, 0, 0, 0)]))
    objs.append(obj('gtlogo1', 100, 100, 3, 1, [(1, 0, 0, 1)]))   # the logo, in the middle of the frame
    objs.append(obj('gtlogo2', 160, 120, 3, 1, [(1, 0, 0, 1)]))
    open(os.path.join(d, 'ui', 'intro_1.ui'), 'wb').write(
        b'FPU1' + struct.pack('<4H', 640, 480, len(objs), 1) + b''.join(objs))


def colors(path):
    d = open(path, 'rb').read()
    w, h = map(int, d.split(b'\n', 2)[1].split())
    px = d.split(b'\n', 3)[3]
    n = w * h
    cyan = white = green = 0
    for i in range(0, n, 7):
        r, g, bl = px[3 * i], px[3 * i + 1], px[3 * i + 2]
        cyan += bl > 150 and g > 150 and r < 80
        white += r > 200 and g > 200 and bl > 200
        green += g > 150 and r < 80 and bl < 80
    return cyan, white, green


def run(data, frames, script, dump):
    os.makedirs(dump, exist_ok=True)
    for f in glob.glob(os.path.join(dump, '*.ppm')):
        os.remove(f)
    p = subprocess.run([HOST, data, str(frames), script, dump, '1'], capture_output=True, text=True, timeout=120)
    modes = []
    for ln in p.stdout.splitlines():
        t = ln.split()
        if len(t) > 3 and t[0] == 'f':
            for i, w in enumerate(t):
                if w == 'mode' and i + 1 < len(t):
                    modes.append((int(t[1]), int(t[i + 1])))
                    break
    return p, modes


def main():
    keep = '--keep' in sys.argv
    if not os.path.isfile(HOST):
        mk = subprocess.run(['make', '-C', os.path.join(ROOT, 'host')], capture_output=True, text=True)
        if mk.returncode != 0:
            print('  intro splash: skipped (no C compiler for host/fpdc_host)')
            return 0
    tmp = tempfile.mkdtemp(prefix='fpdc_intro_')
    data, dump = os.path.join(tmp, 'data'), os.path.join(tmp, 'dump')
    os.makedirs(os.path.join(data, 'ui'), exist_ok=True)
    bank(data)
    script = os.path.join(tmp, 'none.txt')
    open(script, 'w').close()

    p, modes = run(data, T_HOLD + 60, script, dump)
    if not modes:
        print('  FAILED intro splash: the host printed no frame trace')
        return 1
    if 'intro splash:' not in p.stdout + p.stderr:      # plat_log: stderr on the host, the txt log on the phone
        print('  FAILED intro splash: the scene did not start (the data is right, so intro_begin() rejected it)')
        return 1
    files = {int(os.path.basename(f)[1:6]): f for f in glob.glob(os.path.join(dump, '*.ppm'))}
    bad = []
    if 0 in files and sum(colors(files[0])) > 0:
        bad.append('frame 0 is not black (the fade-in is gone)')
    for fr in (T_FADEIN + 4, T_LOGO - 10):
        if fr in files:
            c, w, g = colors(files[fr])
            if w == 0: bad.append('frame %d draws no stars' % fr)
            if c > 0: bad.append('frame %d already shows the logo (its cue is frame %d)' % (fr, T_LOGO))
    for fr in (T_LOGO + T_IN + 10, T_HOLD - 20):
        if fr in files:
            c, w, g = colors(files[fr])
            if c == 0: bad.append('frame %d does not show the logo' % fr)
    for fr, f in files.items():
        g = colors(f)[2]
        if g > 0:
            bad.append('frame %d draws the cutscene (green sky/panel) over the splash' % fr)
            break
    last = max(files) if files else -1
    if last >= 0 and sum(colors(files[last])) > 0:
        bad.append('the last frame is not black (the fade out is gone)')
    leave = next((f for f, m in modes if m != 6), None)
    if leave is None: bad.append('the splash never ends (MODE_INTRO for all %d frames)' % len(modes))

    skip = os.path.join(tmp, 'skip.txt')
    open(skip, 'w').write('60 70 J\n')
    _, m2 = run(data, T_HOLD + 60, skip, dump)
    left2 = next((f for f, m in m2 if m != 6), None)
    if left2 is None or (leave is not None and left2 >= leave - 20):
        bad.append('a press does not skip the splash (ends at %s, the timed one at %s)' % (left2, leave))
    if bad:
        for b in bad:
            print('  FAILED intro splash: %s' % b)
        return 1
    print('  intro splash: stars, the logo from frame %d in the middle, no cutscene objects, a press skips it, fades out '
          '(timed end at frame %s)' % (T_LOGO, leave))
    if not keep:
        subprocess.run(['rm', '-rf', tmp])
    return 0


if __name__ == '__main__':
    sys.exit(main())
