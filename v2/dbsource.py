"""Remplace l'API-Football par un résultat de base enregistré dans un fichier (variable COUP90_DB)."""
import json, datetime as dt
def _bundle(path):
    t = open(path, encoding='utf-8').read()
    def walk(v):                       # le fichier peut emballer le résultat dans plusieurs couches JSON/texte
        if isinstance(v, dict):
            if 'bundle' in v: return v['bundle']
            v = list(v.values())
        if isinstance(v, list):
            for x in v:
                r = walk(x)
                if r: return r
        if isinstance(v, str):
            i = v.find('[{"bundle"')
            if i >= 0: return walk(json.JSONDecoder().raw_decode(v[i:])[0])
            if v.lstrip()[:1] in ('{', '[') and v != t:
                try: return walk(json.loads(v))
                except ValueError: pass
    try: r = walk(json.loads(t))
    except ValueError: r = walk([t]) if '[{"bundle"' in t else None
    if not r: raise SystemExit('Base : résultat illisible ' + path)
    return json.loads(r) if isinstance(r, str) else r
def install(A, path):
    B = _bundle(path); made = A.parse_ko(B['made'][:19] + '+00:00')
    if abs((A.now_utc() - made).total_seconds()) > 7200: A.die('Base : extraction vieille de plus de 2 h, refaire la requête', 2)
    F = B.get('fixtures') or []; H = B.get('hist') or {}; X = B.get('h2h') or {}; N = B.get('names') or {}
    if not F: A.die('Base : aucun match avec cotes', 2)
    row = lambda r: dict(fixture=dict(date=r[0]), teams=dict(home=dict(id=r[1], name=''), away=dict(id=r[2], name='')), goals=dict(home=r[3], away=r[4]), league=dict(name=''))
    def get(path):
        q = dict(p.split('=', 1) for p in path.split('?', 1)[1].split('&'))
        if path.startswith('/fixtures/headtohead'):
            h, a = q['h2h'].split('-'); return dict(response=[row(r) for r in X.get(f'{h}-{a}', [])])
        if path.startswith('/fixtures?date'):
            return dict(response=[dict(fixture=dict(id=f['fid'], date=f['ko'], status=dict(short='NS')), teams=dict(home=dict(id=f['h'], name=f['hn']), away=dict(id=f['a'], name=f['an'])), league=dict(id=f['lid'], name=f['lg'])) for f in F if f['ko'].startswith(q['date'])])
        if path.startswith('/odds'):
            bk = lambda o: dict(bets=[dict(id=1, values=[dict(value=k, odd=v) for k, v in zip(('Home', 'Draw', 'Away'), o)])])
            return dict(paging=dict(total=1), response=[dict(fixture=dict(id=f['fid']), bookmakers=[bk(o) for o in f['b']]) for f in F if f['ko'].startswith(q['date'])])
        if path.startswith('/fixtures?team'): return dict(response=[row(r) for r in H.get(q['team'], [])])
        if path.startswith('/teams'): return dict(response=[dict(team=dict(name=N[q['id']]))])
        A.die('Base : requête non prévue ' + path, 2)
    A.api_get = get; A.log('Source : base de données (', len(F), 'matchs )')
