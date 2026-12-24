import math, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import butter, lfilter
W = 1080; FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
NAVY = (10, 16, 34); YEL = (255, 206, 31); GREY = (150, 160, 190); WHITE = (255, 255, 255)
GREEN = (46, 190, 110); RED = (229, 62, 52); BLUE = (84, 130, 255); CARD = (22, 32, 62); EDGE = (48, 62, 108); MID = (120, 130, 160)
_f = {}
def F(w, s):
    k = (w, int(s))
    if k not in _f: _f[k] = ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{w}.otf', int(s))
    return _f[k]
def eo(x): x = min(max(x, 0), 1); return 1 - (1 - x) ** 3
def eb(x):
    x = min(max(x, 0), 1); c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def prog(t, t0, d): return min(max((t - t0) / d, 0), 1)
def col(c, a): return tuple(c) + (int(255 * max(0, min(1, a))),)
def T(d, xy, text, font, fill, a=1, anchor='mm'): d.text(xy, text, font=font, fill=col(fill, a), anchor=anchor)
def RR(d, box, r, fill=None, a=1, outline=None, ow=3):
    d.rounded_rectangle(box, r, fill=col(fill, a) if fill else None, outline=col(outline, a) if outline else None, width=ow)
def logo_img(tid):
    return Image.open(f'{HERE}/logos/{tid}.png').convert('RGBA')
def LG(im, lg, cx, cy, size, a=1):
    if size < 4 or a <= 0: return
    w, h = lg.size; k = size / max(w, h); l2 = lg.resize((max(1, int(w * k)), max(1, int(h * k))), Image.LANCZOS)
    if a < 1: l2.putalpha(l2.getchannel('A').point(lambda v: int(v * a)))
    im.paste(l2, (int(cx - l2.width / 2), int(cy - l2.height / 2)), l2)
_icon = None
def brand(im, d, L):
    global _icon
    if _icon is None: _icon = Image.open(f'{HERE}/icon.png').convert('RGB')
    s = L['icon']; ic = _icon.resize((s, s), Image.LANCZOS); im.paste(ic, (44, L['brand_y']))
    T(d, (44 + s + 16, L['brand_y'] + s * 0.36), 'COUP90', F('ExtraBold', L['icon'] * 0.42), WHITE, 1, 'lm')
    T(d, (44 + s + 16, L['brand_y'] + s * 0.72), 'analyses foot par IA', F('Medium', L['icon'] * 0.27), GREY, 1, 'lm')
def make_bg(L):
    H = L['H']; a = np.zeros((H, W, 3), np.float32); y = np.linspace(0, 1, H)[:, None]
    a[:] = (np.array([10, 16, 34]) * (1 - y) + np.array([14, 24, 52]) * y)[:, None, :].reshape(H, 1, 3)
    im = Image.fromarray(a.astype(np.uint8), 'RGB'); d = ImageDraw.Draw(im, 'RGBA')
    d.ellipse((W / 2 - 330, L['logo_y'] - 330, W / 2 + 330, L['logo_y'] + 330), outline=(255, 255, 255, 12), width=3)
    d.line((0, L['logo_y'], W, L['logo_y']), fill=(255, 255, 255, 8), width=2)
    return im
def normpct(p): s = sum(p); return [x / s for x in p]
def chips(d, cx, y, rs, t, t0, dt, sz, gap):
    n = len(rs); x = cx - (n * sz + (n - 1) * gap) / 2
    for i, k in enumerate(rs):
        p = eb(prog(t, t0 + i * dt, 0.28))
        if p <= 0: continue
        s = sz * p; c = {'V': GREEN, 'N': MID, 'D': RED}[k]; xc = x + i * (sz + gap) + sz / 2; yc = y + sz / 2
        d.rounded_rectangle((xc - s / 2, yc - s / 2, xc + s / 2, yc + s / 2), sz * 0.22, fill=col(c, 1))
        if p > 0.6: d.text((xc, yc), k, font=F('ExtraBold', sz * 0.52), fill=col(WHITE, 1), anchor='mm')
def probbar(d, x0, x1, y, h, p, labels, t, t0, dur, cols, fs):
    g = eo(prog(t, t0, dur)); tot = x1 - x0 - 8; xs = x0; segs = []
    for i in range(3):
        w = tot * p[i] * g; segs.append((xs, xs + w)); xs += w + 4
    for i, (a, b) in enumerate(segs):
        if b - a < 3: continue
        d.rounded_rectangle((a, y, b, y + h), h * 0.3, fill=col(cols[i], 1))
        tc = NAVY if cols[i] == YEL else WHITE; txt = f'{round(p[i] * 100)} %'
        if g > 0.85 and (b - a) > 170: d.text(((a + b) / 2, y + h / 2), txt, font=F('ExtraBold', fs), fill=col(tc, 1), anchor='mm')
    if g > 0.85:
        for i, (a, b) in enumerate(segs):
            small = (b - a) <= 170; nm = labels[i]
            if i == 0: T(d, (segs[0][0] + 6, y + h + fs * 0.75), nm + (f'  {round(p[0] * 100)} %' if small else ''), F('SemiBold', fs * 0.72), GREY, 1, 'lm')
            elif i == 1:
                s0 = (segs[0][1] - segs[0][0]) <= 170
                if s0 and small: T(d, (segs[0][0] + 6, y + h + fs * 0.75 + fs * 0.95), nm + f'  {round(p[1] * 100)} %', F('SemiBold', fs * 0.72), GREY, 1, 'lm')
                else: T(d, ((a + b) / 2, y + h + fs * 0.75), nm + (f'  {round(p[1] * 100)} %' if small else ''), F('SemiBold', fs * 0.72), GREY)
            else: T(d, (x1 - 6, y + h + fs * 0.75 + (fs * 0.95 if small and (segs[1][1] - segs[1][0]) <= 170 else 0)), nm + (f'  {round(p[2] * 100)} %' if small else ''), F('SemiBold', fs * 0.72), GREY, 1, 'rm')
def hookbig(d, t, l1, l2, dur, size, cy):
    a = eo(prog(t, 0.1, 0.4)) * (1 - prog(t, dur - 0.3, 0.3))
    if a <= 0: return
    oy = (1 - eo(prog(t, 0.1, 0.5))) * 50
    T(d, (W / 2, cy - size * 0.62 + oy), l1, F('ExtraBold', size), WHITE, a); T(d, (W / 2, cy + size * 0.62 + oy), l2, F('ExtraBold', size), YEL, a)
# ---------------- données ----------------
FORM = json.load(open(f'{HERE}/form.json'))
for _k in FORM:
    FORM[_k] = sorted(FORM[_k], key=lambda x: x['date'])
def results(tid, n=5):
    out = []
    for f in FORM[f'form_{tid}'][-n:]:
        gf, ga = (f['hg'], f['ag']) if f['h'] == tid else (f['ag'], f['hg'])
        out.append(('V' if gf > ga else 'N' if gf == ga else 'D', gf, ga))
    return out
def h2h(a, b, n=3):
    k = f'h2h_{a}_{b}'; rev = False
    if k not in FORM: k = f'h2h_{b}_{a}'; rev = True
    rows = []
    for f in sorted(FORM.get(k, []), key=lambda x: x['date'])[-n:][::-1]:
        hg, ag = f['hg'], f['ag']; gf, gc = (ag, hg) if (f['h'] == b) else (hg, ag)
        rows.append((f['hn'], f['hg'], f['ag'], f['an'], gf, gc, f['date'][:4]))
    return rows
def goals_for(tid, n=6): return sum((f['hg'] if f['h'] == tid else f['ag']) for f in FORM[f'form_{tid}'][-n:])
# ---------------- chunks sous-titres ----------------
def chunks(words):
    out = []; cur = []
    for i, (w, s, e) in enumerate(words):
        cur.append((w, s, e)); nxt = words[i + 1][0] if i + 1 < len(words) else ''
        txt = ' '.join(x[0] for x in cur)
        end = w[-1] in '.?:' or (w[-1] == ',' and len(txt) > 14) or len(txt) > 28 or (w.endswith('%') and nxt[:1].isupper())
        if end: out.append(cur); cur = []
    if cur: out.append(cur)
    return out
# ---------------- audio ----------------
SR = 44100
def _n(sec): return int(sec * SR)
def _env(n, a=0.005, r=0.1):
    e = np.ones(n); na = max(1, _n(a)); nr = max(1, min(n, _n(r))); e[:na] = np.linspace(0, 1, na); e[-nr:] *= np.linspace(1, 0, nr); return e
def whoosh(d=0.45):
    n = _n(d); x = np.random.randn(n); b, a = butter(2, [500 / (SR / 2), 4500 / (SR / 2)], 'band'); x = lfilter(b, a, x)
    e = np.sin(np.linspace(0, np.pi, n)) ** 2; return x * e * 0.18
def pop(f=520):
    n = _n(0.16); t = np.arange(n) / SR; return np.sin(2 * np.pi * (f + 600 * np.exp(-t * 30)) * t) * _env(n, 0.002, 0.14) * 0.3
def tick():
    n = _n(0.05); t = np.arange(n) / SR; return np.sin(2 * np.pi * 1800 * t) * _env(n, 0.001, 0.045) * 0.18
def impact():
    n = _n(0.7); t = np.arange(n) / SR; return (np.sin(2 * np.pi * (60 + 80 * np.exp(-t * 12)) * t) * np.exp(-t * 6) * 0.55 + lfilter(*butter(2, 0.2), np.random.randn(n)) * np.exp(-t * 9) * 0.12)
def chime():
    n = _n(1.2); t = np.arange(n) / SR; x = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((880, 1), (1318.5, .6), (1760, .35))); return x * np.exp(-t * 3.2) * 0.12
def music(total):
    n = _n(total); t = np.arange(n) / SR; bpm = 104; bt = 60 / bpm; out = np.zeros(n)
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
    for i in range(int(total / (bt * 4)) + 1):
        a, b = _n(i * bt * 4), min(n, _n((i + 1) * bt * 4))
        if a >= n: break
        tt = t[a:b]; ch = chords[i % 4]
        pad = sum(np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.003 * tt) for f in ch) * 0.05
        pad *= np.minimum(1, (tt - tt[0]) * 8) * np.minimum(1, (tt[-1] - tt) * 8 + 0.2); out[a:b] += pad
    for k in range(int(total / bt) + 1):
        s = _n(k * bt)
        if s >= n: break
        m = min(n - s, _n(0.28)); tk = np.arange(m) / SR
        if k % 2 == 0: out[s:s + m] += np.sin(2 * np.pi * (48 + 60 * np.exp(-tk * 25)) * tk) * np.exp(-tk * 11) * 0.30
        h = _n(bt / 2) + s
        if h < n:
            mh = min(n - h, _n(0.04)); out[h:h + mh] += lfilter(*butter(2, 0.55, 'high'), np.random.randn(mh)) * np.exp(-np.arange(mh) / SR * 90) * 0.035
    return out
def mix_audio(total, events, voice=None, voff=0.0, mg=1.0, path=f'{HERE}/mix.wav'):
    n = _n(total); m = music(total)
    fi = np.minimum(1, np.arange(n) / SR / 0.6); fo = np.minimum(1, (total - np.arange(n) / SR) / 1.2); m = m * fi * fo * 0.9
    if voice is not None:
        v = np.zeros(n); s = _n(voff); k = min(len(voice), n - s); v[s:s + k] = voice[:k]
        env = np.convolve(np.abs(v), np.ones(_n(0.05)) / _n(0.05), 'same'); env = np.convolve(env > 0.02, np.ones(_n(0.35)) / _n(0.35), 'same'); m = m * (1 - 0.62 * np.clip(env, 0, 1))
    sfx = np.zeros(n); fns = {'w': whoosh, 'p': pop, 't': tick, 'i': impact, 'c': chime}
    for k, tm in events:
        x = fns[k](); s = _n(tm)
        if s < n: e = min(n, s + len(x)); sfx[s:e] += x[:e - s]
    mixed = m * mg + sfx * (0.8 if voice is not None else 1.0) + (v * 1.0 if voice is not None else 0)
    mixed = np.clip(mixed, -1, 1); wavfile.write(path, SR, (mixed * 32767).astype(np.int16)); return path
def load_voice(mp3):
    wv = mp3.replace('.mp3', '.wav'); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', mp3, '-ar', str(SR), '-ac', '1', wv], check=True)
    sr, x = wavfile.read(wv); x = x.astype(np.float32) / 32768
    hop = 441; env = np.array([np.sqrt(np.mean(x[i:i + hop] ** 2)) for i in range(0, len(x) - hop, hop)]); return x, env
