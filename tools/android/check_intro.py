#!/usr/bin/env python3
"""The GalaxyTrail splash (D-139) checked on the host renderer, without any of the game's data.

The splash plays json frame 1's UI scene (tools/import_ui.py "intro 1"); this builds a *synthetic* stand-in for that
scene - a star, a logo block and one object that must stay hidden - plus the small FPS2/FPTX bank it needs, runs
host/fpdc_host on it and reads the PPM frames the host dumps:

  * frame 0 is black (the fade-in) and something is drawn a moment later,
  * the logo is absent before its cue and present after it,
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
T_LOGO, T_HOLD = 50, 190                    # src/game/intro.c


def tex(path):
    W = H = 64
    px = [0] * (W * H)

    def fill(x0, y0, w, h, argb):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                px[y * W + x] = argb
    fill(0, 0, 16, 16, 0xffff)              # frame 0: a white star
    fill(0, 24, 48, 24, 0x83ff)             # frame 1: an opaque cyan block (ARGB1555: bit 15 = alpha)
    with open(path, 'wb') as f:
        f.write(b'FPTX' + struct.pack('<6H', W, H, 0, W, H, 0) + b''.join(struct.pack('<H', p) for p in px))


def bank(d):
    tex(os.path.join(d, 'ui', 'intro_ui0.tex'))
    frames = [(0, 0, 16, 16, 8, 8), (0, 24, 48, 24, 24, 12)]
    b = bytearray(b'FPS2' + struct.pack('<4H', len(frames), 2, 64, 64))
    for u, v, w, h, hx, hy in frames:
        b += struct.pack('<4H2h', u, v, w, h, hx, hy)
    b += b'star'.ljust(16, b'\0') + struct.pack('<2H2Bh', 0, 1, 8, 0, -1)
    b += b'logo'.ljust(16, b'\0') + struct.pack('<2H2Bh', 1, 1, 8, 0, -1)
    b += struct.pack('<2H', 0, 1)
    open(os.path.join(d, 'ui', 'intro_ui0.spr'), 'wb').write(bytes(b))

    def obj(cls, x, y, layer, kind, ents, extra=b''):
        o = cls.encode()[:23].ljust(24, b'\0') + struct.pack('<2h4B', x, y, layer, kind, len(ents), 0)
        for a, dr, bk, ba in ents:
            o += struct.pack('<4BH', a, dr, bk, 0, ba)
        return o + extra
    o = obj('quickbackdrop2', 0, 0, 0, 2, [], struct.pack('<2H2I', 640, 480, 0xff102040, 0xff000008))
    for x, y in ((80, 60), (300, 140), (520, 400)):
        o += obj('bgstar', x, y, 1, 1, [(0, 0, 0, 0)])
    o += obj('gtlogo1', 320, 240, 3, 1, [(1, 0, 0, 1)])
    o += obj('introscene1', 0, 0, 2, 1, [(0, 0, 0, 0)])     # the intro cutscene's object: not part of the logo screen
    open(os.path.join(d, 'ui', 'intro_1.ui'), 'wb').write(b'FPU1' + struct.pack('<4H', 640, 480, 5, 1) + o)


def ppm(path):
    d = open(path, 'rb').read()
    w, h = map(int, d.split(b'\n', 2)[1].split())
    return w, h, d.split(b'\n', 3)[3]


def colors(path):
    w, h, px = ppm(path)
    n, cyan, white, lit = w * h, 0, 0, 0
    for i in range(0, n, 7):
        r, g, b = px[3 * i], px[3 * i + 1], px[3 * i + 2]
        lit += (r + g + b) > 120
        cyan += b > 150 and g > 150 and r < 80
        white += r > 200 and g > 200 and b > 200
    return cyan, white, lit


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
    frames = {int(os.path.basename(f)[1:6]): f for f in glob.glob(os.path.join(dump, '*.ppm'))}
    bad = []
    if 0 in frames:
        c, w, lit = colors(frames[0])
        if lit > 0: bad.append('frame 0 is not black (the fade-in is gone)')
    for fr in (20, T_LOGO - 10):
        if fr in frames:
            c, w, lit = colors(frames[fr])
            if lit == 0: bad.append('frame %d draws nothing' % fr)
            if c > 0: bad.append('frame %d already shows the logo (its cue is frame %d)' % (fr, T_LOGO))
    for fr in (T_LOGO + 20, T_HOLD - 20):
        if fr in frames:
            c, w, lit = colors(frames[fr])
            if c == 0: bad.append('frame %d does not show the logo' % fr)
    last = max(frames) if frames else -1
    if last >= 0:
        c, w, lit = colors(frames[last])
        if lit > 0: bad.append('the last frame is not black (the fade out is gone)')
    leave = next((f for f, m in modes if m != 6), None)
    if leave is None: bad.append('the splash never ends (MODE_INTRO for all %d frames)' % len(modes))

    # any press skips it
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
    print('  intro splash: fades in, shows the GalaxyTrail logo from frame %d, a press skips it, fades out (timed end at '
          'frame %s)' % (T_LOGO, leave))
    if not keep:
        subprocess.run(['rm', '-rf', tmp])
    return 0


if __name__ == '__main__':
    sys.exit(main())
