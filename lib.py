import sys, json
from vid import *
DAY = ''
def au(n):
    return 'au ' + n[3:] if n.startswith('le ') else ('aux ' + n[4:] if n.startswith('les ') else 'à ' + n)
def B(h, a, hn, an, lg, time, pr, fav, hs=None, as_=None):
    fh, fa = form_info(h), form_info(a); rows = h2h(h, a); ce = 'Cet après-midi' if int(time[:2]) < 18 else 'Ce soir'
    F_ = hn if fav == 0 else an; Fid = h if fav == 0 else a; p = pct(pr, fav); hs = hs or hn; as_ = as_ or an; Fs = hs if fav == 0 else as_
    s = [f"{ce}, {sp(hs)} reçoit {sp(as_)}.", f"{sp(hs)} {fh['text']}.", f"{sp(as_)}, de son côté, {fa['text']}.", f"Notre analyse donne {au(sp(Fs))} {nw(p)} pour cent de chances de s'imposer."]
    if rows:
        w = sum(1 for r in rows if r[4] > r[5]); n = sum(1 for r in rows if r[4] == r[5]); l = len(rows) - w - n
        if fav == 2: w, l = l, w
        if w == len(rows): s.append(f"Mais attention : {sp(Fs)} a gagné ses trois derniers duels.")
        else: s.append(f"Mais attention : sur leurs trois derniers duels, {sp(Fs)} compte {cnt(w, 'victoire', 'victoires', 'aucune')}, {cnt(n, 'nul', 'nuls')} et {cnt(l, 'défaite', 'défaites', 'aucune')}.")
    else: s.append(f"Mais attention : {sp(Fs)} a marqué {nw(goals_for(Fid))} buts sur ses six derniers matchs.")
    s += ["Un match à suivre cet après-midi." if ce.startswith('Cet') else "Un choc à suivre ce soir."]
    s = [x[0].upper() + x[1:] for x in s]
    return dict(kind='B', h=h, a=a, hn=hn, an=an, league=lg, time=time, pr=pr, fav=fav, day=DAY, fh=fh, fa=fa, rows=rows, goals=goals_for(Fid), script=' '.join(s))
def T3(items, dayword, daylabel):
    segs = []; parts = [f"Trois matchs à suivre {dayword}."]
    for k, (h, a, hn, an, lg, time, pr, fav, hs, as_, verb) in enumerate(items):
        Fid = h if fav == 0 else a; f = form_info(Fid); Fs = hs if fav == 0 else as_; p = pct(pr, fav)
        parts += [f"{['D’abord', 'Ensuite', 'Enfin'][k]}, {sp(hs)} {verb} {sp(as_)}.", f"{sp(Fs)} {f['text']}, et notre analyse lui donne {nw(p)} pour cent."]
        segs.append(dict(h=h, a=a, hn=hn, an=an, lg=lg, time=time, fav=fav, pr=pr, form=f))
    parts = [x[0].upper() + x[1:] for x in parts]; return dict(kind='T', segs=segs, dayword=dayword, daylabel=daylabel, script=' '.join(parts))
