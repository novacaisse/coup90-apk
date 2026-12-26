#!/usr/bin/env python3
"""python3 render.py <episode> [apercu]   voix : vo/<episode>.mp3  ->  out/<episode>.mp4 + out/<episode>.jpg (planche de contrôle)"""
import sys,os,json,re,subprocess,threading,http.server,functools,numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from episodes import EP
SR=44100;SP=1.1;OFF=.12;CD=2.25
def load(k,extra=()):
    return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f'vo/{k}.mp3',*extra,'-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True,check=True).stdout,np.float32).astype(float)
def syl(s):return len(re.findall(r'[aeiouyàâéèêëîïôöùûüœ]+',s.lower()))
def align(k,texts):
    x=load(k);h=SR//100;n=len(x)//h;e=np.sqrt((x[:n*h].reshape(n,h)**2).mean(1));e=np.convolve(e,np.ones(3)/3,'same')
    q=e<max(.012*e.max()/.3,np.percentile(e,95)*.06);c=[];i=0
    while i<n:
        if q[i]:
            j=i
            while j<n and q[j]:j+=1
            if j-i>=4 and i>0 and j<n:c.append((j/100,(j-i)/100))
            i=j
        else:i+=1
    dur=n/100;w=[syl(t)+.9*len(re.findall(r'[,.:?!]',t)) for t in texts];tot=sum(w);u=dur/tot;K=len(texts)
    P=[(0,0)]+c+[(dur,0)];best={0:(0,None)};hist=[]
    for s in range(K):
        nb={}
        for a,(ca,_) in best.items():
            for b in range(a+1,len(P)) if s<K-1 else [len(P)-1]:
                if s<K-1 and b==len(P)-1:continue
                d=P[b][0]-P[a][0];ex=w[s]*u;v=ca+((d-ex)/(.22*ex+.18))**2-(min(P[b][1],.35)*9 if s<K-1 else 0)
                if b not in nb or v<nb[b][0]:nb[b]=(v,a)
        hist.append(nb);best=nb
    b=len(P)-1;out=[]
    for s in range(K-1,-1,-1):b=hist[s][b][1];out.append(P[b][0])
    return out[::-1],dur
def prep(k):
    ep=EP[k];t,d=align(k,[s[0] for s in ep['s']]);cut=None;cd=None;r=[]
    for i,(s,x) in enumerate(zip(ep['s'],t)):
        y=x/SP+OFF
        if cut is not None:y+=CD
        r.append(round(y,3))
        if s[2]=='count':cut=t[i+1]/SP-.05;cd=cut+OFF+.02
    data=dict(ep=ep,t=r,dur=round(d/SP+OFF+(CD if cut else 0)+1.0,3),cd=cd,cut=cut,gap=CD)
    os.makedirs('out',exist_ok=True);json.dump(data,open(f'out/{k}.json','w'));return data
def shoot(k,data,full):
    from playwright.sync_api import sync_playwright
    html=open('engine.html').read().replace('src=out/data.js',f'src=out/{k}.js');open(f'_{k}.html','w').write(html);open(f'out/{k}.js','w').write('const DATA='+json.dumps(data))
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--allow-file-access-from-files']);pg=b.new_page(viewport=dict(width=1080,height=1920));err=[]
        pg.on('pageerror',lambda e:err.append(str(e)));pg.goto('file://'+os.path.abspath(f'_{k}.html'))
        try:pg.wait_for_function('window.READY',timeout=20000)
        except Exception:sys.exit(f'{k}: page en erreur {err}')
        data['sfx']=pg.evaluate('SFX');D=data['dur'];json.dump(data,open(f'out/{k}.json','w'))
        ts=[0]+[max(0,(data['t']+[D])[i+1]-.12) for i in range(len(data['t']))]
        if data['cd']:ts.append(data['cd']+.9)
        ims=[]
        from PIL import Image;import io
        for t in ts:
            pg.evaluate(f'seek({t})');ims.append(Image.open(io.BytesIO(pg.screenshot(type='jpeg',quality=88))).resize((270,480)))
        c=Image.new('RGB',(270*8,480*((len(ims)+7)//8)),'white')
        for i,m in enumerate(ims):c.paste(m,((i%8)*270,(i//8)*480))
        c.save(f'out/{k}.jpg',quality=88)
        if full:
            e=subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-c:v','mjpeg','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-crf','17','-preset','veryfast',f'out/{k}.v.mp4'],stdin=subprocess.PIPE)
            for i in range(int(D*30)):pg.evaluate(f'seek({i/30})');e.stdin.write(pg.screenshot(type='jpeg',quality=92))
            e.stdin.close();assert e.wait()==0
        b.close()
    os.remove(f'_{k}.html');os.remove(f'out/{k}.js')
def lufs(f):
    o=subprocess.run(['ffmpeg','-hide_banner','-i',f,'-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr;return float(re.findall(r'I:\s+(-?[\d.]+) LUFS',o)[-1])
def mux(k):
    g=-14-lufs(f'out/{k}.wav')
    subprocess.run(['ffmpeg','-v','error','-y','-i',f'out/{k}.v.mp4','-i',f'out/{k}.wav','-map','0:v','-map','1:a','-c:v','copy','-af',f'volume={g}dB,alimiter=limit=0.84:level=0','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart','-shortest',f'out/{k}.mp4'],check=True)
    for x in('.v.mp4','.wav'):os.remove(f'out/{k}{x}')
if __name__=='__main__':
    k=sys.argv[1];full=len(sys.argv)<3;d=prep(k);shoot(k,d,full)
    if full:
        subprocess.run([sys.executable,'son.py',k],check=True);mux(k);print(k,d['dur'],'s',lufs(f'out/{k}.mp4'),'LUFS')
    else:print(k,d['dur'],d['t'])
