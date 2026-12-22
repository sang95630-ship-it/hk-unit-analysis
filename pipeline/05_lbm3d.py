"""3D LBM (D3Q19) for one case -> w3d_<deg>.json (base64 int8 field, section plane, window probes).
usage: gcc -O3 -march=native -fopenmp lbm3d.c -o lbm3d -lm && python3 05_lbm3d.py <deg> [dx]
options after <deg> [dx]:  s2 = also use site.json entries with "s":2 (future scenario, output tag <deg>s2);  resample = keep u3_*.bin and only redo the sampling.
lbm3d config: N,H,dx,... as before; optional NX,NY,up (cells upstream of center, at the config dx) for a longer upstream domain, out_top (m) for taller output.
site.json entries with "v":1 are drawn on the page but not used as solids. config "multi" = {"floors":{name:height},"units":{unit:{window:{p,n}}}} adds meta "mp" (probe ratios); optional multi.slices = [floor names],
multi.slice_half (m) adds 3 m horizontal slices of the 3D field at those floors: meta "sl" + base64 "sb64" (int8 E,N pairs, -128 = solid).
Budget: ~14-16 MLUPS on 2 cores. 3 m grid (1.1M cells, 5200 steps) ~6.6 min; 2 m grid ~30 min -> run in background with long timeout."""
import json,numpy as np,subprocess,sys,math,time,base64,os
from matplotlib.path import Path
from scipy.ndimage import map_coordinates
from common import cfg,ddir
C=cfg();L=C['lbm3d'];opt=[a for a in sys.argv[2:] if a in('s2','resample')];num=[a for a in sys.argv[2:] if a not in opt];S2='s2' in opt;th=float(sys.argv[1]);dx=float(num[0]) if num else L['dx']
cells=lambda n:int(round(n*L['dx']/dx));NX=cells(L.get('NX',L.get('N')));NY=cells(L.get('NY',L.get('N')));UP=cells(L['up']) if 'up' in L else NX/2;NZ=int(round(L['H']/dx));CT=np.array(L['center'],float)
steps=int(L['steps']*L['dx']/dx);avg=int(L['avg']*L['dx']/dx);tag=f"{int(th)}"+('s2' if S2 else '')+('' if dx==L['dx'] else f'_{dx:g}m')
S=[b for b in json.load(open('site.json')) if not b.get('v') and (S2 or b.get('s')!=2)];d=np.array(ddir(th));n=np.array([-d[1],d[0]])
I,J=np.meshgrid(np.arange(NX),np.arange(NY));pts=(CT+((I-UP+.5)*dx)[...,None]*d+((J-NY/2+.5)*dx)[...,None]*n).reshape(-1,2)
h=(np.arange(NZ)+.5)*dx;mask=np.zeros((NZ,NY,NX),np.uint8)
for b in S:
    pg=np.array([[x,-z] for x,z in b['r']]);lo,hi=pg.min(0),pg.max(0)
    sel=(pts[:,0]>=lo[0]-dx)&(pts[:,0]<=hi[0]+dx)&(pts[:,1]>=lo[1]-dx)&(pts[:,1]<=hi[1]+dx)
    if not sel.any():continue
    ins=np.zeros(len(pts),bool);ins[sel]=Path(pg).contains_points(pts[sel])
    if ins.any():
        col=ins.reshape(NY,NX)
        for k in np.where((h>=max(0,b['b']))&(h<=b['t']))[0]:mask[k][col]=1
ck=f'ckpt_{tag}.bin'   # an interrupted run resumes from here, unless the model has changed since
if os.path.exists(ck) and not(os.path.exists(f'm3_{tag}.bin') and open(f'm3_{tag}.bin','rb').read()==mask.tobytes()):os.remove(ck)
mask.tofile(f'm3_{tag}.bin');print(f'{tag}: {NX}x{NY}x{NZ} cells, {steps} steps, solid {mask.mean():.3f}')
t0=time.time()
if 'resample' not in opt:
  r=subprocess.run(['./lbm3d',str(NX),str(NY),str(NZ),str(steps),str(avg),f'm3_{tag}.bin',f'u3_{tag}.bin',str(L['u0']),str(L['tau']),str(L['z0']/dx),str(C['slice_h']/dx)],capture_output=True,text=True,env={**os.environ,'LBM_CKPT':ck})
  print(r.stderr[-200:],'wall',round(time.time()-t0,1))
  if r.returncode:sys.exit('LBM failed/unstable: lower u0, raise tau, or coarsen dx (record what you used)')
U=np.fromfile(f'u3_{tag}.bin',np.float32).reshape(NZ,NY,NX,3);M=mask
def inlet(H):return np.where(H>L['z0'],np.log(np.maximum(H,L['z0'])/L['z0'])/math.log(C['slice_h']/L['z0']),0)
def samp(E,N,H):
    rel=np.stack([E-CT[0],N-CT[1]],-1);i=rel@d/dx+UP-.5;j=rel@n/dx+NY/2-.5;k=H/dx-.5;co=np.stack([k,j,i])
    o=np.stack([map_coordinates(U[...,c],co,order=1,mode='nearest') for c in range(3)],-1)
    sol=map_coordinates(M.astype(np.float32),co,order=0,mode='nearest')>.5;ins=(i>=0)&(i<=NX-1)&(j>=0)&(j<=NY-1)
    v=np.concatenate([o[...,0:1]*d+o[...,1:2]*n,o[...,2:3]],-1)
    ui=inlet(H)[...,None]*np.concatenate([np.broadcast_to(d,E.shape+(2,)),np.zeros(E.shape+(1,))],-1)
    return np.where(ins[...,None],v,ui),sol&ins
# sanity: domain-mean speed ratio at slice height should be ~0.7-1.2 (1.74 was the outlet-pressure bug)
kk=int(C['slice_h']/dx);spm=np.linalg.norm(U[kk],axis=-1)[M[kk]==0].mean();print('mean speed ratio @slice',round(float(spm),2))
lo=.6 if C['slice_h']>=40 else .3
if not lo<spm<1.3:print('WARNING: implausible mean speed - check outlet/inlet boundary before using')
if L['u0']*math.log(L['H']/L['z0'])/math.log(C['slice_h']/L['z0'])>.1:print('NOTE: inlet at domain top exceeds 0.1 (Ma~0.17+); consider lowering u0 for low floors')
G=51;xs=CT[0]+np.linspace(-150,150,G);ys=CT[1]+np.linspace(-150,150,G);NH=27 if 'out_top' not in L else int(L['out_top']//6)+1;hs=1.5+6*np.arange(NH)
H3,N3,E3=np.meshgrid(hs,ys,xs,indexing='ij');V,SOL=samp(E3,N3,H3)
q=np.clip(np.round(V/2.2*127),-127,127).astype(np.int8);q[SOL,0]=-128
secE=C.get('sec_E',C['unit']['windows'][next(iter(C['unit']['windows']))]['p'][0]);Ns=np.arange(-66,105,3.0);Hs=1.5+3*np.arange(int(L.get('out_top',L['H'])/3))
Hm,Nm=np.meshgrid(Hs,Ns,indexing='ij');Vs,Ss=samp(np.full_like(Nm,secE),Nm,Hm)
qs=np.clip(np.round(Vs[...,1:]/2.2*127),-127,127).astype(np.int8);qs[Ss,0]=-128
pr={}
for k,w in C['unit']['windows'].items():
    px,py=w['probe'];g=np.array([(px+a,py+b,C['slice_h']+c) for a in(-1.5,0,1.5) for b in(-1.5,0,1.5) for c in(-1.5,0,1.5)])
    v,s=samp(g[:,0],g[:,1],g[:,2]);pr[k]=round(float(np.linalg.norm(v[~s],axis=1).mean()),2) if (~s).any() else None
mp={}
def win(w,H):
    p=np.array(w['p'])+3*np.array(w['n']);g=np.array([(p[0]+a,p[1]+b,H+c) for a in(-1.5,0,1.5) for b in(-1.5,0,1.5) for c in(-1.5,0,1.5)])
    v,s=samp(g[:,0],g[:,1],g[:,2]);return round(float(np.linalg.norm(v[~s],axis=1).mean()),3) if (~s).any() else None
if 'multi' in C:
    for u,ws in C['multi']['units'].items():mp[u]={f:{k:win(w,H) for k,w in ws.items()} for f,H in C['multi']['floors'].items()}
sl={};MU=C.get('multi',{})
if MU.get('slices'):
    hf=MU.get('slice_half',108);ax=np.arange(-hf,hf+.1,3.0);xe=CT[0]+ax;yn=CT[1]+ax;h_,n_,e_=np.meshgrid([MU['floors'][f] for f in MU['slices']],yn,xe,indexing='ij');vv,ss=samp(e_,n_,h_)
    qq=np.clip(np.round(vv[...,:2]/2.2*127),-127,127).astype(np.int8);qq[ss,0]=-128;sl=dict(sl=dict(G=len(ax),x0=float(xe[0]),y0=float(yn[0]),step=3.0,floors=MU['slices']),sb64=base64.b64encode(qq.tobytes()).decode())
meta=dict(G=G,L=NH,x0=float(xs[0]),y0=float(ys[0]),step=6.0,h0=1.5,secN0=-66.0,secStep=3.0,secNN=len(Ns),secNZ=len(Hs),secE=secE,k=2.2/127,p=pr,**({'mp':mp} if mp else {}),**sl,
          params=dict(dx=dx,NX=NX,NY=NY,NZ=NZ,U0=L['u0'],TAU=L['tau'],STEPS=steps,AVG=avg,z0=L['z0'],href=C['slice_h']),
          b64=base64.b64encode(q.tobytes()+qs.tobytes()).decode())
json.dump(meta,open(f'w3d_{tag}.json','w'),separators=(',',':'));print('probes',pr)
