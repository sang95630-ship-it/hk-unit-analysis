"""Set-up helpers for lbm3d_v2: nested grids, voxelisation, synthetic inflow turbulence, probe stencils, time-series statistics.
Frame: x downwind, y to the left of the wind, z up, metres (or tunnel metres). Everything physical is given once and converted per grid level."""
import numpy as np,os,subprocess,json,time
from matplotlib.path import Path
class Grid:
    """levels: list of dict(lo=(x,y), hi=(x,y,z)) from coarse to fine; dx0 = coarsest spacing. Boxes are snapped to the parent grid; x length to 16 cells."""
    def __init__(s,dx0,boxes,origin=(0.,0.)):
        s.L=[]
        for n,b in enumerate(boxes):
            dx=dx0/2**n;pd=dx if n==0 else 2*dx;ref=np.array(origin) if n==0 else s.L[-1]['x0']
            iz=0 if n==0 else int(round((b.get('z',0)-s.L[-1]['z0'])/pd));i0=np.floor((np.array(b['lo'])-ref)/pd+1e-6).astype(int);x0=ref+i0*pd;m=16 if n==0 else 8
            nx=int(np.ceil((b['hi'][0]-x0[0])/pd/m-1e-6))*m;ny=int(np.ceil((b['hi'][1]-x0[1])/pd-1e-6));z0=0 if n==0 else s.L[-1]['z0']+iz*pd;nz=int(np.ceil((b['hi'][2]-z0)/pd-1e-6));q=1 if n==0 else 2
            s.L.append(dict(dx=dx,x0=x0,z0=z0,nx=nx*q,ny=ny*q,nz=nz*q,o=(0,0,0) if n==0 else (int(i0[0]),int(i0[1]),iz)))
            if n:
                p=s.L[-2];l=s.L[-1]
                assert i0.min()>=2 and i0[0]+nx<=p['nx']-2 and i0[1]+ny<=p['ny']-2 and iz+nz<=p['nz']-2,('child box must stay 2 parent cells inside',n)
    def cells(s):return [l['nx']*l['ny']*l['nz'] for l in s.L]
    def cost(s):return sum(c*2**n for n,c in enumerate(s.cells()))      # cell updates per coarse step
def voxels(l,prisms):
    """prisms: list of (polygon Nx2 in the wind frame, base, top)."""
    x=l['x0'][0]+(np.arange(l['nx'])+.5)*l['dx'];y=l['x0'][1]+(np.arange(l['ny'])+.5)*l['dx'];z=l['z0']+(np.arange(l['nz'])+.5)*l['dx'];m=np.zeros((l['nz'],l['ny'],l['nx']),np.uint8)
    for pg,b,t in prisms:
        pg=np.asarray(pg,float);lo,hi=pg.min(0),pg.max(0);ix=np.where((x>=lo[0])&(x<=hi[0]))[0];iy=np.where((y>=lo[1])&(y<=hi[1]))[0];k=np.where((z>=max(b,0))&(z<=t))[0]
        if not(len(ix) and len(iy) and len(k)):continue
        X,Y=np.meshgrid(x[ix],y[iy]);ins=Path(pg).contains_points(np.c_[X.ravel(),Y.ravel()]).reshape(X.shape)
        if ins.any():
            for kk in k:m[kk,iy[0]:iy[-1]+1,ix[0]:ix[-1]+1][ins]=1
    return m
def turbulence(nt,ny,nz,Lc,seed=1):
    """divergence-free von Karman field, unit variance per component; Lc = longitudinal integral scale in coarse cells; wavelengths below 4 cells removed."""
    r=np.random.default_rng(seed);nz2=2*((nz+1)//2);sh=(nt,ny,nz2);w=np.stack([np.fft.rfftn(r.standard_normal(sh).astype(np.float32)) for _ in range(3)])
    k=[2*np.pi*np.fft.fftfreq(nt)[:,None,None],2*np.pi*np.fft.fftfreq(ny)[None,:,None],2*np.pi*np.fft.rfftfreq(nz2)[None,None,:]];k2=k[0]**2+k[1]**2+k[2]**2;k2[0,0,0]=1
    Lp=Lc/.747;E=k2*k2*Lp**4/(1+k2*Lp*Lp)**(17/6);A=np.sqrt(E)/k2**.5*np.exp(-(k2/(2*np.pi/4)**2)**4)
    A[0,0,0]=0;div=(k[0]*w[0]+k[1]*w[1]+k[2]*w[2])/k2
    out=np.empty((nt,ny,nz,3),np.float32)
    for c in range(3):
        f=np.fft.irfftn((w[c]-k[c]*div)*A,s=sh,axes=(0,1,2))[:,:,:nz];out[...,c]=f/f.std()
    return out
def stencil(G,masks,P):
    """trilinear stencil in the finest level that contains each point; solid cells are left out and the weights renormalised."""
    rec=[]
    for p in np.atleast_2d(P):
        for n in range(len(G.L)-1,-1,-1):
            l=G.L[n];q=np.array([(p[0]-l['x0'][0])/l['dx']-.5,(p[1]-l['x0'][1])/l['dx']-.5,max((p[2]-l['z0'])/l['dx']-.5,0)]);i=np.floor(q).astype(int)
            if (i>=0).all() and (i+1<np.array([l['nx'],l['ny'],l['nz']])).all() and not(l['z0']>0 and p[2]<l['z0']+.5*l['dx']):break
        fr=q-i;ids=[];ws=[];ch=G.L[n+1] if n+1<len(G.L) else None
        for e in range(8):
            d=np.array([e&1,e>>1&1,e>>2&1]);c=i+d;ids.append((c[2]*l['ny']+c[1])*l['nx']+c[0]);ws.append(np.prod(np.where(d,fr,1-fr))*(masks[n][c[2],c[1],c[0]]==0 and not(ch is not None and all(ch['o'][a]<=c[a]<ch['o'][a]+(ch['nx'],ch['ny'],ch['nz'])[a]//2 for a in range(3)))))
        s=sum(ws);rec.append((n,ids,[a/s if s>0 else 0 for a in ws],s))
    return rec
def write_points(fn,rec):
    with open(fn,'wb') as f:
        np.int32(len(rec)).tofile(f)
        for n,i,w,_ in rec:np.int32(n).tofile(f);np.array(i,np.int64).tofile(f);np.array(w,np.float32).tofile(f)
def run(D,G,prisms,prof,uref_lat,Uref,nu,P,steps,avg_from,every=2,chunk=10,Lturb=1.,z0=None,Cs=.1,exe='lbm3d_v2',nt=1024,threads=None,seed=1,zadv=None,ust=0.,cw=2.5,delta=1e9):
    """prof(z)->(U,su,sv,sw) in m/s; uref_lat = lattice speed that corresponds to Uref. z0: ground roughness (same units as the grid; one value, or one per level) or None for a smooth floor.
    ust: friction velocity of the approach flow (inflow shear stress -ust^2(1-z/delta) and mixing-length viscosity 0.4*ust*z in the first cw cells above the ground)."""
    os.makedirs(D,exist_ok=True);l0=G.L[0];z=(np.arange(l0['nz'])+.5)*l0['dx'];pr=np.array([prof(a) for a in z]);sc=uref_lat/Uref;b=-np.minimum(ust**2*np.clip(1-z/delta,0,1)/np.maximum(pr[:,3],1e-9),.8*pr[:,1]);pr=np.c_[pr[:,0],np.sqrt(np.maximum(pr[:,1]**2-b**2,0)),pr[:,2:4],b];(pr*sc).astype(np.float32).tofile(D+'/prof.f32')
    masks=[voxels(l,prisms) for l in G.L];[m.tofile(D+f'/m{n}.u8') for n,m in enumerate(masks)]
    if nt:turbulence(nt,l0['ny'],l0['nz'],Lturb/l0['dx'],seed).tofile(D+'/tb.f32')
    rec=stencil(G,masks,P) if P is not None else [];write_points(D+'/pts.bin',rec);dt0=l0['dx']*sc;nu0=nu*dt0/l0['dx']**2;uadv=float(np.array(prof(zadv if zadv else G.L[-1]['nz']*G.L[-1]['dx']*.5))[0]*sc)
    with open(D+'/case.txt','w') as f:
        f.write(f"{len(G.L)} {steps} {avg_from} {every} {chunk} {nu0:.9g} {Cs} {D}/prof.f32 {D}/tb.f32 {D}/pts.bin {D}/out {D}/ck {nt} {uadv:.6g} {ust*sc:.6g} {cw}\n")
        for n,l in enumerate(G.L):f.write(f"{l['nx']} {l['ny']} {l['nz']} {l['o'][0]} {l['o'][1]} {l['o'][2]} {((z0[n] if isinstance(z0,(list,tuple)) else z0)/l['dx'] if z0 else 0):.6g} {D}/m{n}.u8\n")
    hf=masks[0].any(axis=2).mean();t0=time.time();env=dict(os.environ)
    if threads:env['OMP_NUM_THREADS']=str(threads)
    r=subprocess.run([exe,D+'/case.txt'],env=env,stderr=open(D+'/log.txt','a'));info=dict(ok=r.returncode==0,wall=time.time()-t0,cells=G.cells(),dx=[l['dx'] for l in G.L],dt0=dt0,uref_lat=uref_lat,Uref=Uref,steps=steps,every=every,chunk=chunk,blockage=float(hf),Cs=Cs,z0=z0,near=[r[3] for r in rec])
    json.dump(info,open(D+'/info.json','w'));return info
def series(D,npts):
    """chunk means at the probes, [time, point, (u,v,w,p,|u|,uu,vv,ww)] normalised by Uref (p as Cp = (p-p0)/(0.5 rho Uref^2))"""
    I=json.load(open(D+'/info.json')) if os.path.exists(D+'/info.json') else None;a=np.fromfile(D+'/out.pts',np.float32);a=a[:len(a)//(npts*8)*npts*8].reshape(-1,npts,8).astype(float)
    u=I['uref_lat'];a[...,[0,1,2,4]]/=u;a[...,3]/=.5*u*u;a[...,5:]/=u*u;return I,a
def field(D,G,n):
    l=G.L[n];I=json.load(open(D+'/info.json'));u=I['uref_lat'];a=np.memmap(D+f'/out.L{n}',np.float32,'r').reshape(6,l['nz'],l['ny'],l['nx']);return a,np.array([1/u,1/u,1/u,1/(.5*u*u),1/u,1/(u*u)])
