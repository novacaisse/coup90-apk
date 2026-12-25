#!/usr/bin/env python3
"""Coup90 – pipeline vidéo quotidien automatisé (étapes déterministes + contrôles).

Usage (voir RUNBOOK.md) :
  python3 auto.py already  morning|evening          -> code retour 0 si déjà fait aujourd'hui
  python3 auto.py plan     morning|evening          -> choisit les matchs, écrit plan.json + scripts voix
  python3 auto.py voices   <status.json>            -> télécharge les mp3 + timings, vérifie l'alignement
  python3 auto.py build                             -> rend les vidéos + contrôles techniques
  python3 auto.py push                              -> héberge les fichiers (branche medias) et vérifie les URL
  python3 auto.py publish-plan                      -> écrit publish.json (titres, descriptions, heures)
  python3 auto.py lint                              -> vérifie vocabulaire interdit + heures de coup d'envoi
La clé API-Football est lue dans la variable d'environnement APIFOOTBALL_KEY (jamais écrite dans un fichier).
"""
import os, sys, json, re, hashlib, subprocess, shutil, time, difflib, unicodedata, datetime as dt, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
API = 'https://v3.football.api-sports.io'
PH_MD5 = 'a3208b617675b595f3d1a11c7d6642fb'  # logo "image not available" d'API-Football
FB_PAGE = '598379046682406'; YT_ACCOUNT = '197139'
VOICE_ID = 'JpY1JVZYl2cULQ6TRyVj'; FLOW_ID = 'YOhGrPfS5g0YkvdPwGss'; MODEL = 'eleven_v4'
RAW = 'https://raw.githubusercontent.com/novacaisse/coup90-apk/medias'
# mots interdits dans vidéos / titres / descriptions (jamais de vocabulaire de paris ni d'appel à commenter)
BANNED = re.compile(r"pronostic|paris sportif|parier|\bcotes?\b(?!\s*d['’]ivoire)|\bgains?\b|bookmaker|1xbet|commentaire|ton avis|vote en|tipster|\bmise[sr]?\b|\bV1\b|\bV2\b", re.I)

LEAGUE = {2: 100, 3: 90, 848: 80, 39: 100, 140: 98, 135: 96, 78: 96, 61: 94, 1: 100, 4: 100, 9: 100, 15: 95, 5: 70, 12: 90, 20: 75, 6: 95, 45: 80, 48: 70, 143: 80, 137: 75, 81: 75, 66: 70,
          94: 85, 88: 80, 144: 70, 203: 85, 206: 80, 197: 70, 307: 85, 233: 85, 200: 80, 202: 70, 186: 70, 301: 65, 253: 70, 71: 80, 128: 75, 13: 90, 11: 70, 40: 60, 41: 40, 79: 50, 136: 55, 141: 55, 62: 50, 207: 50, 235: 50}
FAMOUS = {85, 541, 529, 50, 33, 40, 42, 49, 47, 157, 165, 496, 505, 489, 645, 611, 549, 998, 211, 212, 228, 1577, 976, 968, 2932, 2939, 194, 197, 127, 451, 435, 530, 9568, 1006, 1004, 2282}
LG_FR = {206: 'Coupe de Turquie', 203: 'Süper Lig', 94: 'Primeira Liga', 233: 'Premier League Égypte', 200: 'Botola Pro', 202: 'Ligue 1 Tunisie', 307: 'Saudi Pro League', 301: 'Pro League Émirats',
         12: 'Ligue des champions CAF', 20: 'Coupe de la Confédération CAF', 2: 'Ligue des champions', 3: 'Europa League', 848: 'Conference League', 39: 'Premier League', 140: 'Liga', 135: 'Serie A',
         78: 'Bundesliga', 61: 'Ligue 1', 143: 'Coupe du Roi', 137: 'Coupe d\'Italie', 66: 'Coupe de France', 45: 'FA Cup', 48: 'Coupe de la Ligue', 88: 'Eredivisie', 144: 'Jupiler Pro League',
         197: 'Super League Grèce', 384: "Coupe d'Israël", 186: 'Ligue 1 Algérie', 71: 'Brasileirão', 128: 'Liga Argentine', 13: 'Copa Libertadores', 253: 'MLS', 567: 'Ligue tanzanienne'}
SPOKEN_FALLBACK = {'ş': 'ch', 'Ş': 'Ch', 'ç': 'tch', 'Ç': 'Tch', 'ğ': '', 'Ğ': '', 'ı': 'i', 'İ': 'I'}

def log(*a): print(*a, flush=True)
def die(msg, code=2): log('ERREUR:', msg); sys.exit(code)
def jload(p, default=None):
    return json.load(open(p)) if os.path.exists(p) else default
def jsave(p, o): json.dump(o, open(p, 'w'), ensure_ascii=False, indent=1)
def now_utc(): return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')
def parse_ko(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))

def api_get(path):
    key = os.environ.get('APIFOOTBALL_KEY') or die('APIFOOTBALL_KEY absente')
    last = None
    for i in range(4):
        try:
            r = urllib.request.Request(API + path, headers={'x-apisports-key': key})
            j = json.load(urllib.request.urlopen(r, timeout=60))
            if j.get('errors') and not j.get('response') and j['errors']: raise RuntimeError(str(j['errors']))
            return j
        except Exception as e:
            last = e; time.sleep(2 + 3 * i)
    die(f'API-Football indisponible : {last}')

def fetch_day(d):
    fx = api_get(f'/fixtures?date={d}')['response']; odds = []; p = 1
    while True:
        j = api_get(f'/odds?date={d}&bet=1&page={p}'); odds += j['response']
        if p >= j['paging']['total']: break
        p += 1
    return fx, odds

def candidates(d, min_ko, prob_min, books_min):
    fx, odds = fetch_day(d); fxm = {f['fixture']['id']: f for f in fx}; out = []
    for o in odds:
        f = fxm.get(o['fixture']['id'])
        if not f or f['fixture']['status']['short'] != 'NS': continue
        ko = parse_ko(f['fixture']['date'])
        if ko < min_ko: continue
        ps = []
        for bk in o['bookmakers']:
            for b in bk['bets']:
                if b['id'] == 1:
                    v = {x['value']: float(x['odd']) for x in b['values']}
                    if all(k in v for k in ('Home', 'Draw', 'Away')):
                        inv = [1 / v['Home'], 1 / v['Draw'], 1 / v['Away']]; s = sum(inv); ps.append([x / s for x in inv])
        if len(ps) < books_min: continue
        m = [sum(p[i] for p in ps) / len(ps) for i in range(3)]
        if max(m[0], m[2]) < prob_min: continue
        h, a, lg = f['teams']['home'], f['teams']['away'], f['league']
        fame = LEAGUE.get(lg['id'], 20) + 12 * ((h['id'] in FAMOUS) + (a['id'] in FAMOUS))
        out.append(dict(fid=f['fixture']['id'], ko=f['fixture']['date'], lid=lg['id'], lg=lg['name'], h=h['id'], hn=h['name'], a=a['id'], an=a['name'], m=[round(x, 4) for x in m], nb=len(ps), fame=fame))
    return out

def candidates_relaxed(d, min_ko, need):
    for prob, books in ((0.55, 6), (0.50, 4), (0.50, 3)):
        c = candidates(d, min_ko, prob, books)
        if len(c) >= need: return c, (prob, books)
    return c, (0.50, 3)

def short_name(n):
    n = n.replace('Jeunesse Sportive', 'JS').replace('Sporting Club', 'SC')
    n = re.sub(r'\b(FC|CF|SC|AC|AS|Club|Football|SK|FK|BK)\b\.?', '', n).strip(); n = re.sub(r'\s+', ' ', n)
    if len(n) > 15 and ' ' in n:
        parts = n.split(' ')
        if parts[0].lower() in ('hapoel', 'maccabi', 'ceramica', 'real', 'club', 'al', 'ittihad', 'sporting', 'atletico', 'racing') and len(parts) > 1 and parts[0].lower() != 'al': n = ' '.join(parts[1:])
    if len(n) > 20: n = n[:20].rsplit(' ', 1)[0] if ' ' in n[:20] else n[:20]
    return n
def spoken(n):
    for k, v in SPOKEN_FALLBACK.items(): n = n.replace(k, v)
    return n

# ---------------- données équipes ----------------
def slim(f):
    return dict(date=f['fixture']['date'], h=f['teams']['home']['id'], a=f['teams']['away']['id'], hn=f['teams']['home']['name'], an=f['teams']['away']['name'], hg=f['goals']['home'], ag=f['goals']['away'], lg=f['league']['name'])
def ensure_team(tid, FORM):
    k = f'form_{tid}'
    if k not in FORM:
        FORM[k] = [slim(f) for f in api_get(f'/fixtures?team={tid}&last=6&status=FT')['response'] if f['goals']['home'] is not None]
    lp = f'logos/{tid}.png'
    if not os.path.exists(lp):
        try: urllib.request.urlretrieve(f'https://media.api-sports.io/football/teams/{tid}.png', lp)
        except Exception: pass
    bad = (not os.path.exists(lp)) or os.path.getsize(lp) < 1200 or hashlib.md5(open(lp, 'rb').read()).hexdigest() == PH_MD5
    return len(FORM[k]) >= 5, bad
def make_crest(tid, name):
    from PIL import Image, ImageDraw, ImageFont
    S = 256; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((8, 8, S - 8, S - 8), fill=(18, 36, 88, 255), outline=(255, 206, 31, 255), width=10)
    f = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf', 120)
    d.text((S / 2, S / 2), (name.strip()[:1] or '?').upper(), font=f, fill=(255, 206, 31, 255), anchor='mm'); im.save(f'logos/{tid}.png')
def ensure_h2h(a, b, FORM):
    k = f'h2h_{a}_{b}'
    if k not in FORM: FORM[k] = [slim(f) for f in api_get(f'/fixtures/headtohead?h2h={a}-{b}&last=6')['response'] if f['goals']['home'] is not None]

def prep_matches(cands, n, FORM, need_h2h):
    """Parcourt les candidats (déjà triés par intérêt) et garde ceux dont les données sont exploitables."""
    chosen = []
    for c in cands:
        if len(chosen) >= n: break
        ok1, bad1 = ensure_team(c['h'], FORM); ok2, bad2 = ensure_team(c['a'], FORM)
        if not (ok1 and ok2):
            log('  écarté (historique insuffisant) :', c['hn'], '-', c['an']); continue
        if bad1: make_crest(c['h'], c['hn']); log('  logo manquant -> écusson neutre :', c['hn'])
        if bad2: make_crest(c['a'], c['an']); log('  logo manquant -> écusson neutre :', c['an'])
        if need_h2h: ensure_h2h(c['h'], c['a'], FORM)
        chosen.append(c)
    return chosen

def fr_day(d):
    j = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'][d.weekday()]
    m = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'][d.month - 1]
    return j, f'{d.day} {m}'

def mrow(c, key='time'):
    ko = parse_ko(c['ko']); m = c['m']; s = sum(m)
    return dict(h=c['h'], a=c['a'], hn=short_name(c['hn']), an=short_name(c['an']), time=ko.strftime('%H:%M'), pr=[round(x / s, 2) for x in m], fav=0 if m[0] >= m[2] else 2, lg=LG_FR.get(c['lid'], c['lg'])[:30], ko=c['ko'], fid=c['fid'], nb=c['nb'])

# ---------------- PLAN ----------------
def cmd_plan(kind):
    now = now_utc(); today = now.date(); plan = dict(kind=kind, generated=iso(now), date=str(today), warnings=[], videos={})
    FORM = jload('form.json', {}) or {}
    if kind == 'morning':
        fb_pub = max(now + dt.timedelta(minutes=25), dt.datetime.combine(today, dt.time(13, 0), dt.timezone.utc))
        pool, thr = candidates_relaxed(str(today), now + dt.timedelta(minutes=75), 3)
        if thr != (0.55, 6): plan['warnings'].append(f'seuils assouplis : proba>={thr[0]} et >={thr[1]} opérateurs')
        pool.sort(key=lambda c: (-c['fame'], -c['nb'], -max(c['m'][0], c['m'][2])))
        log(f'{len(pool)} candidats aujourd’hui (seuils {thr})')
        if len(pool) < 3:
            plan['warnings'].append('moins de 3 matchs exploitables aujourd’hui : aucune vidéo du matin'); jsave('plan.json', plan); return
        # Programme : 5 matchs maximum, rangés par heure
        prog = prep_matches(pool, 5, FORM, False); prog.sort(key=lambda c: c['ko'])
        # Matchs du jour : 3 matchs distincts, le plus connu pour Facebook (coup d'envoi >= publication + 45 min)
        late = [c for c in pool if parse_ko(c['ko']) >= fb_pub + dt.timedelta(minutes=45)]
        fbpick = prep_matches(late[:6], 1, FORM, True)
        rest = [c for c in pool if not fbpick or c['fid'] != fbpick[0]['fid']]
        far = [c for c in rest if parse_ko(c['ko']) >= now + dt.timedelta(minutes=120)] + [c for c in rest if parse_ko(c['ko']) < now + dt.timedelta(minutes=120)]
        others = prep_matches(far, 2, FORM, True)
        bsel = fbpick + others
        if not fbpick: plan['warnings'].append('aucun match adapté au créneau Facebook de 13h : Match du jour Facebook non créé');
        plan['fb_match_time'] = iso(fb_pub)
        jour, dlab = fr_day(today); plan['daylabel'] = f"{jour.capitalize()} {dlab}"; plan['dayfr'] = f'{jour} {dlab}'
        plan['videos']['P'] = dict(kind='P', rows=[mrow(c) for c in prog], daylabel=plan['daylabel'])
        names = (['B_fb'] if fbpick else []) + ['B_tt', 'B_yt']
        for nm, c in zip(names, bsel): plan['videos'][nm] = dict(kind='B', **mrow(c))
    else:
        tomorrow = today + dt.timedelta(days=1)
        pool, thr = candidates_relaxed(str(tomorrow), dt.datetime.combine(tomorrow, dt.time(0, 0), dt.timezone.utc), 3)
        if thr != (0.55, 6): plan['warnings'].append(f'seuils assouplis : proba>={thr[0]} et >={thr[1]} opérateurs')
        pool.sort(key=lambda c: (-c['fame'], -c['nb'], -max(c['m'][0], c['m'][2])))
        log(f'{len(pool)} candidats demain (seuils {thr})')
        sel = prep_matches(pool, 3, FORM, False)
        if len(sel) < 3:
            plan['warnings'].append('moins de 3 matchs exploitables demain : pas de Top 3'); jsave('plan.json', plan); return
        sel.sort(key=lambda c: c['ko']); jour, dlab = fr_day(tomorrow)
        plan['daylabel'] = f"{jour.capitalize()} {dlab}"; plan['dayword'] = jour; plan['dayfr'] = f'{jour} {dlab}'
        plan['top3_time'] = iso(max(dt.datetime.combine(today, dt.time(18, 30), dt.timezone.utc), now + dt.timedelta(minutes=25)))
        plan['videos']['T'] = dict(kind='T', items=[mrow(c) for c in sel], dayword=jour, daylabel=plan['daylabel'])
    jsave('form.json', FORM); jsave('plan.json', plan)
    make_scripts(plan)

def make_scripts(plan):
    import lib, vid
    d = plan['date']; y, m_, dd = map(int, d.split('-')); lib.DAY = f'{dd}'
    scripts = {}
    real_sp = lib.sp
    for name, v in plan['videos'].items():
        if v['kind'] == 'B':
            lib.sp = lambda n: spoken(vid.SPOKEN.get(n, n)); obj = lib.B(v['h'], v['a'], v['hn'], v['an'], v['lg'], v['time'], v['pr'], v['fav'], v['hn'], v['an'])
            lib.sp = lambda n: n; disp = lib.B(v['h'], v['a'], v['hn'], v['an'], v['lg'], v['time'], v['pr'], v['fav'], v['hn'], v['an'])['script']
            pcts = [lib.pct(v['pr'], v['fav'])]
        elif v['kind'] == 'T':
            def mk(sp_fn):
                lib.sp = sp_fn
                return lib.T3([(i['h'], i['a'], i['hn'], i['an'], i['lg'], i['time'], i['pr'], i['fav'], i['hn'], i['an'], 'reçoit') for i in v['items']], v['dayword'], v['daylabel'])
            obj = mk(lambda n: spoken(vid.SPOKEN.get(n, n))); disp = mk(lambda n: n)['script']; pcts = [lib.pct(i['pr'], i['fav']) for i in v['items']]
        else: continue
        txt = obj['script']; dtxt = disp
        for p in pcts:
            dtxt = re.sub(r'\b' + re.escape(lib.nw(p)) + r' pour cent', f'{p} %', dtxt, count=1)
        scripts[name] = dict(prompt=txt, display=dtxt, pcts=pcts)
        # sécurité : le script ne doit contenir aucun mot interdit
        if BANNED.search(txt): die(f'mot interdit dans le script {name}: {BANNED.search(txt).group(0)}')
    lib.sp = real_sp
    plan['scripts'] = scripts; jsave('plan.json', plan)
    for n, s in scripts.items(): log(f'--- {n} ---\n{s["prompt"]}\n')
    log('Voix à générer :', ', '.join(scripts) or 'aucune', f'| voice_id={VOICE_ID} flow_id={FLOW_ID} model={MODEL} generations_count=1')

# ---------------- VOICES ----------------
def norm(t): return re.sub(r'[^\w%]', '', unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower())
def cmd_voices(path):
    plan = jload('plan.json') or die('plan.json absent'); raw = json.load(open(path))
    if isinstance(raw, list): raw = json.loads(raw[0]['text'])
    media = raw.get('media') or die('aucun média dans le JSON de statut')
    by_prompt = {norm(m['prompt']): m for m in media}
    for name, sc in plan['scripts'].items():
        m = by_prompt.get(norm(sc['prompt']))
        if not m: die(f'voix manquante pour {name} (aucun média avec le texte attendu)')
        ws = [(w['text'], float(w['start']), float(w['end'])) for w in m['words'] if w.get('type', 'word') == 'word']
        # fusion « <nombre> pour cent » -> « NN % »
        merged = []; i = 0; pc = list(sc['pcts'])
        while i < len(ws):
            t, s, e = ws[i]
            if i + 2 < len(ws) and norm(ws[i + 1][0]) == 'pour' and norm(ws[i + 2][0]).startswith('cent') and pc:
                tail = re.sub(r'^cent', '', ws[i + 2][0]); merged.append([f'{pc.pop(0)} %{tail}', s, ws[i + 2][2]]); i += 3; continue
            if t.strip() == ':' and merged: merged[-1][0] += ':'; merged[-1][2] = e; i += 1; continue
            merged.append([t, s, e]); i += 1
        if pc: die(f'{name}: {len(pc)} pourcentage(s) non retrouvé(s) dans la voix')
        # alignement mots entendus -> texte d'affichage (noms avec accents, etc.)
        disp = sc['display'].split(); a = [norm(x[0]) for x in merged]; b = [norm(x) for x in disp]
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False); out = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == 'equal': out += [[disp[j1 + k], merged[i1 + k][1], merged[i1 + k][2]] for k in range(i2 - i1)]
            elif tag in ('replace',) and j2 > j1 and i2 > i1:
                t0, t1 = merged[i1][1], merged[i2 - 1][2]; n = j2 - j1
                out += [[disp[j1 + k], t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + 1) / n] for k in range(n)]
            elif tag == 'delete': pass
            elif tag == 'insert':
                if out and all(norm(x) == '' for x in disp[j1:j2]):  # ponctuation seule (ex. « : ») : colle au mot précédent
                    out += [[x, out[-1][2], out[-1][2]] for x in disp[j1:j2]]
                else: die(f'{name}: mots du texte absents de la voix : {disp[j1:j2]}')
        ratio = sm.ratio()
        if len(out) != len(disp): die(f'{name}: alignement voix/texte incomplet ({len(out)}/{len(disp)})')
        url = m['url']
        subprocess.run(['curl', '-sS', '--fail', '-o', f'voice_{name}.mp3', url], check=True)
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f'voice_{name}.mp3']).decode())
        if abs(dur - out[-1][2]) > 1.5: die(f'{name}: durée mp3 {dur:.1f}s ≠ fin des mots {out[-1][2]:.1f}s')
        if ratio < 0.8: die(f'{name}: la voix ne correspond pas au texte (ratio {ratio:.2f})')
        jsave(f'voice_{name}_words.json', out)
        log(f'{name}: OK mp3 {dur:.1f}s, {len(out)} mots, ratio {ratio:.2f}')

# ---------------- BUILD ----------------
def run(cmd): subprocess.run(cmd, check=True)
def probe(p):
    j = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-print_format', 'json', '-show_streams', '-show_format', p]))
    v = [s for s in j['streams'] if s['codec_type'] == 'video'][0]; a = [s for s in j['streams'] if s['codec_type'] == 'audio']
    return int(v['width']), int(v['height']), float(j['format']['duration']), bool(a)
def mean_volume(p):
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', p, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    m = re.search(r'mean_volume: (-?[\d.]+) dB', r); return float(m.group(1)) if m else -99.0

def cmd_build():
    import lib, vid
    plan = jload('plan.json') or die('plan.json absent'); d = plan['date']; out = f'out/{d}'; os.makedirs(out, exist_ok=True)
    lib.DAY = d
    objs = {}
    for name, v in plan['videos'].items():
        if v['kind'] == 'P': objs[name] = dict(kind='P', rows=[dict(h=r['h'], a=r['a'], hn=r['hn'], an=r['an'], time=r['time'], pr=r['pr']) for r in v['rows']], daylabel=v['daylabel'])
        elif v['kind'] == 'B': objs[name] = lib.B(v['h'], v['a'], v['hn'], v['an'], v['lg'], v['time'], v['pr'], v['fav'], v['hn'], v['an'])
        else: objs[name] = lib.T3([(i['h'], i['a'], i['hn'], i['an'], i['lg'], i['time'], i['pr'], i['fav'], i['hn'], i['an'], 'reçoit') for i in v['items']], v['dayword'], v['daylabel'])
    if not os.path.exists('assets/pub_F.mp4'): die('assets/pub_F.mp4 absent')
    files = {}; slug = lambda s: re.sub(r'[^a-z0-9]+', '_', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()).strip('_')
    for name, o in objs.items():
        fmts = ['F', 'V'] if o['kind'] in ('P', 'T') else (['F'] if name == 'B_fb' else ['V'])
        for fmt in fmts:
            p = f'out/{name}_{fmt}.mp4'; vid.render(o, fmt, name, p)
    # nommage final + mini-pub Facebook (jamais sur TikTok/YouTube)
    def endt(name, pred):
        w = jload(f'voice_{name}_words.json'); return [x for x in w if pred(x[0])]
    if 'P' in objs:
        shutil.copy('out/P_F.mp4', f'{out}/FB_1_programme.mp4'); shutil.copy('out/P_V.mp4', f'{out}/TT_1_programme.mp4'); shutil.copy('out/P_V.mp4', f'{out}/YT_1_programme.mp4')
    def ins(src, t, dst):
        fc = (f"[0:v]trim=0:{t},setpts=PTS-STARTPTS[v0];[0:a]atrim=0:{t},asetpts=PTS-STARTPTS,afade=t=out:st={t - 0.15}:d=0.15[a0];[0:v]trim={t},setpts=PTS-STARTPTS[v2];[0:a]atrim={t},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.15[a2];"
              "[1:a]afade=t=in:st=0:d=0.1[a1];[v0][a0][1:v][a1][v2][a2]concat=n=3:v=1:a=1[v][a]")
        run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-i', 'assets/pub_F.mp4', '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', dst])
    if 'B_fb' in objs:
        t = max(x[2] for x in endt('B_fb', lambda w: w.startswith("s'imposer"))) + 1.25; ins('out/B_fb_F.mp4', round(t, 2), f"{out}/FB_2_match_{slug(plan['videos']['B_fb']['hn'])}.mp4")
    if 'B_tt' in objs: shutil.copy('out/B_tt_V.mp4', f"{out}/TT_2_match_{slug(plan['videos']['B_tt']['hn'])}.mp4")
    if 'B_yt' in objs: shutil.copy('out/B_yt_V.mp4', f"{out}/YT_2_match_{slug(plan['videos']['B_yt']['hn'])}.mp4")
    if 'T' in objs:
        w = endt('T', lambda x: x.endswith('%.')); t = w[0][2] + 1.1; ins('out/T_F.mp4', round(t, 2), f'{out}/FB_3_top3_{slug(plan["dayword"])}.mp4')
        shutil.copy('out/T_V.mp4', f'{out}/TT_3_top3_{slug(plan["dayword"])}.mp4'); shutil.copy('out/T_V.mp4', f'{out}/YT_3_top3_{slug(plan["dayword"])}.mp4')
    # contrôles techniques
    problems = []; report = {}
    for f in sorted(os.listdir(out)):
        if not f.endswith('.mp4'): continue
        p = f'{out}/{f}'; w, h, du, has_a = probe(p); mv = mean_volume(p); exp = (1080, 1350) if f.startswith('FB_') else (1080, 1920)
        ok = (w, h) == exp and 10 <= du <= 60 and has_a and mv > -38 and os.path.getsize(p) > 150_000
        report[f] = dict(w=w, h=h, dur=round(du, 1), audio=has_a, mean_db=mv, ok=ok)
        if not ok: problems.append(f)
        log(('OK ' if ok else 'ÉCHEC '), f, report[f])
    # planches de contrôle visuel (3 images par vidéo) pour relecture
    from PIL import Image
    os.makedirs('qa', exist_ok=True)
    for f in sorted(os.listdir(out)):
        if not f.endswith('.mp4') or f.startswith('YT_'): continue
        du = report[f]['dur']; ims = []
        for frac in (0.25, 0.55, 0.85):
            tmp = f'qa/_{frac}.png'; run(['ffmpeg', '-y', '-v', 'error', '-ss', str(du * frac), '-i', f'{out}/{f}', '-frames:v', '1', '-vf', 'scale=360:-1', tmp]); ims.append(Image.open(tmp))
        sh = Image.new('RGB', (sum(i.width for i in ims) + 16, ims[0].height)); x = 0
        for i in ims: sh.paste(i, (x, 0)); x += i.width + 8
        sh.save(f'qa/{f[:-4]}.png')
    plan['files'] = report; jsave('plan.json', plan)
    if problems: die('contrôles techniques échoués : ' + ', '.join(problems), 3)
    log('Contrôles techniques : tout est OK. Planches de relecture dans qa/')

# ---------------- PUSH (hébergement public des fichiers à publier) ----------------
def cmd_push():
    plan = jload('plan.json') or die('plan.json absent'); d = plan['date']; out = f'out/{d}'
    url = subprocess.check_output(['git', 'remote', 'get-url', 'origin'], cwd=HERE).decode().strip() if os.path.isdir('.git') or os.path.exists('../.git') else 'https://github.com/novacaisse/coup90-apk'
    wt = '/tmp/medias_wt'; shutil.rmtree(wt, ignore_errors=True)
    run(['git', 'clone', '-q', '--depth', '1', '--branch', 'medias', '--single-branch', url, wt])
    os.makedirs(f'{wt}/{d}', exist_ok=True); sent = []
    for f in sorted(os.listdir(out)):
        if f.startswith(('FB_', 'YT_1')): shutil.copy(f'{out}/{f}', f'{wt}/{d}/{f}'); sent.append(f)
    run(['git', '-C', wt, 'add', d]); subprocess.run(['git', '-C', wt, '-c', 'user.name=coup90-auto', '-c', 'user.email=auto@coup90.app', 'commit', '-qm', f'medias {d}'], check=True)
    run(['git', '-C', wt, 'push', '-q', 'origin', 'HEAD:medias'])
    bad = []
    for f in sent:
        u = f'{RAW}/{d}/{f}'; ok = False
        for i in range(12):
            try:
                if urllib.request.urlopen(urllib.request.Request(u, method='HEAD'), timeout=30).status == 200: ok = True; break
            except Exception: time.sleep(5)
        log(('200 ' if ok else 'INTROUVABLE '), u)
        if not ok: bad.append(f)
    if bad: die('URL non accessibles : ' + ', '.join(bad), 4)

# ---------------- PUBLISH PLAN ----------------
def mk_hash(*extra): return '#foot #football #analyse #Coup90 ' + ' '.join(extra)
def cmd_publish_plan():
    plan = jload('plan.json') or die('plan.json absent'); d = plan['date']; out = f'out/{d}'; V = plan['videos']; items = []; manual = []
    files = sorted(os.listdir(out)) if os.path.isdir(out) else []
    def find(prefix): return next((f for f in files if f.startswith(prefix)), None)
    foot = '\n\nAnalyse statistique : aucune certitude.\n\n👉 https://www.coup90.app\n\n'
    if 'P' in V:
        rows = '\n'.join(f"• {r['time'].replace(':', 'h')} {r['hn']} – {r['an']}" for r in V['P']['rows'])
        items.append(dict(platform='facebook', file=find('FB_1'), url=f'{RAW}/{d}/{find("FB_1")}', title=f"Le programme du jour : {plan['dayfr']}", when='now',
                          description=f"📅 LE PROGRAMME DU JOUR : {plan['dayfr']}\n\n{rows}\n\nNotre analyse IA : la probabilité du favori de chaque match.{foot}{mk_hash()}"))
        names = ' ; '.join(f"{r['hn']} – {r['an']}" for r in V['P']['rows'])
        items.append(dict(platform='youtube', file=find('YT_1'), url=f'{RAW}/{d}/{find("YT_1")}', title=f"Le programme du jour : {plan['dayfr']} #Shorts"[:100], privacy='public', when='now',
                          description=f"Le programme du jour, {plan['dayfr']} : {names}.\n\nNotre analyse IA : la probabilité du favori de chaque match. Analyse statistique : aucune certitude.\n\nhttps://www.coup90.app\n\n{mk_hash()}", tags=['foot', 'football', 'analyse', 'Coup90', 'programme du jour']))
        manual += [find('TT_1')]
    if 'B_fb' in V:
        b = V['B_fb']; p = round(max(b['pr'][0], b['pr'][2]) * 100); fav = b['hn'] if b['fav'] == 0 else b['an']
        items.append(dict(platform='facebook', file=find('FB_2'), url=f'{RAW}/{d}/{find("FB_2")}', title=f"{b['hn']} – {b['an']} : le match du jour", when=plan['fb_match_time'],
                          description=f"⚽ LE MATCH DU JOUR : {b['hn']} – {b['an']} ({b['lg']}, {b['time'].replace(':', 'h')})\n\nNotre analyse IA donne {p} % de probabilité de victoire à {fav}.{foot}{mk_hash()}"))
    manual += [find('TT_2'), find('YT_2')]
    if 'T' in V:
        rows = '\n'.join(f"• {i['hn']} – {i['an']} ({i['time'].replace(':', 'h')})" for i in V['T']['items'])
        items.append(dict(platform='facebook', file=find('FB_3'), url=f'{RAW}/{d}/{find("FB_3")}', title=f"Top 3 du jour : les matchs à suivre {plan['dayword']}", when=plan['top3_time'],
                          description=f"🔥 TOP 3 : les matchs à suivre {plan['dayfr']}\n\n{rows}\n\nNotre analyse IA, basée sur les probabilités du marché.{foot}{mk_hash('#Top3')}"))
        manual += [find('TT_3'), find('YT_3')]
    plan['publish'] = items; plan['manual'] = [f'{out}/{m}' for m in manual if m]; jsave('plan.json', plan); jsave('publish.json', dict(items=items, manual=plan['manual']))
    for it in items: log(f"[{it['platform']}] {it['when']} | {it['title']}")
    log('À envoyer à Anselme pour publication manuelle :', plan['manual'])

# ---------------- LINT ----------------
def cmd_lint():
    plan = jload('plan.json') or die('plan.json absent'); pub = jload('publish.json') or die('publish.json absent; lancer publish-plan'); errs = []; now = now_utc()
    for it in pub['items']:
        t = it['title'] + ' ' + it['description']
        m = BANNED.search(t)
        if m: errs.append(f"{it['title']}: mot interdit « {m.group(0)} »")
        when = now if it['when'] == 'now' else parse_ko(it['when'])
        if it['when'] != 'now' and when < now + dt.timedelta(minutes=11): errs.append(f"{it['title']}: heure programmée trop proche/passée ({it['when']})")
        if not it.get('file'): errs.append(f"{it['title']}: fichier absent")
    # coups d'envoi : aucun match ne doit avoir commencé avant la publication + 30 min
    def chk(label, ko, when):
        if parse_ko(ko) < when + dt.timedelta(minutes=30): errs.append(f'{label}: coup d’envoi {ko} trop proche de la publication {iso(when)}')
    V = plan['videos']
    if 'P' in V:
        for r in V['P']['rows']: chk('Programme ' + r['hn'], r['ko'], now)
    if 'B_fb' in V: chk('Match FB ' + V['B_fb']['hn'], V['B_fb']['ko'], parse_ko(plan['fb_match_time']))
    for k in ('B_tt', 'B_yt'):
        if k in V: chk(k, V[k]['ko'], now)
    if 'T' in V:
        tw = parse_ko(plan['top3_time']);
        for i in V['T']['items']: chk('Top3 ' + i['hn'], i['ko'], tw)
    for s in plan.get('scripts', {}).values():
        if BANNED.search(s['prompt']): errs.append('script avec mot interdit')
    if errs:
        for e in errs: log('LINT ÉCHEC:', e)
        sys.exit(5)
    log('Lint OK : vocabulaire, heures et coups d’envoi conformes.')

def cmd_already(kind):
    d = str(now_utc().date()); name = 'FB_1_programme' if kind == 'morning' else None
    try:
        if kind == 'morning':
            urllib.request.urlopen(urllib.request.Request(f'{RAW}/{d}/FB_1_programme.mp4', method='HEAD'), timeout=20); log('DÉJÀ FAIT'); sys.exit(0)
        else:
            idx = urllib.request.urlopen(f'https://api.github.com/repos/novacaisse/coup90-apk/contents/{d}?ref=medias', timeout=20).read().decode()
            if 'FB_3_top3' in idx: log('DÉJÀ FAIT'); sys.exit(0)
    except urllib.error.HTTPError: pass
    except Exception as e: log('vérification impossible:', e)
    log('À FAIRE'); sys.exit(1)

if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'plan': cmd_plan(sys.argv[2])
    elif c == 'voices': cmd_voices(sys.argv[2])
    elif c == 'build': cmd_build()
    elif c == 'push': cmd_push()
    elif c == 'publish-plan': cmd_publish_plan()
    elif c == 'lint': cmd_lint()
    elif c == 'already': cmd_already(sys.argv[2])
    else: print(__doc__)
