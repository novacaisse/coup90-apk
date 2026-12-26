import subprocess,json,wave,sys,numpy as np
SR=44100;v=sys.argv[1];J=json.load(open(f'out/{v}.json'));M=J['ep']['m'];D=J['dur'];N=int(D*SR);rng=np.random.default_rng(4)
BPM,prog,roots={'ticket':(124,[[57,60,64],[53,57,60],[60,64,67],[55,59,62]],[33,41,36,43]),'quiz':(130,[[60,64,67],[60,64,69],[53,57,60],[55,59,62]],[36,33,41,43]),'histoire':(112,[[60,64,67],[57,60,64],[53,57,60],[55,59,62]],[36,33,41,43])}[J['ep']['m']]
m2=lambda m:440*2**((m-69)/12)
def add(b,s,t,g=1,p=0):
    i=int(max(0,t)*SR);n=min(len(s),b.shape[1]-i)
    if n>0:b[0,i:i+n]+=s[:n]*g*(1-max(0,p));b[1,i:i+n]+=s[:n]*g*(1+min(0,p))
T=lambda d:np.arange(int(d*SR))/SR
def kick():
    t=T(.3);return np.sin(2*np.pi*np.cumsum(46+90*np.exp(-t*30))/SR)*np.exp(-t*9)
def noise(d,k):
    t=T(d);return np.diff(np.r_[0,rng.standard_normal(len(t))])*np.exp(-t*k)
def pl(f,d=.4,k=9):
    t=T(d);return (np.sin(2*np.pi*f*t)+.3*np.sin(4*np.pi*f*t)+.12*np.sin(6*np.pi*f*t))*np.exp(-t*k)*np.minimum(1,t/.004)
def swoosh(d=.45):
    t=T(d);x=np.convolve(rng.standard_normal(len(t)),np.ones(6)/6,'same');return x*np.sin(np.pi*t/d)**2
def pap(d):
    t=T(d);return noise(d,0)*(.45+.55*np.sign(np.sin(2*np.pi*34*t)))*.5+.12*np.sin(2*np.pi*420*t)*np.sign(np.sin(2*np.pi*34*t))
mus=np.zeros((2,N));fx=np.zeros((2,N));vo=np.zeros((2,N));b=60/BPM
raw=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f'vo/{v}.mp3','-af','atempo=1.1','-f','f32le','-ac','1','-ar',str(SR),'-'],capture_output=True,check=True).stdout,np.float32).astype(float)
raw=raw/abs(raw).max()*.92
if M=='quiz':
    c=int(J['cut']*SR);add(vo,raw[:c],.12);add(vo,raw[c:],.12+c/SR+J['gap'])
else:add(vo,raw,.12)
k=0
while k*b<D-.2:
    t=k*b;bar=k//4;ch=prog[bar%4];gap=M=='quiz' and J['cd']-.1<t<J['cd']+2.2
    if not gap:
        add(mus,kick(),t,.3)
        if k%2:add(mus,noise(.12,30),t,.09)
    for q in range(4):
        if not gap or M!='quiz':add(mus,noise(.05,75),t+q*b/4,.05 if q%2 else .03,.3)
    for o,g in ((0,.2),(.5,.13)) if M!='histoire' else ((0,.2),(.75,.13)):add(mus,pl(m2(roots[bar%4]+(12 if o else 0)),b*.9,4),t+o*b,g if not gap else g*.4)
    for q in range(2):add(mus,pl(m2(ch[(k*2+q)%3]+12),.35,8),t+q*b/2,.075,(-.4,.4)[q])
    if M=='histoire' or k%4 in(1,2):
        for x in ch:add(mus,pl(m2(x),.3,10),t+(b/2 if M!='histoire' else 0),.05)
    k+=1
t=np.arange(N)/SR;mus*=np.clip(t/.05,0,1)*np.clip((D-t)/.8,0,1);nc=0
for s,kd in J['sfx']:
    if kd.startswith('print'):add(fx,pap(float(kd[6:])),s,.2)
    elif kd=='tear':add(fx,noise(.22,9),s,.2)
    elif kd=='hit':add(fx,kick(),s,.7);add(fx,noise(.3,18),s,.13)
    elif kd=='pop':
        q=T(.12);add(fx,np.sin(2*np.pi*np.cumsum(640+520*np.exp(-q*40))/SR)*np.exp(-q*34),s,.28)
    elif kd=='tick':add(fx,pl(1900 if M=='quiz' else 700,.09,50),s,.35 if M=='quiz' else .13)
    elif kd=='coin':add(fx,pl(900+nc%20*45,.12,30),s,.11);nc+=1
    elif kd=='ding':add(fx,pl(1568,.9,4),s,.2);add(fx,pl(2093,.9,4),s+.09,.15)
    elif kd=='win':[add(fx,pl(m2(72+x),.8,5),s+i*.06,.17) for i,x in enumerate((0,4,7,12))]
    elif kd=='whoosh':add(fx,swoosh(),s-.15,.25)
e=np.abs(vo[0]);w=int(.15*SR);cs=np.cumsum(np.r_[np.zeros(w),e,np.zeros(w)]);env=((cs[2*w:]-cs[:-2*w])/(2*w))[:N]
duck=1-.5*np.clip(env/.05,0,1)
mix=np.tanh((vo+mus*duck+fx*.9)*.95)
with wave.open(f'out/{v}.wav','wb') as f:f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes((mix.T*32000).astype(np.int16).tobytes())
