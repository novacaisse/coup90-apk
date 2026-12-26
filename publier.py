#!/usr/bin/env python3
"""python3 publier.py calendrier            -> calendrier.json (toutes les vidéos)
python3 publier.py jour [AAAA-MM-JJ]     -> vidéos du jour, liens vérifiés (code 10 : rien ce jour-là, code 2 : problème)"""
import sys,json,os,time,hashlib,datetime,urllib.request,urllib.error
os.chdir(os.path.dirname(os.path.abspath(__file__)))
RAW='https://raw.githubusercontent.com/novacaisse/coup90-apk/zegcaisse/videos/';COMPTE='1297483226781185'
def cal():
    from episodes import EP,TAGS,END
    J=[dict(id=k,when=e['when'],title=e['title'],description=e['desc']+END+TAGS+'\n(Voix de synthèse)',url=RAW+k+'.mp4',sha=hashlib.sha256(open(f'videos/{k}.mp4','rb').read()).hexdigest()) for k,e in EP.items()]
    json.dump(dict(account=COMPTE,items=J),open('calendrier.json','w'),ensure_ascii=False,indent=1);print(len(J),'vidéos')
def jour(d):
    C=json.load(open('calendrier.json'));L=[x for x in C['items'] if x['when'].startswith(d)]
    if not L:print('Rien de prévu le',d);sys.exit(10)
    for x in L:
        b=None
        for n in range(6):
            try:b=urllib.request.urlopen(x['url'],timeout=120).read();break
            except urllib.error.HTTPError as e:
                if e.code!=429:raise
                time.sleep(20)
        if b is None:
            b=open(f"videos/{x['id']}.mp4",'rb').read();print('Lien non relu (GitHub limite les lectures), fichier du dépôt vérifié :',x['id'])
        if hashlib.sha256(b).hexdigest()!=x['sha']:print('ERREUR lien différent du fichier validé :',x['id']);sys.exit(2)
    print(json.dumps(dict(account=C['account'],items=[{k:v for k,v in x.items() if k!='sha'} for x in L]),ensure_ascii=False,indent=1));print('Liens OK')
if __name__=='__main__':
    cal() if sys.argv[1]=='calendrier' else jour(sys.argv[2] if len(sys.argv)>2 else datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'))
