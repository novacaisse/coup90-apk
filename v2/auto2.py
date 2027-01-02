#!/usr/bin/env python3
"""Coup90, nouveau style (sans voix off) : choix des matchs, rendu, contrôles, hébergement, textes.
  auto2.py run morning|evening   -> plan + rendu + contrôles + publish.json (ne publie rien)
  auto2.py push                  -> héberge les vidéos sur la branche medias et enregistre l'état
  auto2.py lint                  -> dernier contrôle juste avant publication
Clé API-Football : variable APIFOOTBALL_KEY uniquement. Secours sans API : COUP90_DB=fichier (voir les consignes de la tâche). AUTO_NOW=2026-12-28T06:30:00Z simule une heure (essais)."""
import os, sys, json, re, subprocess, tempfile, datetime as dt, hashlib, shutil, random, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import auto as A
os.chdir(HERE)
import crest, dbsource
UTC = dt.timezone.utc
START = '2026-12-28'                       # premier jour du nouveau style automatique
REPO = 'https://github.com/novacaisse/coup90-apk'
SLOT = dict(quiz=8, duel=13, piege=18)
BIG = 92                                   # seuil « affiche connue »
JUNK = re.compile(r'\bU-?\d\d\b| W$|\bWomen\b| II$| B$|Reserve|Youth')
NAMES = {33: 'Man United', 50: 'Man City', 65: 'Forest', 85: 'PSG', 157: 'Bayern', 529: 'Barcelone', 489: 'Milan', 505: 'Inter', 165: 'Dortmund', 168: 'Leverkusen', 497: 'Roma', 530: 'Atlético', 980: 'Espérance', 968: 'Wydad', 976: 'Raja', 973: 'Agadir', 1040: 'Zamalek', 1036: 'Pyramids', 212: 'Porto', 228: 'Sporting', 197: 'PSV', 451: 'Boca Juniors', 435: 'River Plate', 2932: 'Al-Hilal', 2939: 'Al-Nassr', 990: 'Étoile du Sahel', 2699: 'Sundowns', 6434: 'Stade Malien', 34: 'Newcastle', 48: 'West Ham', 39: 'Wolves', 51: 'Brighton', 5237: 'Al Hilal Omdurman'}
POOL = [[541, 529, 85, 50, 40, 157, 496, 49, 33, 42, 489, 505],
        [165, 530, 492, 81, 47, 497, 211, 194, 80, 212, 645, 168, 536, 34],
        [1577, 1040, 976, 968, 980, 247, 257, 611, 549, 228, 197, 127, 451, 435, 2932, 2939, 998],
        [4512, 4514, 990, 983, 988, 1036, 2699, 2700, 2691, 6435, 12249, 6411, 6432, 5370, 4417, 6434, 8060, 918, 906, 910, 5289, 6437, 5177, 5237]]
CTA = 'Toutes nos analyses : lien en bio'; SITE = '📲 Toutes nos analyses : 👉 https://www.coup90.app'; SURE = 'Analyse statistique : aucune certitude.'
BAIT = re.compile(r"\b(vote[rz]?|commente[rz]?|like[rz]?|partage[rz]?|tague?[rz]?|mets un|en commentaire|abonne-toi)\b", re.I)
def now(): return A.parse_ko(os.environ['AUTO_NOW']) if os.environ.get('AUTO_NOW') else A.now_utc()
def state():
    try: return json.load(urllib.request.urlopen('https://raw.githubusercontent.com/novacaisse/coup90-apk/medias/v2_state.json', timeout=30))
    except urllib.error.HTTPError as e:
        if e.code == 404: return dict(quiz=[541, 42, 1577, 4512], expert=dict(date='2026-12-27', n='ASEC Mimosas'), used={}, done=[])
        raise
def nm(i, n): return NAMES.get(i) or A.short_name(n)
def hh(ko): d = A.parse_ko(ko); return f"{d.hour}h{d.minute:02d}" if d.minute else f"{d.hour}h"
def lg(c): return A.LG_FR.get(c['lid'], c['lg'])
def pct(m):
    r = [int(x * 100) for x in m]; o = sorted(range(3), key=lambda i: -(m[i] * 100 - r[i]))
    for i in o[:100 - sum(r)]: r[i] += 1
    return r
def logo(i):
    p = f'logos/{i}.png'; os.makedirs('logos', exist_ok=True); os.makedirs('big', exist_ok=True)
    if not os.path.exists(p):
        for k in range(3):
            try: urllib.request.urlretrieve(f'https://media.api-sports.io/football/teams/{i}.png', p); break
            except Exception: time.sleep(2)
    if not os.path.exists(p) or hashlib.md5(open(p, 'rb').read()).hexdigest() == A.PH_MD5: return False
    try: crest.big(str(i)); return True
    except Exception as e: A.log('logo illisible', i, e); return False
rgb = lambda c: [int(c[k:k + 2], 16) for k in (1, 3, 5)]
def far(a, b): return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b))) ** .5 > 100
def team(i, n):
    c = crest.colour(str(i)); r, g, b = rgb(c)
    if .299 * r + .587 * g + .114 * b > 150 and b < 120: c = '#%02X%02X%02X' % tuple(int(x * .66) for x in (r, g, b))   # jaunes foncés : textes blancs et jaunes lisibles
    return dict(id=i, n=nm(i, n), c=c)
def pair(c):
    a, b = team(c['h'], c['hn']), team(c['a'], c['an'])
    if not far(a['c'], b['c']): b['c'] = next(x for x in ('#1C1C26', '#5B3FA0', '#E8590C') if far(a['c'], x))
    return a, b
def last(i, n=5):
    r = [A.slim(f) for f in A.api_get(f'/fixtures?team={i}&last=10&status=FT-AET-PEN')['response'] if f['goals']['home'] is not None]
    r.sort(key=lambda f: f['date'], reverse=True); return r[:n]
def gfa(f, i): return (f['hg'], f['ag']) if f['h'] == i else (f['ag'], f['hg'])
def rounds(h, a):
    H, W = last(h), last(a)
    if len(H) < 5 or len(W) < 5: return None
    pts = lambda L, i: sum(3 if g > c else 1 if g == c else 0 for g, c in (gfa(f, i) for f in L))
    R = [dict(t='Forme', s='Points pris sur les 5 derniers matchs', v=[pts(H, h), pts(W, a)]),
         dict(t='Buts', s='Buts marqués sur les 5 derniers matchs', v=[sum(gfa(f, h)[0] for f in H), sum(gfa(f, a)[0] for f in W)])]
    X = [A.slim(f) for f in A.api_get(f'/fixtures/headtohead?h2h={h}-{a}&last=6&status=FT-AET-PEN')['response'] if f['goals']['home'] is not None]
    if len(X) >= 3: R.append(dict(t='Duels', s=f'Victoires sur leurs {len(X)} derniers face-à-face', v=[sum(gfa(f, i)[0] > gfa(f, i)[1] for f in X) for i in (h, a)]))
    else: R.append(dict(t='Défense', s='Matchs sans encaisser sur les 5 derniers', v=[sum(gfa(f, i)[1] == 0 for f in L) for L, i in ((H, h), (W, a))]))
    return R
def pool(day, mn):
    P = [c for c in A.candidates(str(day), mn, 0, 6) if not JUNK.search(c['hn']) and not JUNK.search(c['an'])]
    P.sort(key=lambda c: (-c['fame'], c['ko'])); return P
def quiz(st, rng, tag):
    out = []
    for lv in POOL:
        fresh = [i for i in lv if i not in st['quiz'][-52:]] or lv; rng.shuffle(fresh)
        i = next(x for x in fresh + lv if x not in out and logo(x)); out.append(i); st['quiz'].append(i)
    T = []
    for i in out:
        n = NAMES.get(i) or A.api_get(f'/teams?id={i}')['response'][0]['team']['name']; T.append(dict(id=i, n=nm(i, n)))
    prev = st.get('expert'); st['expert'] = dict(date=tag, n=T[3]['n'])
    lines = ['🧩 Quatre logos cachés, du plus facile au plus dur.', '🧩 Quatre clubs, quatre niveaux. Le dernier est pour les vrais connaisseurs 👀', '👀 Le premier est facile. Le quatrième, beaucoup moins.', '🧩 Tu connais vraiment les clubs ? Quatre logos à reconnaître avant la fin du chrono.']
    q = ['Tu es allé jusqu’à quel niveau ?', 'Tu as reconnu le quatrième ?', 'Lequel t’a bloqué ?']
    ans = f"\n\n✅ Réponse du dernier niveau 4 : {prev['n']}" if prev else ''
    k = rng.randrange(99)
    return dict(clubs=T, cta='Nos analyses du jour : lien en bio'), dict(title='Devine le club : 4 niveaux', desc=f"{lines[k % 4]}\n\n{q[k % 3]}{ans}\n\n{SITE}\n\n#foot #football #quizfoot #footafricain #Coup90", yt='Devine le club : tu vas jusqu’au niveau 4 ? #Shorts')
def duel(P, st, day, pub):
    used = st['used'].get(str(day), [])
    C = [c for c in P if c['fame'] >= BIG and A.parse_ko(c['ko']) >= pub + dt.timedelta(minutes=45)]
    C.sort(key=lambda c: (c['fid'] != st.get('reserved'), c['fid'] in used, max(c['m'][0], c['m'][2]) > .75, A.parse_ko(c['ko']) < pub + dt.timedelta(hours=2), -c['fame'], -A.parse_ko(c['ko']).timestamp()))
    for c in C[:6]:
        if not (logo(c['h']) and logo(c['a'])): continue
        R = rounds(c['h'], c['a'])
        if not R: continue
        a, b = pair(c); p = pct(c['m']); F = 0 if p[0] >= p[2] else 1; f, u = (a, b) if F == 0 else (b, a); mx = max(p[0], p[2])
        q = f"{u['n']} peut faire tomber {f['n']} ?" if mx >= 50 else f"{a['n']} ou {b['n']}, tu vois qui ?"
        h = A.parse_ko(c['ko']).hour; w = ('Ce soir ' if h >= 18 else "Aujourd'hui ") + hh(c['ko'])
        D = dict(hook='Qui va gagner ?', when=f'{w}, {lg(c)}', teams=[a, b], p=p, rounds=R, q=q, cta=CTA)
        if '#1C1C26' in (a['c'], b['c']) or not all(far(x['c'], '#101014') for x in (a, b)): D['nul'] = '#8A8A96'
        tags = ' '.join('#' + re.sub(r'\W', '', x['n']) for x in (a, b)); wl = (w[0].lower() + w[1:]).replace(' ' + hh(c['ko']), ' à ' + hh(c['ko']))
        return D, dict(title=f"Le duel : {a['n']} – {b['n']}", desc=f"⚔️ LE DUEL : {a['n']} – {b['n']}, {wl} ({lg(c)})\n\nForme, buts, face-à-face : les deux clubs s'affrontent chiffre contre chiffre.\n\n{q}\n\n{SURE}\n\n{SITE}\n\n#foot #football {tags} #Coup90", yt=f"{a['n']} – {b['n']} : le duel en chiffres #Shorts", ko=[c['ko']], fids=[c['fid']])
    return None
def piege(P, st, day):
    for mn in (95, 60):                                                # d'abord uniquement de grandes affiches
        for keep, need in ((1, 4), (0, 4), (1, 3), (0, 3)):            # garde si possible la plus belle affiche pour Le Duel du lendemain
            r = _piege([c for c in P if c['fame'] >= mn], st, day, keep, need)
            if r: return r
    st['reserved'] = None
def _piege(P, st, day, keep, need):
    mx = lambda c: max(c['m'][0], c['m'][2])
    P = [c for c in P if c['fame'] >= 60]                             # championnats connus uniquement
    big = [c for c in P if c['fame'] >= BIG and A.parse_ko(c['ko']).hour * 60 + A.parse_ko(c['ko']).minute >= 13 * 60 + 45]
    big.sort(key=lambda c: (A.parse_ko(c['ko']).hour < 15, -c['fame'], -A.parse_ko(c['ko']).timestamp()))
    if big and keep: st['reserved'] = big[0]['fid']; P = [c for c in P if c is not big[0]]
    else: st['reserved'] = None
    ok = [c for c in P[:24] if logo(c['h']) and logo(c['a'])]
    T = [c for c in ok if mx(c) < .5]; F = [c for c in ok if mx(c) >= .5]
    if not T or len(F) < need: return None
    S = F[:need] + [T[0]]                                              # la plus grande affiche d'abord, le piège à la fin
    if sum(c['fame'] >= 65 for c in S) < 3: return None                # pas assez d'affiches connues
    M = []
    for c in S: a, b = pair(c); M.append(dict(t=[a, b], p=pct(c['m']), when=f"Demain {hh(c['ko'])}, {lg(c)}"))
    t = M[-1]; f = t['t'][0 if t['p'][0] >= t['p'][2] else 1]['n']; q = f'{f} passe ou se fait piéger ?' if abs(t['p'][0] - t['p'][2]) >= 8 else f"{t['t'][0]['n']} ou {t['t'][1]['n']}, tu vois qui ?"
    stars = []
    for c in sorted(S, key=lambda c: -c['fame']):
        for i in sorted((c['h'], c['a']), key=lambda i: i not in A.FAMOUS): stars.append((i not in A.FAMOUS, len(stars), i))
    j, dl = A.fr_day(day); rows = '\n'.join(f"• {hh(c['ko'])} {nm(c['h'], c['hn'])} – {nm(c['a'], c['an'])}" for c in sorted(S, key=lambda c: c['ko']))
    return dict(matches=M, stars=[x[2] for x in sorted(stars)[:4]], q=q, cta=CTA), dict(title=f'{len(S)} matchs, 1 piège', desc=f"{'🟨' * need}🟥 {len(S)} matchs demain, {j} {dl}, et un piège.\n\n{rows}\n\n{q}\n\n{SURE}\n\n{SITE}\n\n#foot #football #matchsdujour #Coup90", yt=f'{len(S)} matchs, 1 piège : {j} {dl} #Shorts', ko=[c['ko'] for c in S], fids=[c['fid'] for c in S])
def run(kind):
    if os.environ.get('COUP90_DB'): dbsource.install(A, os.environ['COUP90_DB'])
    n = now(); today = n.date(); st = state(); key = f'{today}-{kind}'
    if str(today) < START: A.log(f'STOP : le nouveau style automatique démarre le {START}.'); sys.exit(10)
    if key in st['done']: A.log('STOP : déjà produit et hébergé aujourd’hui', key); sys.exit(10)
    rng = random.Random(key); V = {}; warn = []
    def at(s): return max(dt.datetime.combine(today, dt.time(SLOT[s]), UTC), n + dt.timedelta(minutes=20))
    if kind == 'morning':
        V['quiz'] = quiz(st, rng, str(today)) + (at('quiz'),)
        r = duel(pool(today, n), st, today, at('duel'))
        if r: V['duel'] = r + (at('duel'),)
        else: warn.append('Pas d’affiche connue aujourd’hui : un deuxième quiz remplace Le Duel.'); V['quiz2'] = quiz(st, rng, str(today)) + (at('duel'),)
        for d in [d for d in st['used'] if d < str(today)]: st['used'].pop(d)
    else:
        tm = today + dt.timedelta(days=1); r = piege(pool(tm, dt.datetime.combine(tm, dt.time(10), UTC)), st, tm)
        if r: V['piege'] = r + (at('piege'),); st['used'][str(tm)] = r[1]['fids']
        else: warn.append('Pas assez de matchs connus demain : un quiz remplace « 5 matchs, 1 piège ».'); V['quiz3'] = quiz(st, rng, str(today)) + (at('piege'),)
    st['done'] = (st['done'] + [key])[-40:]; st['quiz'] = st['quiz'][-80:]
    out = tempfile.mkdtemp(prefix='coup90_'); items = []; manual = []; bad = []; ordn = today.toordinal()
    for name, (D, M, when) in V.items():
        k = re.sub(r'\d', '', name); json.dump(D, open(f'{out}/{name}.d.json', 'w'), ensure_ascii=False)
        for fmt, pre in (('F', 'FB'), ('V', 'V')):
            b = f'{out}/{name}_{fmt}'; subprocess.run(['node', 'film.js', k, f'{out}/{name}.d.json', b, fmt], check=True)
            f = f'{out}/{pre}_{name}'; subprocess.run([sys.executable, 'son.py', b + '.json', b + '.mp4', f, str(ordn + len(name))], check=True)
            w, h, du, au = A.probe(f + '.mp4'); v = A.mean_volume(f + '.mp4'); ok = (w, h) == ((1080, 1350) if fmt == 'F' else (1080, 1920)) and 11 < du < 20 and au and -20 < v < -7
            A.log('OK' if ok else 'ÉCHEC', pre, name, w, h, du, 's', v, 'dB'); ok or bad.append(f)
        e = {'quiz': [.8, 1.9, 2.7, 5.7, 8.7, 12], 'duel': [.8, 3, 4.8, 6.6, 9.6, 12.8], 'piege': [.8, 2.5, 3.4, 5.6, du - 6.1, du - .5]}[k]
        subprocess.run(['ffmpeg', '-y', '-v', 'error'] + sum([['-ss', str(t), '-i', f'{out}/FB_{name}.mp4'] for t in e], []) + ['-filter_complex', ''.join(f'[{i}:v]trim=end_frame=1,scale=400:-1[a{i}];' for i in range(6)) + '[a0][a1][a2]hstack=3[x];[a3][a4][a5]hstack=3[y];[x][y]vstack', '-frames:v', '1', f'{out}/QA_{name}.png'], check=True)
        url = f'{A.RAW}/{today}/FB_{name}.mp4'
        items.append(dict(platform='facebook', name=name, file=f'{out}/FB_{name}.mp4', url=url, title=M['title'], description=M['desc'], when=A.iso(when), ko=M.get('ko', [])))
        if name == 'quiz': items.append(dict(platform='youtube', name=name, file=f'{out}/V_{name}.mp4', url=f'{A.RAW}/{today}/V_{name}.mp4', title=M['yt'], description=M['desc'], when='now', ko=[], tags=['foot', 'football', 'quiz foot', 'Coup90']))
        if k == 'quiz': manual.append([f'{out}/V_{name}.mp4', 'TikTok' + ('' if name == 'quiz' else ' et YouTube')])
        else: manual.append([f'{out}/V_{name}.mp4', 'YouTube'])
    A.jsave('publish.json', dict(kind=kind, date=str(today), out=out, warnings=warn, items=items, manual=manual, state=st, qa=[f'{out}/QA_{x}.png' for x in V]))
    if bad: A.die('contrôle technique échoué : ' + ', '.join(bad), 3)
    lint(False); [A.log('ATTENTION :', w) for w in warn]; A.log('Images à relire :', *[f'{out}/QA_{x}.png' for x in V])
def lint(final=True):
    J = json.load(open('publish.json')); n = now(); E = []
    for i in J['items']:
        t = i['title'] + ' ' + i['description']; D = open(os.path.join(J['out'], i['name'] + '.d.json')).read()
        for x in (t, D):
            for r in (A.BANNED, BAIT):
                m = r.search(x); m and E.append(f"{i['name']} : mot interdit « {m.group(0)} »")
        w = n if i['when'] == 'now' else A.parse_ko(i['when'])
        if i['when'] != 'now' and w < n + dt.timedelta(minutes=11): E.append(f"{i['name']} : créneau trop proche ou passé, relancer run")
        for k in i['ko']:
            if A.parse_ko(k) < w + dt.timedelta(minutes=30): E.append(f"{i['name']} : match {k} déjà commencé à la publication")
        if final:
            r = urllib.request.urlopen(urllib.request.Request(i['url'], method='HEAD'), timeout=40)
            if r.status != 200 or int(r.headers['Content-Length']) != os.path.getsize(i['file']): E.append(f"{i['name']} : fichier en ligne différent")
    if E: A.die('LINT : ' + ' ; '.join(E), 5)
    A.log('Lint OK')
def push():
    J = json.load(open('publish.json')); wt = tempfile.mkdtemp(prefix='medias_'); g = lambda *a: subprocess.run(['git', '-C', wt, *a], check=True)
    u = subprocess.run(['git', 'remote', 'get-url', 'origin'], capture_output=True, text=True, cwd=HERE).stdout.strip() or REPO
    subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--no-checkout', '-b', 'medias', '--single-branch', u, wt], check=True)
    g('sparse-checkout', 'set', J['date']); g('checkout', '-q', 'medias'); os.makedirs(f"{wt}/{J['date']}", exist_ok=True)
    for i in J['items']: shutil.copy(i['file'], f"{wt}/{J['date']}/")
    A.jsave(f'{wt}/v2_state.json', J['state']); g('add', '--sparse', J['date'], 'v2_state.json')
    g('-c', 'user.name=coup90-auto', '-c', 'user.email=auto@coup90.app', 'commit', '-qm', f"medias {J['date']} {J['kind']}"); g('push', '-q', 'origin', 'HEAD:medias')
    for i in J['items']:
        for k in range(15):
            try:
                if urllib.request.urlopen(urllib.request.Request(i['url'], method='HEAD'), timeout=30).status == 200: A.log('200', i['url']); break
            except Exception: time.sleep(6)
        else: A.die('URL inaccessible ' + i['url'], 4)
if __name__ == '__main__':
    c = sys.argv[1]; run(sys.argv[2]) if c == 'run' else push() if c == 'push' else lint()
