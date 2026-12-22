"""2D LBM (D2Q9) on the horizontal slice at the unit's window height, one run per case -> wind.json.
usage: gcc -O3 -march=native lbm2d.c -o lbm2d -lm && python3 04_lbm2d.py   (u0/tau are set inside lbm2d.c)"""
import json,numpy as np,subprocess,base64,math,sys
from matplotlib.path import Path
from concurrent.futures import ThreadPoolExecutor
from common import cfg,ddir
C=cfg();S=json.load(open('site.json'));H=C['slice_h'];L=C['lbm2d'];dx=L['dx'];NX=NY=L['N'];CT=np.array(L['center'],float)
polys=[np.array([[x,-z] for x,z in b['r']]) for b in S if b['b']<=H<=b['t'] and len(b['r'])>=3 and not b.get('v') and b.get('s')!=2]
print('slice height',H,'polygons',len(polys))
RS='resample' in sys.argv   # keep u2_*.bin and only redo the sampling
def setup(th):
    d=np.array(ddir(th));n=np.array([-d[1],d[0]]);I,J=np.meshgrid(np.arange(NX),np.arange(NY))
    P=CT+((I-NX/2)*dx)[...,None]*d+((J-NY/2)*dx)[...,None]*n;pts=P.reshape(-1,2);m=np.zeros(len(pts),bool)
    for pg in polys:m|=Path(pg).contains_points(pts)
    return d,n,m.reshape(NY,NX).astype(np.uint8)
def run(c):
    name,th=c;d,n,m=setup(th)
    if RS:return name,th,d,n,m,np.fromfile(f'u2_{th}.bin',np.float32).reshape(NY,NX,2)
    m.tofile(f'm2_{th}.bin')
    subprocess.run(['./lbm2d',str(NX),str(NY),str(L['steps']),str(L['avg']),f'm2_{th}.bin',f'u2_{th}.bin'],check=True,stderr=subprocess.DEVNULL)
    return name,th,d,n,m,np.fromfile(f'u2_{th}.bin',np.float32).reshape(NY,NX,2)
with ThreadPoolExecutor(2) as ex:res=list(ex.map(run,C['cases']))
G=180;half=180.0;xs=np.linspace(-half,half,G)+CT[0];ys=np.linspace(half,-half,G)+CT[1];X,Y=np.meshgrid(xs,ys)
def sample(a,d,n,Xw,Yw):
    rel=np.stack([Xw-CT[0],Yw-CT[1]],-1);i=rel@d/dx+NX/2;j=rel@n/dx+NY/2
    i0=np.clip(np.floor(i).astype(int),0,NX-2);j0=np.clip(np.floor(j).astype(int),0,NY-2);fi=(i-i0)[...,None];fj=(j-j0)[...,None]
    return a[j0,i0]*(1-fi)*(1-fj)+a[j0,i0+1]*fi*(1-fj)+a[j0+1,i0]*(1-fi)*fj+a[j0+1,i0+1]*fi*fj
out=[];PR={k:w['probe'] for k,w in C['unit']['windows'].items()}
for name,th,d,n,m,u in res:
    uw=u[...,0:1]*d+u[...,1:2]*n;U=sample(uw,d,n,X,Y);sp=np.hypot(U[...,0],U[...,1]);M=sample(m[...,None].astype(float),d,n,X,Y)[...,0]>.5
    q=np.clip(sp/2*254,0,254).astype(np.uint8);q[M]=255
    Xs,Ys=X[::2,::2],Y[::2,::2];Us=sample(uw,d,n,Xs,Ys);Ms=sample(m[...,None].astype(float),d,n,Xs,Ys)[...,0]>.5
    vu=np.clip(np.round(Us/2.2*127),-127,127).astype(np.int8);vu[Ms]=0;pr={}
    for k,(px,py) in PR.items():
        gx,gy=np.meshgrid(np.linspace(px-1.5,px+1.5,3),np.linspace(py-1.5,py+1.5,3));v=sample(uw,d,n,gx,gy);pr[k]=round(float(np.hypot(v[...,0],v[...,1]).mean()),2)
    def pw(w):
        px,py=(w['p'][i]+3*w['n'][i] for i in(0,1));gx,gy=np.meshgrid(np.linspace(px-1.5,px+1.5,3),np.linspace(py-1.5,py+1.5,3));v=sample(uw,d,n,gx,gy);return round(float(np.hypot(v[...,0],v[...,1]).mean()),3)
    mp={u:{k:pw(w) for k,w in ws.items()} for u,ws in C.get('multi',{}).get('units',{}).items()}
    print(name,th,pr,'max',round(float(sp[~M].max()),2))
    out.append(dict(n=name,deg=th,q=base64.b64encode(q.tobytes()).decode(),v=base64.b64encode(vu.tobytes()).decode(),p=pr,**({'mp':mp} if mp else {})))
json.dump(dict(G=G,half=half,cx=float(CT[0]),cy=float(CT[1]),cases=out),open('wind.json','w'),separators=(',',':'),ensure_ascii=False)
