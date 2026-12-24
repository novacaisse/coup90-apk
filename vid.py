import sys, json, subprocess, os
from kit import *
LV = dict(H=1920, icon=78, brand_y=36, pill_y=253, pill_h=76, pill_fs=40, league_y=340, league_fs=34, logo_y=560, logo_sz=300, vs=64, name_y=760, name_fs=54, card=(840, 1180), s=1.0,
          wave_y=1250, wave_amp=120, sub=(1340, 1600), sub_fs=74, sub_lh=104, sub_chars=19, outro=(1650, 1790), o1=58, o2=38, foot_y=1845, foot_fs=28, hook_cy=900, hook_fs=140)
LF = dict(H=1350, icon=62, brand_y=24, pill_y=155, pill_h=64, pill_fs=34, league_y=226, league_fs=29, logo_y=362, logo_sz=206, vs=46, name_y=508, name_fs=42, card=(568, 860), s=0.86,
          wave_y=915, wave_amp=46, sub=(970, 1168), sub_fs=60, sub_lh=84, sub_chars=22, outro=(1190, 1306), o1=44, o2=28, foot_y=1327, foot_fs=24, hook_cy=640, hook_fs=116)
LAY = {'V': LV, 'F': LF}
NW = ['zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf', 'dix', 'onze', 'douze', 'treize', 'quatorze', 'quinze', 'seize']
TENS = {2: 'vingt', 3: 'trente', 4: 'quarante', 5: 'cinquante', 6: 'soixante'}
def nw(n):
    if n <= 16: return NW[n]
    if n < 20: return 'dix-' + NW[n - 10]
    if n < 70:
        t, u = divmod(n, 10); return TENS[t] + ('' if u == 0 else '-et-un' if u == 1 else '-' + NW[u])
    if n < 80: return 'soixante-' + ('et-onze' if n == 71 else nw(n - 60))
    if n == 80: return 'quatre-vingts'
    return 'quatre-vingt-' + nw(n - 80)
def cnt(n, one, many, zero='aucun'):
    fem = zero == 'aucune'; return f"{zero if n == 0 else ('une' if (n == 1 and fem) else nw(n))} {one if n <= 1 else many}"
def form_info(tid):
    rs = results(tid, 5); rev = rs[::-1]; sv = su = sd = 0
    for r in rev:
        if r[0] == 'V': sv += 1
        else: break
    for r in rev:
        if r[0] != 'D': su += 1
        else: break
    for r in rev:
        if r[0] == 'D': sd += 1
        else: break
    gf, ga = rev[0][1], rev[0][2]
    if sv >= 2: text, big = f"reste sur {nw(sv)} victoires de suite", f"{sv} victoires de suite"
    elif su >= 3: text, big = f"reste invaincu depuis {nw(su)} matchs", f"Invaincu depuis {su} matchs"
    elif rev[0][0] == 'V': text, big = "vient de s'imposer", "Dernier match : victoire"
    elif rev[0][0] == 'N': text, big = "vient de faire match nul", "Dernier match : nul"
    elif sd >= 2: text, big = f"reste sur {nw(sd)} défaites de suite", f"{sd} défaites de suite"
    else: text, big = "vient de s'incliner", "Dernier match : défaite"
    return dict(text=text, big=big, sub=f"Dernier match : {gf} – {ga}", chips=[r[0] for r in rs])
SPOKEN = {'Beşiktaş': 'Béchiktach', 'Kasımpaşa': 'Kassimpacha', 'Fenerbahçe': 'Fénerbahtché', 'Werder Brême': 'Werder Brèm', 'Mjallby': 'Miallbi', 'Tondela': 'Tondéla', 'Paris Saint-Germain': 'Paris', 'Mamelodi Sundowns': 'Mamelodi Sundowns', 'Atlético Madrid': 'l’Atlético Madrid', 'Al-Ahli': 'Al-Ahli', 'Al-Fayha': 'Al-Fayha', 'Başakşehir': 'Bachakchéhir', 'Muş': 'Mouch', 'Eskişehirspor': 'Eskichéhirspor', 'Cleopatra': 'Cléopâtra'}
def sp(n): return SPOKEN.get(n, n)
def pct(pr, fav): return round(normpct(pr)[fav] * 100)
# ---------------- scènes ----------------
def sub_lines(words, maxc):
    lines = []; line = []
    for w in words:
        if line and len(' '.join(x[0] for x in line + [w])) > maxc: lines.append(line); line = []
        line.append(w)
    lines.append(line); return lines
def finish_voice(im, d, S, t, pe):
    L = S['L']; env = S['env']; fr = int((t - S['off']) * 100); cy = L['wave_y']; amp = L['wave_amp']
    for i in range(41):
        j = fr + (i - 20) * 4; v = env[j] if 0 <= j < len(env) else 0.0
        h = amp * 0.09 + min(1.0, v / (env.max() * 0.7 + 1e-9)) * amp
        d.rounded_rectangle((90 + i * 22, cy - h / 2, 90 + i * 22 + 12, cy + h / 2), 6, fill=col(YEL if i < 21 else (90, 105, 155), 1))
    cur = None
    for ch in S['chunks']:
        if ch[0][1] - 0.05 <= t: cur = ch
    y0, y1 = L['sub']
    if cur and t < pe + 1.4:
        RR(d, (50, y0, 1030, y1), 52, (0, 0, 0), 0.72); lines = sub_lines(cur, L['sub_chars']); k3 = 0.8 if len(lines) > 2 else 1.0; f = F('ExtraBold', int(L['sub_fs'] * k3)); cy2 = (y0 + y1) / 2; lh = L['sub_lh'] * k3
        for li, ln in enumerate(lines):
            yy = cy2 - (len(lines) - 1) * lh / 2 + li * lh; xx = W / 2 - d.textlength(' '.join(x[0] for x in ln), font=f) / 2
            for w, ws, we in ln:
                d.text((xx, yy), w + ' ', font=f, fill=col(YEL if ws <= t < we else WHITE, 1), anchor='lm'); xx += d.textlength(w + ' ', font=f)
    outro(d, t, L, pe + 0.5)
def outro(d, t, L, t0):
    T(d, (W / 2, L['foot_y']), 'Analyse statistique : aucune certitude · coup90.app', F('Medium', L['foot_fs']), GREY, 0.9)
def header(im, d, L, t, title, league_txt, tw=300):
    a0 = eo(prog(t, 0.2, 0.4)); brand(im, d, L); y = L['pill_y']; h = L['pill_h']
    RR(d, (W / 2 - tw, y - h / 2, W / 2 + tw, y + h / 2), h / 2, YEL, a0); T(d, (W / 2, y), title, F('ExtraBold', L['pill_fs']), NAVY, a0)
    if league_txt: T(d, (W / 2, L['league_y']), league_txt, F('SemiBold', L['league_fs']), GREY, a0)
def duel(im, d, L, t, lh, la, hn, an, t0=0.4):
    for lg, cx, tt in ((lh, 270, t0), (la, 810, t0 + 0.15)): LG(im, lg, cx, L['logo_y'], L['logo_sz'] * eb(prog(t, tt, 0.5)), eo(prog(t, tt, 0.2)))
    T(d, (W / 2, L['logo_y']), 'VS', F('ExtraBold', L['vs']), YEL, 1, 'mm') if eo(prog(t, t0 + 0.3, 0.3)) > 0.5 else None
    na = eo(prog(t, t0 + 0.5, 0.4)); T(d, (270, L['name_y']), hn, F('ExtraBold', L['name_fs']), WHITE, na); T(d, (810, L['name_y']), an, F('ExtraBold', L['name_fs']), WHITE, na)
def card(d, L, a, oy=0): y0, y1 = L['card']; RR(d, (60, y0 + oy, 1020, y1 + oy), 34, CARD, a, EDGE)
def form_card(im, d, L, t, t0, nm, f, a):
    s = L['s']; y0 = L['card'][0]; oy = (1 - eo(prog(t, t0, 0.4))) * 40
    card(d, L, a, oy); T(d, (W / 2, y0 + 42 * s + oy), f"{nm} · 5 derniers matchs", F('SemiBold', 34 * s), GREY, a)
    chips(d, W / 2, y0 + 80 * s + oy, f['chips'], t, t0 + 0.2, 0.18, 66 * s, 14 * s)
    T(d, (W / 2, y0 + 232 * s + oy), f['big'], F('ExtraBold', 50 * s), YEL, a); T(d, (W / 2, y0 + 296 * s + oy), f['sub'], F('Medium', 32 * s), GREY, a)
def prob_card(d, L, t, t0, pr, hn, an, fav, a, tp):
    s = L['s']; y0 = L['card'][0]; card(d, L, a); T(d, (W / 2, y0 + 45 * s), 'Probabilités du modèle', F('SemiBold', 34 * s), GREY, a)
    cols = [YEL, MID, BLUE] if fav == 0 else [BLUE, MID, YEL]
    probbar(d, 90, 990, y0 + 100 * s, 104 * s, pr, [hn, 'Nul', an], t, tp, 1.0, cols, 44 * s)
def h2h_card(d, L, t, t0, rows, a):
    s = L['s']; y0 = L['card'][0]; oy = (1 - eo(prog(t, t0, 0.4))) * 40; card(d, L, a, oy); T(d, (W / 2, y0 + 40 * s + oy), 'Face-à-face · 3 derniers duels', F('SemiBold', 34 * s), GREY, a)
    for i, (hn, hg, ag, an, gf, gc, yr) in enumerate(rows):
        p = eo(prog(t, t0 + 0.3 + i * 0.45, 0.35)); T(d, (W / 2, y0 + (112 + i * 72) * s + oy), f"{hn}  {hg} – {ag}  {an}", F('Bold', 38 * s), WHITE, a * p)
def goals_card(d, L, t, t0, nm, n, a):
    s = L['s']; y0 = L['card'][0]; oy = (1 - eo(prog(t, t0, 0.4))) * 40; card(d, L, a, oy)
    T(d, (W / 2, y0 + 42 * s + oy), f"{nm} · 6 derniers matchs", F('SemiBold', 34 * s), GREY, a)
    T(d, (W / 2, y0 + 170 * s + oy), f"{n} buts marqués", F('ExtraBold', 78 * s), YEL, a * eo(prog(t, t0 + 0.4, 0.4))); T(d, (W / 2, y0 + 262 * s + oy), 'tous matchs confondus', F('Medium', 32 * s), GREY, a)
# ----- B : match du jour (voix)
def setup_B(c, L, name):
    x, env = load_voice(f'{HERE}/voice_{name}.mp3'); off = 1.2
    ws = [(w, off + a, off + b) for w, a, b in json.load(open(f'{HERE}/voice_{name}_words.json'))]
    st = [0] + [i + 1 for i, (w, _, _) in enumerate(ws[:-1]) if w[-1] in '.?']
    g = lambda k: ws[st[k]][1]; pctw = [i for i, (w, _, _) in enumerate(ws) if '%' in w][0]
    ph = dict(p1=g(1), p2=g(2), p3=g(3), p4=g(4) + 1.0, pe=(g(6) if len(st) > 6 else ws[-1][2] + 0.2), tp=ws[pctw][1])
    return dict(c=c, L=L, dur=off + len(x) / SR + 1.0, x=x, off=off, env=env, words=ws, chunks=chunks(ws), ph=ph, lh=logo_img(c['h']), la=logo_img(c['a']), pr=normpct(c['pr']), bg=make_bg(L), voice=x, voff=off)
def frame_B(S, t):
    c = S['c']; L = S['L']; im = S['bg'].copy(); d = ImageDraw.Draw(im, 'RGBA'); ph = S['ph']
    header(im, d, L, t, 'LE MATCH DU JOUR', f"{c['league']} · {c['day']} · {c['time'].replace(':', 'h')}")
    duel(im, d, L, t, S['lh'], S['la'], c['hn'], c['an'])
    def phase(t0, t1): return eo(prog(t, t0, 0.3)) * (1 - prog(t, t1 - 0.25, 0.25))
    for tm, (t0, t1), nm in (('fh', (ph['p1'], ph['p2']), c['hn']), ('fa', (ph['p2'], ph['p3']), c['an'])):
        a = phase(t0, t1)
        if a > 0: form_card(im, d, L, t, t0, nm, c[tm], a)
    a = phase(ph['p3'], ph['p4'])
    if a > 0: prob_card(d, L, t, ph['p3'], S['pr'], c['hn'], c['an'], c['fav'], a, ph['tp'] - 0.3)
    a = phase(ph['p4'], ph['pe'] + 0.2)
    if a > 0:
        if c['rows']: h2h_card(d, L, t, ph['p4'], c['rows'], a)
        else: goals_card(d, L, t, ph['p4'], c['hn'] if c['fav'] == 0 else c['an'], c['goals'], a)
    finish_voice(im, d, S, t, ph['pe']); return im
def audio_B(S):
    ph = S['ph']; ev = [('w', 0.2), ('p', 0.5), ('p', 0.65), ('w', ph['p1'])] + [('t', ph['p1'] + 0.2 + 0.18 * i) for i in range(5)]
    return ev + [('w', ph['p2']), ('w', ph['p3']), ('i', ph['tp'] + 0.1), ('w', ph['p4']), ('c', ph['pe'] + 0.5)]
# ----- T : top 3 (voix)
def setup_T(c, L, name):
    x, env = load_voice(f'{HERE}/voice_{name}.mp3'); off = 1.1
    ws = [(w, off + a, off + b) for w, a, b in json.load(open(f'{HERE}/voice_{name}_words.json'))]
    st = [0] + [i + 1 for i, (w, _, _) in enumerate(ws[:-1]) if w[-1] in '.?']; pcts = [i for i, (w, _, _) in enumerate(ws) if '%' in w]; segs = []
    for k, s in enumerate(c['segs']):
        s = dict(s); s['t0'] = ws[st[1 + 2 * k]][1] - 0.15; s['t1'] = (ws[st[3 + 2 * k]][1] - 0.15) if k < 2 else ((ws[st[7]][1] if len(st) > 7 else ws[-1][2] + 0.3) - 0.0)
        s['tp'] = ws[pcts[k]][1]; s['prn'] = normpct(s['pr']); s['lh'] = logo_img(s['h']); s['la'] = logo_img(s['a']); segs.append(s)
    return dict(c=c, L=L, dur=off + len(x) / SR + 0.9, x=x, off=off, env=env, words=ws, chunks=chunks(ws), segs=segs, intro_end=segs[0]['t0'], bg=make_bg(L), voice=x, voff=off)
def frame_T(S, t):
    c = S['c']; L = S['L']; im = S['bg'].copy(); d = ImageDraw.Draw(im, 'RGBA'); header(im, d, L, t, 'TOP 3 DU JOUR', None, 260)
    ia = (1 - prog(t, S['intro_end'], 0.3)) * eo(prog(t, 0.4, 0.4))
    cy = L['logo_y']
    if ia > 0.01: T(d, (W / 2, cy - 90), '3 matchs', F('ExtraBold', L['hook_fs']), WHITE, ia)
    if ia > 0.01: T(d, (W / 2, cy + L['hook_fs'] * 0.55), 'à suivre ' + c['dayword'], F('ExtraBold', L['hook_fs'] * 0.62), YEL, ia)
    s = L['s']
    for k, sg in enumerate(S['segs']):
        a = eo(prog(t, sg['t0'], 0.35)) * (1 - prog(t, sg['t1'] - 0.3, 0.3))
        if a <= 0.01: continue
        sl = (1 - eo(prog(t, sg['t0'], 0.4))) * 120
        T(d, (W / 2, L['league_y']), f"{sg['lg']} · {c['dayword']} · {sg['time'].replace(':', 'h')}", F('SemiBold', L['league_fs']), GREY, a)
        LG(im, sg['lh'], 270 - sl, L['logo_y'], L['logo_sz'] * eb(prog(t, sg['t0'] + 0.05, 0.5)), a); LG(im, sg['la'], 810 + sl, L['logo_y'], L['logo_sz'] * eb(prog(t, sg['t0'] + 0.2, 0.5)), a)
        T(d, (W / 2, L['logo_y']), 'VS', F('ExtraBold', L['vs']), YEL, a); T(d, (270, L['name_y']), sg['hn'], F('ExtraBold', L['name_fs']), WHITE, a); T(d, (810, L['name_y']), sg['an'], F('ExtraBold', L['name_fs']), WHITE, a)
        fo = 1 - eo(prog(t, sg['tp'] - 0.5, 0.25)); pb = eo(prog(t, sg['tp'] - 0.25, 0.3)); nm = sg['hn'] if sg['fav'] == 0 else sg['an']; y0 = L['card'][0]
        if fo > 0.02:
            oy = (1 - eo(prog(t, sg['t0'] + 0.5, 0.4))) * 40; card(d, L, a * 1, oy); f = sg['form']
            T(d, (W / 2, y0 + 40 * s + oy), f"{nm} · 5 derniers matchs", F('SemiBold', 32 * s), GREY, a * fo)
            if fo > 0.6: chips(d, W / 2, y0 + 78 * s + oy, f['chips'], t, sg['t0'] + 0.9, 0.16, 66 * s, 14 * s)
            T(d, (W / 2, y0 + 228 * s + oy), f['big'], F('ExtraBold', 50 * s), YEL, a * fo * eo(prog(t, sg['t0'] + 0.9, 0.35))); T(d, (W / 2, y0 + 292 * s + oy), f['sub'], F('Medium', 32 * s), GREY, a * fo * eo(prog(t, sg['t0'] + 1.0, 0.35)))
        if pb > 0.02:
            card(d, L, a * pb); T(d, (W / 2, y0 + 45 * s), 'Probabilités du modèle', F('SemiBold', 32 * s), GREY, a * pb)
            cols = [YEL, MID, BLUE] if sg['fav'] == 0 else [BLUE, MID, YEL]; probbar(d, 90, 990, y0 + 100 * s, 104 * s, sg['prn'], [sg['hn'], 'Nul', sg['an']], t, sg['tp'] - 0.1, 0.9, cols, 44 * s)
    finish_voice(im, d, S, t, S['segs'][2]['t1'] - 0.2); return im
def audio_T(S):
    ev = [('w', 0.2), ('p', 0.5)]
    for s in S['segs']: ev += [('w', s['t0']), ('p', s['t0'] + 0.25)] + [('t', s['t0'] + 0.9 + 0.16 * i) for i in range(3)] + [('w', s['tp'] - 0.4), ('i', s['tp'] + 0.4)]
    return ev + [('c', S['segs'][2]['t1'] + 0.3)]
# ----- P : programme (sans voix)
def setup_P(c, L, name):
    rows = []
    for m in c['rows']:
        pr = normpct(m['pr']); fav = 0 if pr[0] > pr[2] else 2
        rows.append(dict(time=m['time'].replace(':', 'h'), hn=m['hn'], an=m['an'], lh=logo_img(m['h']), la=logo_img(m['a']), fl=logo_img(m['h'] if fav == 0 else m['a']), p=pr[fav]))
    n = len(rows); step = 1.9; dur = 1.7 + n * step + 3.6
    return dict(c=c, L=L, rows=rows, step=step, dur=dur, bg=make_bg(L), voice=None, voff=0)
def frame_P(S, t):
    c = S['c']; L = S['L']; im = S['bg'].copy(); d = ImageDraw.Draw(im, 'RGBA'); rows = S['rows']; n = len(rows); step = S['step']
    header(im, d, L, t, 'LE PROGRAMME DU JOUR', None, 340); hookbig(d, t, 'LE PROGRAMME', 'DU JOUR', 1.5, L['hook_fs'] * 0.8, L['hook_cy'])
    a0 = eo(prog(t, 1.4, 0.4)); T(d, (W / 2, L['pill_y'] + L['pill_h'] * 0.5 + 38), f"{c['daylabel']} · heure d'Abidjan", F('SemiBold', L['league_fs']), GREY, a0)
    T(d, (W / 2, L['pill_y'] + L['pill_h'] * 0.5 + 38 + L['league_fs'] * 1.35), 'À droite : le favori de notre modèle et sa probabilité', F('Medium', L['league_fs'] * 0.8), GREY, a0)
    y0 = L['pill_y'] + L['pill_h'] * 0.5 + 38 + L['league_fs'] * 2.5; yend = L['outro'][0] - 18; rh = min((yend - y0) / n, 290); k = min(rh / 178, 1.12)
    for i, r in enumerate(rows):
        t0 = 1.7 + i * step; p = eo(prog(t, t0, 0.45))
        if p <= 0: continue
        y = y0 + i * rh; ox = (1 - p) * 220; cy = y + rh / 2
        RR(d, (50 + ox, y + 6, 1030 + ox, y + rh - 6), 32, CARD, p, EDGE); T(d, (80 + ox, cy), r['time'], F('ExtraBold', 34 * k), YEL, p, 'lm')
        LG(im, r['lh'], 290 + ox, cy, 92 * k, p); LG(im, r['la'], 396 + ox, cy, 92 * k, p)
        T(d, (462 + ox, cy - 30 * k), r['hn'], F('Bold', 35 * k), WHITE, p, 'lm'); T(d, (462 + ox, cy + 28 * k), r['an'], F('Bold', 35 * k), WHITE, p, 'lm')
        q = eb(prog(t, t0 + 0.35, 0.35))
        if q > 0:
            cx = 915; wq, hq = 200 * q, 108 * q * min(k, 1.1)
            d.rounded_rectangle((cx - wq / 2, cy - hq / 2, cx + wq / 2, cy + hq / 2), 30, fill=col(NAVY, 1), outline=col(YEL, 1), width=4)
            if q > 0.7: LG(im, r['fl'], cx - 58, cy, 58 * k); d.text((cx + 38, cy), f"{round(r['p'] * 100)} %", font=F('ExtraBold', 42 * k), fill=col(YEL, 1), anchor='mm')
    outro(d, t, L, 1.7 + n * step + 0.4); return im
def audio_P(S):
    ev = [('w', 0.05), ('w', 1.4), ('p', 1.6)]
    for i in range(len(S['rows'])): ev += [('w', 1.7 + i * S['step']), ('p', 2.05 + i * S['step'])]
    return ev + [('i', 1.7 + len(S['rows']) * S['step'] - 0.5), ('c', 1.7 + len(S['rows']) * S['step'] + 0.4)]
KIND = {'B': (setup_B, frame_B, audio_B), 'T': (setup_T, frame_T, audio_T), 'P': (setup_P, frame_P, audio_P)}
def render(c, fmt, name, out):
    L = LAY[fmt]; su, fr, au = KIND[c['kind']]; S = su(c, L, name); H = L['H']; n = int(S['dur'] * FPS); raw = f'{HERE}/raw_{name}_{fmt}.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', raw], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(fr(S, i / FPS).tobytes())
    p.stdin.close(); p.wait(); mixp = f'{HERE}/mix_{name}_{fmt}.wav'
    mix_audio(S['dur'], au(S), S['voice'], S['voff'], 0.30 if S['voice'] is not None else 1.0, mixp)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', raw, '-i', mixp, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=7', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
    print('OK', out, round(S['dur'], 1)); return S
def still(c, fmt, name, ts, out):
    L = LAY[fmt]; su, fr, au = KIND[c['kind']]; S = su(c, L, name); H = L['H']; k = 0.5 if fmt == 'V' else 0.6
    ims = [fr(S, t).resize((int(W * k * 0.7), int(H * k * 0.7))) for t in ts]; w, h = ims[0].size
    sh = Image.new('RGB', (len(ims) * (w + 8), h)); [sh.paste(im, (i * (w + 8), 0)) for i, im in enumerate(ims)]; sh.save(out)
