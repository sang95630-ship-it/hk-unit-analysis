"""One real unit x wind direction with lbm3d_v2 on nested grids. Scope (docs/validation.md section 10): mean wind speed in front of windows 12 m or more above ground.
Points below 12 m are dropped, and no pressure is written: Cp, window pressure and cross-ventilation are outside the validated range.
usage: v2_case.py run <unit folder> <deg> <finest dx> [ext=1.0]  |  geom <unit folder> <deg> <finest dx>  |  score <unit folder> <deg> <finest dx>  |  gci <unit folder> <deg> <dx1> <dx2> <dx3>  (fine to coarse)
Domain: at least 5 x tallest building upwind, sideways and above, 10 x downwind, measured from the edge of the modelled buildings.
Inflow: the same log profile as the old solver (z0 = 1 m, ratio 1 at window height) up to 500 m, plus synthetic turbulence. env V2, OUT."""
import sys,os,json,math,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import v2lib as v
from common import cfg,ddir
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..');OUT=os.environ.get('OUT','.')
SET={ # finest box half sizes along/across the wind and its top; the next level; u_ref = lattice speed at 100 m
 'yoho-town-3-29h':dict(fine=(72,72,132),mid=(200,180,200)),
 'greenfields-2-5f':dict(fine=(72,72,54),mid=(200,180,150),H=18.0)}      # H: middle of the window measured by the input audit (docs/input-audit.md 2.1 on branch claude/input-audit); config.json still has 15.1 m
Z0=1.;ZST=.1;KAP=.4;ZTOP=500.   # approach roughness; street-level roughness where buildings are modelled
def setup(un,deg,dx):
    C=cfg(f'{R}/{un}/config.json');S=[b for b in json.load(open(f'{R}/{un}/site.json')) if not b.get('v') and b.get('s')!=2 and len(b['r'])>=3];d=np.array(ddir(deg));n=np.array([-d[1],d[0]]);w=C['unit']['windows'];CT=np.mean([x['probe'] for x in w.values()],0)
    tr=lambda p:np.stack([(np.asarray(p,float)-CT)@d,(np.asarray(p,float)-CT)@n],-1)
    pr=[(tr([[x,-z] for x,z in b['r']]),b['b'],b['t']) for b in S];allp=np.concatenate([p[0] for p in pr]);Hm=max(p[2] for p in pr);lo,hi=allp.min(0),allp.max(0);k=dx/1.5;D0=24*k
    s=SET[un];f,m=s['fine'],s['mid'];y=max(-lo[1],hi[1])+5*Hm
    bx=[dict(lo=(lo[0]-5*Hm,-y),hi=(hi[0]+10*Hm,y,6.6*Hm)),dict(lo=(lo[0]-250,lo[1]-100),hi=(hi[0]+300,hi[1]+100,370)),dict(lo=(-420,-330),hi=(330,330,250)),dict(lo=(-m[0],-m[1]),hi=(m[0],m[1],m[2])),dict(lo=(-f[0],-f[1]),hi=(f[0],f[1],f[2]))]
    bx[1]={'lo':tuple(np.maximum(bx[1]['lo'],np.array(bx[0]['lo'])+3*D0)),'hi':bx[1]['hi']}
    G=v.Grid(D0,bx);return C,G,pr,tr,Hm,w
def prof(H):
    us=KAP/math.log(H/Z0)
    def f(z):zz=min(max(z,1.05*Z0),ZTOP);g=max(1-z/900,.25);return (us/KAP*math.log(zz/Z0),2.4*us*g,1.9*us*g,1.25*us*g)
    return f,us
def points(C,tr,w,dx):
    """27 points per window as in the published method plus wall points; only used by v2_openfoam.py"""
    H=C['slice_h'];P=[]
    for k,x in w.items():P+=[(*tr((x['probe'][0]+a,x['probe'][1]+b)),H+c) for a in(-1.5,0,1.5) for b in(-1.5,0,1.5) for c in(-1.5,0,1.5)]
    for k,x in w.items():
        p,nn=np.array(x['p'],float),np.array(x['normal'],float)
        P+=[(*tr(p+t*nn),H) for t in(.5*dx,dx,1.5*dx)]
    return P
ZOK=12.;SHIFT=(0.,-3.,3.)   # lowest height covered by the validation; sill-height offsets evaluated in the same run
def wpoints(C,tr,w):
    """27 points per window (3 x 3 x 3 at 1.5 m, centred 3 m in front of the window) at the sill height and 3 m below / above it"""
    return [(*tr((x['probe'][0]+a,x['probe'][1]+b)),C['slice_h']+s+c) for s in SHIFT for x in w.values() for a in(-1.5,0,1.5) for b in(-1.5,0,1.5) for c in(-1.5,0,1.5)]
def gci(f,g):
    """fine-grid convergence index (Celik et al. 2008) for three grids; observed order limited to 1..2; oscillating sequences use the largest difference with Fs = 3"""
    e21,e32=f[1]-f[0],f[2]-f[1];r=g[1]/g[0];d=dict(values=f,monotone=e21*e32>0)
    if e21*e32>0 and abs(e32)>abs(e21):q=math.log(e32/e21)/math.log(r);p=min(max(q,1.),2.);G=1.25*abs(e21)/(r**p-1);d.update(order=round(q,2),order_used=round(p,2))
    elif abs(e21)<1e-9 and abs(e32)<1e-9:G=0.
    else:G=3*max(abs(e21),abs(e32))/2 if e21*e32<=0 else 1.25*abs(e21)/(r-1)
    d.update(gci_abs=round(G,3),gci_pct=round(100*G/max(f[0],1e-9),1));return d
def solids(G,pr,P):
    from matplotlib.path import Path
    l=G.L[-1];o=[]
    for p in P:
        c=[(math.floor((p[a]-(l['x0'][a] if a<2 else 0))/l['dx'])+.5)*l['dx']+(l['x0'][a] if a<2 else 0) for a in range(3)];o.append(any(b<=c[2]<=t and Path(pg).contains_point(c[:2]) for pg,b,t in pr))
    return o
def main():
    a=sys.argv[1:];un,deg,dx=a[1],float(a[2]),float(a[3]);kw=dict(x.split('=') for x in a[4:] if '=' in x);C,G,pr,tr,Hm,w=setup(un,deg,dx);H=C['slice_h']=SET[un].get('H',C['slice_h']);f,us=prof(H);pr=[] if 'empty' in a else pr;D=f'{OUT}/{un[:5]}_{int(deg)}_{dx:g}'+('e' if 'empty' in a else '');P=wpoints(C,tr,w)
    l=G.L[0];U=l['nx']*l['dx'];uh=f(100)[0];ur=.05/uh   # lattice speed .05 at 100 m
    spin=int(1.3*U/l['dx']/(ur*f(400)[0]));avg=int(float(kw.get('ext',1))*60*100/l['dx']/.05)
    if a[0]=='geom':
        m=[v.voxels(x,pr) for x in G.L];fr=m[1].any(axis=2);A=fr.sum()*G.L[1]['dx']**2;print(un,deg,dx,'Hmax',Hm,'domain m',round(U),round(l['ny']*l['dx']),round(l['nz']*l['dx']),'cells',G.cells(),[round(x['dx'],2) for x in G.L],'fine-step cost %.2fM'%(G.cost()/16/1e6),'blockage %.2f%%'%(100*A/(l['ny']*l['nz']*l['dx']**2)),'coarse steps',spin,avg,'est s @55MLUPS',round(G.cost()*(spin+avg)/55e6));return
    if a[0]=='run':
        I=v.run(D,G,pr,f,ur,1.,1.5e-5/5,np.array(P,float),spin+avg,spin,Lturb=150.,z0=[Z0,Z0]+[ZST]*(len(G.L)-2),zadv=100.,ust=us,delta=900.,cw=2.5,exe=os.environ.get('V2','./lbm3d_v2'),nt=768);I.update(spin=spin,deg=deg,unit=un,H=H);json.dump(I,open(D+'/info.json','w'));print({k:I[k] for k in('ok','cells','wall','steps','spin')});return
    if a[0]=='gci':
        F=[json.load(open(f'{OUT}/{un[:5]}_{int(deg)}_{float(x):g}/score.json')) for x in a[3:6]];g=[float(x) for x in a[3:6]]
        for k in F[0]:print(k,gci([f[k]['ratio'] for f in F],g))
        return
    I,q=v.series(D,len(P));q=q[math.ceil(I['spin']/(I['every']*I['chunk'])):];h=len(q)//2;so=solids(G,pr,P);o={};n=len(w)
    r=lambda b,z:float(np.linalg.norm(b[:,z,:3].mean(0),axis=1).mean())
    for m,s in enumerate(SHIFT):
        for i,k in enumerate(w):
            z=[j for j in range(27*(m*n+i),27*(m*n+i)+27) if not so[j] and P[j][2]>=ZOK]
            if not z:continue
            t=dict(ratio=round(r(q,z),3),half1=round(r(q[:h],z),3),half2=round(r(q[h:],z),3),points=len(z),height=round(H+s,1))
            if s:o[k]['sill_%+d'%s]=t
            else:o[k]=dict(t,speed=round(float(q.mean(0)[z,4].mean()),3))
    print(json.dumps(o));json.dump(o,open(D+'/score.json','w'))
if __name__=='__main__':main()
