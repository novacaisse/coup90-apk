"""Musique originale 120 bpm + effets calés sur les événements de l'animation."""
import numpy as np, json, sys, subprocess
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
SR=44100; rng=np.random.default_rng(7)
def n(t): return int(t*SR)
def ax(d): return np.arange(n(d))/SR
def bp(x,lo,hi): return sosfilt(butter(2,[lo,hi],'band',fs=SR,output='sos'),x)
def hp(x,f): return sosfilt(butter(2,f,'high',fs=SR,output='sos'),x)
def lp(x,f): return sosfilt(butter(2,f,'low',fs=SR,output='sos'),x)
def sw(d,f0,f1,k): t=ax(d); f=f1+(f0-f1)*np.exp(-t*k); return np.sin(2*np.pi*np.cumsum(f)/SR)
noise=lambda d: rng.standard_normal(n(d))
kick=lambda: np.tanh(1.8*sw(.28,170,48,34)*np.exp(-ax(.28)*13))
def clap(): x=bp(noise(.2),900,4200); t=ax(.2); return .9*x*(np.exp(-t*26)+.6*(np.exp(-((t-.012)/.004)**2)+np.exp(-((t-.024)/.004)**2)))
shk=lambda a: a*hp(noise(.06),6500)*np.exp(-ax(.06)*60)
def drum(f): return sw(.22,f*1.5,f,40)*np.exp(-ax(.22)*20)          # tambour type djembé
def bass(f,d): t=ax(d); x=np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t); return np.tanh(1.5*x)*np.minimum(1,t/.006)*np.exp(-t*4)
def pluck(f): t=ax(.35); return sum(np.sin(2*np.pi*f*k*t)*np.exp(-t*(7+5*k))/k for k in(1,2,3,4))  # guitare type coupé-décalé
def whoosh(): d=.32; t=ax(d); x=noise(d); return (bp(x,500,1800)*(1-t/d)+bp(x,1800,7000)*(t/d))*np.sin(np.pi*t/d)**2
def impact(): t=ax(.5); return .95*np.tanh(2.4*sw(.5,140,42,20)*np.exp(-t*8))+.35*lp(noise(.5),2600)*np.exp(-t*30)
def boom(): t=ax(1.1); return 1.15*np.tanh(2.6*sw(1.1,120,33,9)*np.exp(-t*3.6))+.45*hp(noise(1.1),2500)*np.exp(-t*6)
pop=lambda: .6*sw(.09,420,980,30)*np.exp(-ax(.09)*32)
tick=lambda: .45*np.sin(2*np.pi*1900*ax(.04))*np.exp(-ax(.04)*110)
def heart(): return np.concatenate([.9*sw(.13,95,50,30)*np.exp(-ax(.13)*18),.65*sw(.16,85,45,30)*np.exp(-ax(.16)*16)])
def riser(): d=1.42; t=ax(d); return (.4*hp(noise(d),2500)+.3*np.sin(2*np.pi*np.cumsum(180+900*(t/d)**2)/SR))*(t/d)**2.2
def chime(): t=ax(.6); return .3*sum(np.sin(2*np.pi*f*t)*np.exp(-t*6) for f in(1046,1318,1568))
FN=dict(w=(whoosh,.55),i=(impact,.8),b=(boom,1),p=(pop,.6),t=(tick,.6),h=(heart,1),r=(riser,.8),c=(chime,.8))
def add(b,x,t,g=1):
    s=n(t)
    if 0<=s<len(b): x=x[:len(b)-s]; b[s:s+len(x)]+=g*x
def main(j,vid,out,var=0):
    var=int(var); tr=2**([0,3,-2,5][var%4]/12)
    J=json.load(open(j)); E=J['E']; N=n(E); m=np.zeros(N); s=np.zeros(N); K=[0]*4
    root=[55,55,65.41,49]; sc=[[440,523.3,659.3],[440,587.3,659.3],[523.3,659.3,784],[392,493.9,587.3]]; st=.125
    for b in range(int(E/2)+1):
        t=b*2; k=b%4
        for i in range(4): add(m,kick(),t+i*.5,.85)
        for i in(1,3): add(m,clap(),t+i*.5,.42)
        for i in range(16): add(m,shk(.32 if i%2 else .16),t+i*st)
        for i,f in((3,190),(6,150),(7,240),(10,190),(12,150),(14,240),(15,240)): add(m,drum(f),t+i*st,.38)
        for i,d in((0,.4),(3,.3),(6,.4),(10,.3),(12,.4)): add(m,bass(root[k]*tr,d),t+i*st,.5)
        for i,q in((0,0),(2,2),(3,1),(5,2),(6,0),(8,1),(10,2),(11,1),(13,2),(14,0)): add(m,pluck(sc[k][(q+var//4)%3]*tr),t+i*st,.15)
    env=np.ones(N); T=ax(E)[:N] if len(ax(E))>=N else np.arange(N)/SR
    for nme,t in J['ev']:
        f,g=FN[nme]; add(s,f(),t,g)
        if nme=='r': env[n(t):n(t+1.5)]*=.16                            # silence avant le verdict
        if nme in'ib': d=n(.28); a=n(t); L=min(d,N-a); L>0 and env.__setitem__(slice(a,a+L),env[a:a+L]*np.linspace(.35,1,L))
    x=m*env*.62+s*.8; x=np.tanh(x*1.05); f=n(.02); x[-f:]*=np.linspace(1,0,f)
    wavfile.write(out+'.wav',SR,(x/np.abs(x).max()*.93*32767).astype(np.int16))
    subprocess.run(['ffmpeg','-y','-v','error','-i',vid,'-i',out+'.wav','-map','0:v','-map','1:a','-c:v','copy','-af','loudnorm=I=-14:TP=-1.5:LRA=9','-ar','44100','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',out+'.mp4'],check=True)
main(*sys.argv[1:5])
