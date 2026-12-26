"""Agrandit les écussons (150 px) en autocollants nets 720 px + couleur dominante du club."""
import cv2, numpy as np, sys, json, colorsys, os, hashlib
def rd(tid):
    from PIL import Image
    im=np.array(Image.open(f'logos/{tid}.png').convert('RGBA'))
    if im[:,:,3].min()>250:                                     # fond blanc opaque : rendu transparent depuis les bords
        m=np.zeros((im.shape[0]+2,im.shape[1]+2),np.uint8); g=im[:,:,:3].copy()
        for p in((0,0),(im.shape[1]-1,0),(0,im.shape[0]-1),(im.shape[1]-1,im.shape[0]-1)):
            if g[p[1],p[0]].min()>235: cv2.floodFill(g,m,p,(255,255,255),(12,)*3,(12,)*3,4|cv2.FLOODFILL_MASK_ONLY|(255<<8))
        im[m[1:-1,1:-1]>0]=[255,255,255,0]
    return cv2.cvtColor(im,cv2.COLOR_RGBA2BGRA)
def big(tid, S=720):
    im=rd(tid)
    a=im[:,:,3]; ys,xs=np.where(a>20); im=im[ys.min():ys.max()+1,xs.min():xs.max()+1]
    f=im.astype(np.float32)/255; f[:,:,:3]*=f[:,:,3:]           # premultiplié
    k=(S-90)/max(im.shape[:2])
    for _ in range(3):                                          # x~4.5 par étapes : lisse puis raidit les bords
        s=k**(1/3); f=cv2.resize(f,None,fx=s,fy=s,interpolation=cv2.INTER_CUBIC)
        b=cv2.GaussianBlur(f,(0,0),1.6*s); f=np.clip(f+0.9*(f-b),0,1)
        lo=cv2.erode(cv2.GaussianBlur(f,(0,0),.8),np.ones((3,3))); hi=cv2.dilate(cv2.GaussianBlur(f,(0,0),.8),np.ones((3,3))); f=np.clip(f,lo,hi)
    A=np.clip((f[:,:,3]-.5)*3+.5,0,1); h,w=A.shape
    c=np.zeros((S,S,4),np.float32); y=(S-h)//2; x=(S-w)//2
    rgb=f[:,:,:3]/np.maximum(f[:,:,3:],.25); c[y:y+h,x:x+w,:3]=np.clip(rgb,0,1); c[y:y+h,x:x+w,3]=A
    al=c[:,:,3]; R=17                                            # contour blanc d'autocollant
    ker=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*R+1,2*R+1)); m=cv2.morphologyEx((al>.4).astype(np.uint8),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(41,41)))
    o=cv2.GaussianBlur(cv2.dilate(m,ker).astype(np.float32),(0,0),1.6); o=np.clip((o-.5)*2.4+.5,0,1)
    out=np.dstack([c[:,:,:3]*al[...,None]+(1-al[...,None]),o]); cv2.imwrite(f'big/{tid}.png',(out*255).astype(np.uint8))
FIX={'42':'#E0162B','1346':'#3FA9E0','541':'#5B3FA0','4512':'#F2C200','49':'#1E46C8','52':'#1B4FA8','33':'#D81420','50':'#4FA9DE','529':'#A50044','85':'#0A2A66','40':'#C8102E','157':'#DC052D','165':'#E8B400','496':'#24242C','505':'#0B4EA2','489':'#C8102E','492':'#1290D8','645':'#A8182D','611':'#14357A','549':'#24242C','211':'#D81E1E','212':'#0E4DA4','228':'#0B7A4B','47':'#1A2A5E','81':'#2FAEE0'}
def colour(tid):
    if tid in FIX: return FIX[tid]
    im=rd(tid).astype(float); p=im[im[:,:,3]>200][:,:3][:,::-1]/255
    H={}
    for r,g,b in p[::3]:
        h,s,v=colorsys.rgb_to_hsv(r,g,b)
        if s<.35 or v<.22: continue
        k=int(h*24+.5)%24; H.setdefault(k,[]).append((r,g,b))
    if not H or sum(map(len,H.values()))<len(p[::3])*.06: return '#2B2B33'
    k=max(H,key=lambda k:len(H[k])); r,g,b=np.median(H[k],0); h,s,v=colorsys.rgb_to_hsv(r,g,b)
    s=max(.72,min(s,.95)); v=max(.55,min(v,.9)); r,g,b=colorsys.hsv_to_rgb(h,s,v); return '#%02X%02X%02X'%tuple(int(x*255) for x in(r,g,b))
if __name__=='__main__':
    os.makedirs('big',exist_ok=True); C={}
    for f in sys.argv[1:]: big(f); C[f]=colour(f)
    json.dump(C,open('colours.json','w')); print(C)
