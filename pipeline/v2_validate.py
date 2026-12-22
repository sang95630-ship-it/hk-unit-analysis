"""Wind-tunnel validation of lbm3d_v2 (criteria: docs/validation.md section 1).
usage: v2_validate.py run <A|T|C> [empty] [res=16] [ext=1.0]   |   score <A|T|C>
env V2=<solver binary>  OUT=<work dir>  DATA=<folder with the downloaded data: A/ C/ T/>
All lengths are in building widths (b = 1), velocities in units of the approach speed at building height U_H."""
import sys,os,csv,json,math,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import v2lib as v
OUT=os.environ.get('OUT','.');DATA=os.environ.get('DATA','.')
rd=lambda f:[r for r in csv.reader(open(f,encoding='utf-8-sig'))][1:]
def xl(n,sheet=0):
    import openpyxl;wb=openpyxl.load_workbook(f'{DATA}/T/mmc{n}.xlsx',data_only=True);return list(wb.worksheets[sheet].iter_rows(values_only=True))
def rot(p,a):c,s=math.cos(a),math.sin(a);p=np.atleast_2d(np.asarray(p,float)).copy();q=p.copy();q[:,0]=c*p[:,0]-s*p[:,1];q[:,1]=s*p[:,0]+c*p[:,1];return q
sqr=lambda x,y,h=.5:[(x-h,y-h),(x+h,y-h),(x+h,y+h),(x-h,y+h)]
def case(c):
    """returns dict: prof table (z,U,su,sv,sw), z0, Re, prisms, points, observations, boxes, uref"""
    if c=='A':
        b=.08;T=np.array([[float(x) for x in r] for r in rd(DATA+'/A/AF_caseA.csv')]);UH=np.interp(.16,T[:,0],T[:,1]);tab=np.c_[T[:,0]/b,T[:,1:5]/UH]
        R=np.array([[float(x) for x in r] for r in rd(DATA+'/A/RS-caseA.csv')]);P=R[:,1:4]/b;O=R[:,4:7]/UH;k=R[:,10]/UH**2
        return dict(tab=tab,ust=.05,delta=6.5,z0=7e-7/b,Re=24000/2,L=2.,prisms=[(sqr(0,0),0,2.)],P=P,O=O,k=k,uref=.06,pref=(-8,0,8),
          boxes=[dict(lo=(-10.5,-10.5),hi=(21.5,10.5,12)),dict(lo=(-8,-3),hi=(8,3,5)),dict(lo=(-2.5,-1.75),hi=(5.5,1.75,3))],spin=3200,avg=20000,H=2.)
    if c=='T':
        T=np.array([r for r in xl(1)[1:] if r[0] is not None],float);tab=np.c_[T[:,0],T[:,1],np.sqrt(T[:,3:6])]
        a=np.array([r[:10] for r in xl(4)[1:] if r[0] is not None],float);h=np.array([r[:10] for r in xl(5)[1:] if r[0] is not None],float);R=np.r_[a,h]
        pr=[(sqr(2*i,2*j),0,3. if i==j==0 else 1.) for i in(-1,0,1) for j in(-1,0,1)]
        cp=[r[1:5] for r in xl(6,1)];face=None;C=[]
        for r in cp:
            if isinstance(r[3],str):face=r[3].split('_')[1]
            elif r[3] is not None and face:C.append((face,float(r[0]),float(r[2]),float(r[3])))
        return dict(tab=tab,ust=.055,delta=9.,z0=2e-4/.1,Re=21000,L=1.35,prisms=pr,P=R[:,:3],O=R[:,3:6],k=R[:,6],cp=C,uref=.05,pref=(-10,0,6),
          boxes=[dict(lo=(-17.5,-17.5),hi=(34.5,17.5,18)),dict(lo=(-14,-5),hi=(8,5,6.5)),dict(lo=(-3,-3),hi=(4,3,4.5))],spin=6200,avg=16000,H=1.)
    if c=='C':   # wind along +x of the solver frame; block layout turned by +22.5 deg (sense fixed from the diagonal symmetry of the 45 deg measurements)
        b=.2;T=np.array([[float(x) for x in r] for r in rd(DATA+'/C/AF_caseC.csv')]);UH=np.interp(b,T[:,0],T[:,1]);tab=np.c_[T[:,0]/b,T[:,1]/UH,T[:,2]/UH,.75*T[:,2]/UH,.6*T[:,2]/UH];a=math.radians(22.5)
        R=[r for r in rd(DATA+'/C/RS_caseC.csv') if r[1]=='22.5' and r[2]=='2D'];P=rot([[float(x)/b for x in r[3:6]] for r in R],a);O=np.array([float(r[6]) for r in R])/UH
        pr=[(rot(sqr(2*i,2*j),a),0,2. if i==j==0 else 1.) for i in(-1,0,1) for j in(-1,0,1)]
        return dict(tab=tab,ust=.075,delta=4.5,z0=7.3e-4/b,Re=52000,L=1.6,prisms=pr,P=P,O=O,uref=.055,pref=(-10,0,6),
          boxes=[dict(lo=(-13.5,-13.5),hi=(26.5,13.5,12)),dict(lo=(-10,-4.5),hi=(6,4.5,4.5)),dict(lo=(-3.5,-3.5),hi=(3.5,3.5,2.75))],spin=4400,avg=14500,H=1.)
CAL=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'v2_inflow.json'))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),'v2_inflow.json')) else {}
def profile(K,cal=None):
    t=K['tab'];c=cal or {}
    def f(z):
        U=np.interp(z,t[:,0],t[:,1]) if z>=t[0,0] else t[0,1]*max(math.log((z+K['z0'])/K['z0'])/math.log((t[0,0]+K['z0'])/K['z0']),.1)
        s=c.get('sig',1.);return (U*(np.interp(z,c['z'],c['U']) if 'U' in c else 1.),)+tuple(s*np.interp(z,t[:,0],t[:,j]) for j in(2,3,4))
    return f
def faces(K):   # pressure taps: first fluid cell next to the wall
    o=[]
    for f,x,z,_ in K['cp']:o.append({'windward':(-.5,0,z),'leeward':(.5,0,z),'roof':(x,0,3.)}[f])
    return o
def points(K,dx):
    P=[tuple(p) for p in K['P']]
    if 'cp' in K:
        for (f,x,z,_),q in zip(K['cp'],faces(K)):e=.5*dx;P.append({'windward':(q[0]-e,0.,z),'leeward':(q[0]+e,0.,z),'roof':(x,0.,3+e)}[f])
    return np.array(P+[K['pref']],float)
def run(c,empty=False,res=16,ext=1.):
    K=case(c);bx=K['boxes']
    if empty:bx=[{'lo':(b['lo'][0],-w),'hi':(b['hi'][0],w,b['hi'][2])} for b,w in zip(bx,(4,2.5))]
    G=v.Grid(4./res,bx);D=f'{OUT}/{c}{res}{"e" if empty else ""}';f=res/16
    if empty:   # approach-flow check: spanwise set of profiles at the building position
        P=np.array([(x,y,z) for z in (.1,.25,.5,.75,1,1.25,1.5,2,2.5,3,4,6) for x in(-1.5,0,1.5) for y in(-2.4,-1.6,-.8,0,.8,1.6,2.4)],float);steps=int((K['spin']+.3*K['avg'])*f);pr=[]
    else:P=points(K,G.L[-1]['dx']);steps=int((K['spin']+K['avg']*ext)*f);pr=K['prisms']
    I=v.run(D,G,pr,profile(K,CAL.get(c)),K['uref'],1.,1./K['Re'],P,steps,int(K['spin']*f),Lturb=K['L'],z0=CAL.get(c,{}).get('z0',K['z0']),zadv=K['H'],ust=K['ust'],delta=K['delta'],cw=CAL.get(c,{}).get('cw',2.5),exe=os.environ.get('V2','./lbm3d_v2'))
    print(c,res,'empty' if empty else '',{k:I[k] for k in('ok','cells','blockage','wall','steps')},flush=True);return I
def window(c,D,res,npts):
    I,a=v.series(D,npts);n0=int(math.ceil(case(c)['spin']*res/16/(I['every']*I['chunk'])));a=a[n0:];return I,a,len(a)//2
def empty_check(c,res=16):
    K=case(c);D=f'{OUT}/{c}{res}e';I,a,h=window(c,D,res,12*21);m=a.mean(0).reshape(12,21,8);zz=(.1,.25,.5,.75,1,1.25,1.5,2,2.5,3,4,6);p0=profile(K);o=[]
    for i,z in enumerate(zz):
        q=m[i];k=.5*(q[:,5:8].sum(1)-(q[:,:3]**2).sum(1)).mean();t=p0(z);o.append((z,q[:,0].mean(),t[0],k,.5*(t[1]**2+t[2]**2+t[3]**2)))
        print('  z %.2f  U %.3f (target %.3f, %+.1f%%)   k %.4f (target %.4f, ratio %.2f)'%(z,o[-1][1],t[0],100*(o[-1][1]/t[0]-1),k,o[-1][4],k/o[-1][4]))
    return np.array(o)
def stats(P,O,W):
    P,O=np.asarray(P,float),np.asarray(O,float);e=np.abs(P-O);r=dict(n=len(O),q=float(((e<=.25*np.abs(O))|(e<=W)).mean()),MAE=float(e.mean()))
    if O.min()>=0:
        with np.errstate(divide='ignore',invalid='ignore'):x=P/O
        r.update(FAC2=float((((x>=.5)&(x<=2))|((O<=W)&(P<=W))).mean()),FB=float(2*(O.mean()-P.mean())/(O.mean()+P.mean())),NMSE=float(((O-P)**2).mean()/(O.mean()*P.mean())))
    return {k:(round(x,3) if isinstance(x,float) else x) for k,x in r.items()}
def nearwall(K):
    from matplotlib.path import Path
    P=K['P'];d=np.full(len(P),9.)
    for pg,b,t in K['prisms']:
        lo,hi=np.min(pg,0),np.max(pg,0);dx=np.maximum(np.maximum(lo[0]-P[:,0],P[:,0]-hi[0]),0);dy=np.maximum(np.maximum(lo[1]-P[:,1],P[:,1]-hi[1]),0);d=np.where(P[:,2]<=t,np.minimum(d,np.hypot(dx,dy)),d)
    return d<=.6
def old(c):
    """the previous solver exactly as used for the published pages, scaled so that one building width (30 m) = 10 cells of 3 m"""
    import subprocess
    K=case(c);D=f'{OUT}/{c}old';os.makedirs(D,exist_ok=True);NX=NY=144;NZ=54;dx=.1;G=type('G',(),{})();G.L=[dict(dx=dx,x0=np.array([-7.2,-7.2]),z0=0.,nx=NX,ny=NY,nz=NZ,o=(0,0,0))]
    m=v.voxels(G.L[0],K['prisms']);m.tofile(D+'/m.u8')
    if not os.path.exists(D+'/u.f32'):subprocess.run([os.environ['OLD'],*map(str,(NX,NY,NZ,5200,2000,D+'/m.u8',D+'/u.f32',.06,.54,1/3,K['H']/dx))],check=True,stderr=subprocess.DEVNULL)
    U=np.fromfile(D+'/u.f32',np.float32).reshape(-1,3);r=v.stencil(G,[m],K['P']);return np.array([sum(w*U[i] for i,w in zip(a[1],a[2])) for a in r]),np.array([a[3] for a in r])
def predict(c,res=16):
    K=case(c);P=points(K,1./res);I,a,h=window(c,f'{OUT}/{c}{res}',res,len(P));A,B=a[:h].mean(0),a[h:2*h].mean(0);m=a.mean(0);n=len(K['P'])
    return K,dict(U=m[:n,:3],s=m[:n,4],k=.5*(m[:n,5:8].sum(1)-(m[:n,:3]**2).sum(1)),cp=m[n:-1,3]-m[-1,3],half=float(np.abs(np.linalg.norm(A[:n,:3],axis=1)-np.linalg.norm(B[:n,:3],axis=1)).mean()),halfmax=float(np.abs(np.linalg.norm(A[:n,:3],axis=1)-np.linalg.norm(B[:n,:3],axis=1)).max()),halfcp=float(np.abs((A-B)[n:-1,3]-(A-B)[-1,3]).mean()) if len(P)>n+1 else None,T=len(a)*I['every']*I['chunk'],info=I)
def score(cs='ATC',res=16,olds=True):
    R={};near={'new':[],'old':[]}
    for c in cs:
        K,p=predict(c,res);r={'half_diff':round(p['half'],4),'half_diff_max':round(p['halfmax'],3),'half_diff_cp':p['halfcp'],'blockage':p['info']['blockage']};mod={'new':p['U']}
        if olds:mod['old'],_=old(c)
        for t,u in mod.items():
            if c=='C':r[t]={'speed':stats(p['s'] if t=='new' else np.linalg.norm(u,axis=1),K['O'],.06)}
            else:
                so,su=np.linalg.norm(K['O'],axis=1),np.linalg.norm(u,axis=1);r[t]={'U':stats(u[:,0],K['O'][:,0],.06),'V':stats(u[:,1],K['O'][:,1],.06),'W':stats(u[:,2],K['O'][:,2],.06),'speed':stats(su,so,.06)};w=nearwall(K);near[t].append(np.c_[su[w],so[w]])
        if 'cp' in K:
            o=np.array([x[3] for x in K['cp']]);f=np.array([x[0] for x in K['cp']]);b=f!='roof';r['cp_faces']=stats(p['cp'][b],o[b],.10);r['cp_roof']=stats(p['cp'][~b],o[~b],.10);r['cp_table']=[(a,x[2],x[3],round(float(q),2)) for a,x,q in zip(f,K['cp'],p['cp'])]
        if 'k' in K:r['k']=stats(p['k'],K['k'],.005)
        R[c]=r
    for t in near:
        if near[t]:
            q=np.concatenate(near[t]);R['near_'+t]=stats(q[:,0],q[:,1],.06);R['near_'+t]['by_case']=[stats(x[:,0],x[:,1],.06) for x in near[t]]
    return R
def verdict(R):
    o=[]
    for c in('A','T'):
        if c in R:o.append((f'1 {c} U q>=0.66',R[c]['new']['U']['q'],R[c]['new']['U']['q']>=.66));s=R[c]['new']['speed'];o+= [(f'2 {c} FAC2>=0.5',s['FAC2'],s['FAC2']>=.5),(f'2 {c} |FB|<=0.3',s['FB'],abs(s['FB'])<=.3),(f'2 {c} NMSE<=1.5',s['NMSE'],s['NMSE']<=1.5)]
    if 'C' in R:s=R['C']['new']['speed'];o+=[('3 C q>=0.66',s['q'],s['q']>=.66),('3 C FAC2>=0.5',s['FAC2'],s['FAC2']>=.5),('3 C |FB|<=0.3',s['FB'],abs(s['FB'])<=.3)]
    if 'near_new' in R:s=R['near_new'];o+=[('4 near-wall FAC2>=0.5',s['FAC2'],s['FAC2']>=.5),('4 near-wall MAE<=0.10',s['MAE'],s['MAE']<=.10)]
    if 'T' in R:s=R['T']['cp_faces'];o+=[('5 T Cp q>=0.66',s['q'],s['q']>=.66),('5 T Cp MAE<=0.20',s['MAE'],s['MAE']<=.20)]
    return o
if __name__=='__main__':
    a=sys.argv[1:];kw=dict(x.split('=') for x in a if '=' in x)
    if a[0]=='run':run(a[1],'empty' in a,int(kw.get('res',16)),float(kw.get('ext',1)))
    else:
        R=score(a[1] if len(a)>1 else 'ATC',int(kw.get('res',16)));json.dump(R,open(OUT+'/score.json','w'),indent=1,default=float)
        for l in verdict(R):print(*l)
