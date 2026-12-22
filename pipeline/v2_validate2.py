"""Second validation of the frozen lbm3d_v2: near-wall wind speed 12 m or more above ground only (criteria: docs/validation.md section 10).
usage: v2_validate2.py prep | info | cal <case> [n] | empty <case> | run <case> [ext=1.0] | half <case> | score
cases: D45 = DIPLOS uniform array, wind 45 deg; D3H = DIPLOS array with one 3h building, 0 deg; LIS = London 1:200 "Increased", wind from 101 deg
env V2=<solver>  OUT=<work dir>  DATA=<dir with diplos.xlsx, london.zip, london_geo.json>.   prep writes pts.json (positions, approach flow) and obs.json (results; only `score` opens it).
Lengths in building widths b (30 m full scale: 70 mm in DIPLOS, 150 mm in London); speeds in units of the approach speed U_H at the typical building height (70 / 73.5 mm)."""
import sys,os,json,math,re,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import v2lib as v
from matplotlib.path import Path
OUT=os.environ.get('OUT','.');DATA=os.environ.get('DATA','.');INF=os.path.join(os.path.dirname(os.path.abspath(__file__)),'v2_inflow2.json')
CASES=('D45','D3H','LIS');MM=dict(D45=70.,D3H=70.,LIS=150.);HREF=dict(D45=70.,D3H=70.,LIS=73.5);ZMIN=.4;DWALL=.6;ZST=.1/30      # 12 m, 0.6 b, street-level roughness 0.1 m as in v2_case
rot=lambda p,a:np.asarray(p,float)@np.array([[math.cos(a),math.sin(a)],[-math.sin(a),math.cos(a)]])
num=lambda x:isinstance(x,(int,float)) and x==x
def match(uv,uw,tol):
    """one record per position: a U-V run paired with the nearest U-W run (each coordinate within tol mm); repeats at the same place are averaged. row: x,y,z,a,b"""
    def merge(R):
        o=[]
        for r in sorted(R,key=lambda r:tuple(r[:3])):
            for g in o:
                if max(abs(a-b) for a,b in zip(g[0][:3],r[:3]))<=1.:g.append(r);break
            else:o.append([r])
        return [np.mean(g,axis=0) for g in o]
    A,B=merge(uv),merge(uw);T=np.array([b[:3] for b in B]);o=[]
    for a in A:
        d=np.abs(T-a[:3]).max(1);j=int(np.lexsort((np.linalg.norm(T-a[:3],axis=1),d>tol))[0])
        if d[j]<=tol:o.append((a[:3].tolist(),B[j][:3].tolist(),float(a[3]),float(a[4]),float(B[j][4])))
    return o
def prep():
    import openpyxl,zipfile,h5py,io
    R=list(openpyxl.load_workbook(DATA+'/diplos.xlsx',read_only=True,data_only=True).worksheets[0].iter_rows(values_only=True))[1:];P,O={},{};H={}
    def bl(uv,uw):      # approach profile per height: z, U, su, sv, sw, -uw (all / Uref)
        z=sorted({round(r[0]/4)*4 for r in uv+uw});o=[]
        for h in z:
            a=[r for r in uv if abs(r[0]-h)<=2.01];b=[r for r in uw if abs(r[0]-h)<=2.01];m=lambda q,j:float(np.median([r[j] for r in q])) if q else None
            u=[r[1] for r in a+b];o.append((h,float(np.median(u)),m(a+b,2),m(a,3),m(b,3),m(b,4)))
        f=lambda j:np.interp(z,[r[0] for r in o if r[j] is not None],[r[j] for r in o if r[j] is not None]);return np.c_[z,f(1),np.sqrt(f(2)),np.sqrt(f(3)),np.sqrt(f(4)),f(5)].tolist()
    for c,cs,deg,yr in(('D45','70x140x70bldgs 14x21row',45,'2014'),('D3H','14x21rows 1x3h Building',0,'2016')):
        uv,uw=[],[]
        for r in R:
            if r[1] is None or not str(r[1]).endswith(cs) or r[8]!=deg or not str(r[2]).startswith(yr) or not all(map(num,r[13:16])):continue
            if 'UV' in r[2] and num(r[22]) and num(r[23]):uv.append([*map(float,r[13:16]),float(r[22]),float(r[23])])
            if 'UW' in r[2] and num(r[22]) and num(r[24]):uw.append([*map(float,r[13:16]),float(r[22]),float(r[24])])
        o=match(uv,uw,3.);P[c]=[(a,b) for a,b,*_ in o];O[c]=[q[2:] for q in o];q=[r for r in R if r[3]=='Upstream BL' and str(r[2]).startswith(yr)]
        H[c]=bl([(r[15],r[22],r[25],r[26]) for r in q if 'UV' in r[2]],[(r[15],r[22],r[25],r[27],r[29]) for r in q if 'UW' in r[2]])
    Z=zipfile.ZipFile(DATA+'/london.zip');uv,uw,a,b=[],[],[],[]
    for n in Z.namelist():
        m=re.search(r'Increased_SE_(UV|UW)_([^_]+)_X(-?\d+)_Y(-?\d+)_Z(\d+)\S*\.nc$',n);q=re.search(r'Tall_N_(UV|UW)_BL\d_X-?\d+_Y-?\d+_Z(\d+)\S*\.nc$',n)
        if not(m or q):continue
        f=h5py.File(io.BytesIO(Z.read(n)),'r');i=f['meta_info'];g=lambda k:float(np.ravel(i[k][()])[0]);ur=float(np.nanmean(f['velocity/U_ref'][()]))
        if g('QF_time')>1 or g('QF_rate')>2 or g('QF_spike')>2:continue
        if m:(uv if m[1]=='UV' else uw).append([*map(float,m.groups()[2:5]),g('U')/ur,g(m[1][1])/ur])
        elif q[1]=='UV':
            if int(q[2])>=90:a.append((float(q[2]),g('U')/ur,g('U2')/ur**2,g('V2')/ur**2))      # U of the U-V runs below 90 mm is inconsistent between the three lateral positions
        else:b.append((float(q[2]),g('U')/ur,g('U2')/ur**2,g('W2')/ur**2,abs(g('UW'))/ur**2))
    o=match(uv,uw,5.);P['LIS']=[(p,q) for p,q,*_ in o];O['LIS']=[q[2:] for q in o];H['LIS']=bl(a,b)
    json.dump(dict(P=P,bl=H),open(DATA+'/pts.json','w'));json.dump(O,open(DATA+'/obs.json','w'));print({c:len(P[c]) for c in P})
def blocks(tower):
    q=[];sq=np.array([(-.5,-1),(.5,-1),(.5,1),(-.5,1)],float)
    for i in range(-10,11):
        for j in range(-7,7):q.append((sq+[2*i,3*j+1.5],0,3. if tower and (i,j)==(0,-1) else 1.))
    return q
def case(c):
    J=json.load(open(DATA+'/pts.json'));s=MM[c];B=np.array(J['bl'][c]);UH=float(np.interp(HREF[c],B[:,0],B[:,1]));t=B.copy();t[:,0]/=s;t[:,1:5]/=UH;t[:,5]/=UH**2
    low=(B[:,0]>=40)&(B[:,0]<=150);ust=float(np.sqrt(t[(B[:,0]>=30)&(B[:,0]<=120),5].mean()));z0=float(np.exp(np.mean(np.log(t[low,0])-.4*t[low,1]/ust)));A=np.array([p for p,_ in J['P'][c]])/s;W=np.array([q for _,q in J['P'][c]])/s
    if c=='D45':     # wind from (-x,+y): turn the model by +45 deg so that it blows along +x; blocks outside the 3.5 m wide tunnel or in the outlet zone are left out
        a=math.pi/4;turn=lambda p:np.c_[rot(p[:,:2],a),p[:,2]];pr=[(rot(p,a),b,h) for p,b,h in blocks(False)];pr=[p for p in pr if np.abs(p[0][:,1]).max()<=25 and p[0][:,0].max()<=18];A,W=turn(A),turn(W)
        bx=[dict(lo=(-36,-25),hi=(24,25,21.4)),dict(lo=(-30.5,-12),hi=(13,12,2.5)),dict(lo=(-1.5,-7),hi=(12.5,7,1.75))];K=dict(L=.4/.07,uref=.055,Re=5400,spin=5800,avg=14600,edge=-28.5)
    elif c=='D3H':
        pr=blocks(True);bx=[dict(lo=(-28,-25),hi=(28,25,21.4)),dict(lo=(-21.5,-9),hi=(19,9,4.5)),dict(lo=(-2,-4.5),hi=(17,2,3.5))];K=dict(L=.4/.07,uref=.055,Re=5100,spin=5800,avg=14600,edge=-20.)
    else:
        pr=[(np.array(g['p'])/30,0,g['H']/30) for g in json.load(open(DATA+'/london_geo.json'))];pr=[p for p in pr if np.abs(p[0][:,1]).max()<=11.7]
        bx=[dict(lo=(-22,-11.75),hi=(22,11.75,10)),dict(lo=(-14,-11),hi=(10.5,11,5.5)),dict(lo=(-12.75,-2.5),hi=(8.75,4.5,1.75))];K=dict(L=.44/.15,uref=.05,Re=12200,spin=4800,avg=16000,edge=-11.5)
    return dict(K,tab=t[:,:5],UH=UH,ust=ust,z0=z0,delta=1000./s,prisms=pr,A=A,W=W,boxes=bx,H=HREF[c]/s)
def walls(K,P):      # horizontal distance to the nearest wall whose roof is at or above the point, and "inside" flag
    d=np.full(len(P),99.);ins=np.zeros(len(P),bool)
    for pg,b,t in K['prisms']:
        w=P[:,2]<=t+1e-6
        if not w.any():continue
        A=np.asarray(pg,float);D=np.roll(A,-1,0)-A;q=P[w,None,:2]-A[None];s=np.clip((q*D).sum(2)/np.maximum((D*D).sum(1),1e-12),0,1);d[w]=np.minimum(d[w],np.linalg.norm(q-s[...,None]*D,axis=2).min(1));ins[w]|=Path(A).contains_points(P[w,:2])
    return d,ins
def chosen(K):
    a,i=walls(K,K['A']);b,j=walls(K,K['W']);z=np.minimum(K['A'][:,2],K['W'][:,2]);assert not (i|j).any();return (z>=ZMIN-1e-6)&(np.maximum(a,b)<=DWALL+1e-6),z>=ZMIN-1e-6
CAL=lambda:json.load(open(INF)) if os.path.exists(INF) else {}
def profile(K,cal=None):
    t=K['tab'];c=cal or {}
    def f(z):
        U=np.interp(z,t[:,0],t[:,1]) if z>=t[0,0] else t[0,1]*max(math.log((z+K['z0'])/K['z0'])/math.log((t[0,0]+K['z0'])/K['z0']),.1)
        s=c.get('sig',1.);return (U*(np.interp(z,c['z'],c['U']) if 'U' in c else 1.),)+tuple(s*np.interp(z,t[:,0],t[:,j]) for j in(2,3,4))
    return f
zz=lambda K:[z for z in(.1,.25,.5,.75,1,1.25,1.5,2,2.5,3,4,6,9,13) if z<=min(K['tab'][-1,0],K['boxes'][0]['hi'][2]*.7)]
ESPIN=2500
def run(c,empty=False,ext=1.,tag=''):
    K=case(c);bx=K['boxes'];D=f'{OUT}/{c}{"e" if empty else ""}{tag}';cal=CAL().get(c)
    if empty:      # approach flow only: same inlet, grids and heights, no buildings; ends 9 b behind the windward edge of the model, where the tunnel's approach flow was measured
        e=K['edge'];bx=[dict(lo=(bx[0]['lo'][0],-6),hi=(e+9,6,bx[0]['hi'][2])),dict(lo=(bx[1]['lo'][0],-4),hi=(e+2.5,4,bx[1]['hi'][2]))]
    G=v.Grid(.25,bx);spin=ESPIN if empty else K['spin']
    if empty:P=np.array([(e+x,y,z) for z in zz(K) for x in(-1,0,1) for y in(-3,-2,-1,0,1,2,3)],float);steps=int(ESPIN+K['avg']);pr=[]
    else:P=np.r_[K['A'],K['W']];steps=int(K['spin']+K['avg']*ext);pr=K['prisms']
    I=v.run(D,G,pr,profile(K,cal),K['uref'],1.,1./K['Re'],P,steps,spin,Lturb=K['L'],z0=K['z0'] if empty else [K['z0'],ZST,ZST],zadv=K['H'],ust=K['ust'],delta=K['delta'],exe=os.environ.get('V2','./lbm3d_v2'));print(c,'empty' if empty else '',{k:I[k] for k in('ok','cells','blockage','wall','steps')},flush=True)
    assert I['ok'];return I
def empty_check(c,tag='',show=True):
    K=case(c);z=zz(K);I,a=v.series(f'{OUT}/{c}e{tag}',len(z)*21);m=a[math.ceil(ESPIN/(I['every']*I['chunk'])):].mean(0).reshape(len(z),21,8);p=profile(K);o=[]
    for h,q in zip(z,m):
        t=p(h);k=.5*(q[:,5:8].sum(1)-(q[:,:3]**2).sum(1)).mean();kt=.5*(t[1]**2+t[2]**2+t[3]**2);o.append((h,q[:,0].mean(),t[0],k,kt))
        if show:print('  %s z %.2f b (%3.0f m)  U %.3f target %.3f (%+.1f%%)   k %.4f target %.4f (ratio %.2f)'%(c,h,30*h,o[-1][1],t[0],100*(o[-1][1]/t[0]-1),k,kt,k/kt))
    return np.array(o)
def cal(c,n=2,start=0):
    """fixed-point correction of the inflow from the empty domain only: U factor per height and one turbulence factor; ends with a check run"""
    for i in range(start,n+1):
        if not(start and i==start):run(c,True,tag=str(i))      # start > 0: continue from the stored pass
        print(c,'pass',i);o=empty_check(c,str(i))
        m=(o[:,0]>=.4)&(o[:,0]<=3);dU=np.abs(o[m,1]/o[m,2]-1).max();rk=(o[m,3]/o[m,4]).mean();print(c,'pass %d: worst U error %.1f%%, k ratio %.2f'%(i,100*dU,rk),flush=True)
        if i==n or (dU<=.025 and abs(rk-1)<=.10):break      # good enough: stop early
        C=CAL();old=C.get(c,{'z':[float(x) for x in o[:,0]],'U':[1.]*len(o),'sig':1.})
        import fcntl
        with open(OUT+'/lock','w') as L:
            fcntl.flock(L,fcntl.LOCK_EX);C=CAL();C[c]=dict(z=old['z'],U=[round(float(x),3) for x in np.array(old['U'])*np.clip(o[:,2]/o[:,1],.8,1.25)],sig=round(float(old['sig']*np.sqrt(np.clip((o[m,4]/o[m,3]).mean(),.6,1.6))),3));json.dump(C,open(INF,'w'),indent=1)
def predict(c):
    K=case(c);n=len(K['A']);I,a=v.series(f'{OUT}/{c}',2*n);a=a[math.ceil(K['spin']/(I['every']*I['chunk'])):];h=len(a)//2;S=lambda q:np.sqrt(q[:n,0]**2+q[:n,1]**2+q[n:,2]**2);return K,S(a.mean(0)[:,:3]),S(a[:h].mean(0)[:,:3]),S(a[h:2*h].mean(0)[:,:3]),I
def half(c):
    K,s,a,b,I=predict(c);w,_=chosen(K);print(c,'half difference / U_H: mean %.4f max %.3f (limit 0.05)   relative to the mean speed %.3f   steps %d'%(np.abs(a-b)[w].mean(),np.abs(a-b)[w].max(),np.abs(a-b)[w].mean()/s[w].mean(),I['steps']),'near',round(min(I['near']),2));return float(np.abs(a-b)[w].mean())
def stats(P,O,W=.06):
    e=np.abs(P-O);x=P/np.maximum(O,1e-9);return dict(n=len(O),q=float(((e<=.25*O)|(e<=W)).mean()),FAC2=float((((x>=.5)&(x<=2))|((O<=W)&(P<=W))).mean()),FB=float(2*(O.mean()-P.mean())/(O.mean()+P.mean())),MAE=float(e.mean()),mean_obs=float(O.mean()),mean_calc=float(P.mean()))
def ok(s):return s['q']>=.66 and s['FAC2']>=.5 and abs(s['FB'])<=.3 and s['MAE']<=.10
def score():
    J=json.load(open(DATA+'/obs.json'));R={};S={}
    for c in CASES:
        K,s,a,b,I=predict(c);o=np.array(J[c]);O=np.sqrt((o**2).sum(1))/K['UH'];w,g=chosen(K);z=30*K['A'][:,2];r=stats(s[w],O[w]);r.update(half=float(np.abs(a-b)[w].mean()));r['pass']=bool(ok(r) and r['half']<.05)
        r['info_z_12_20m']=stats(s[w&(z<20)],O[w&(z<20)]) if (w&(z<20)).sum()>4 else None;r['info_z_over_20m']=stats(s[w&(z>=20)],O[w&(z>=20)]) if (w&(z>=20)).sum()>4 else None;r['info_all_over_12m']=stats(s[g],O[g]);R[c]=r;S[c]=np.c_[K['A'][w]*30,O[w],s[w]].round(4).tolist()
        print(c,'PASS' if r['pass'] else 'FAIL',json.dumps({k:(round(x,3) if isinstance(x,float) else x) for k,x in r.items()}))
    json.dump(dict(stats=R,points=S),open(OUT+'/score2.json','w'));print('ALL PASS' if all(R[c]['pass'] for c in CASES) else 'NOT PASSED')
def info():
    tot=0
    for c in CASES:
        K=case(c);G=v.Grid(.25,K['boxes']);w,g=chosen(K);m=[v.voxels(l,K['prisms']) for l in G.L];z=np.minimum(K['A'][w][:,2],K['W'][w][:,2])*30;t=G.cost()*(K['spin']+K['avg'])/55e6/60;tot+=t;P=np.r_[K['A'],K['W']][np.r_[g,g]]
        print(c,'3-component positions',len(g),'>=12 m',g.sum(),'near wall',w.sum(),'(>=20 m: %d)'%(z>=20).sum(),'z',z.min().round(1),z.max().round(1),'extent',P.min(0).round(2),P.max(0).round(2),'\n   buildings',len(K['prisms']),'UH/Uref %.3f ust %.3f z0 %.4f b'%(K['UH'],K['ust'],K['z0']),'cells M',[round(x/1e6,2) for x in G.cells()],'updates/step %.1fM'%(G.cost()/1e6),'min %.0f'%t,'blockage %.3f'%m[0].any(axis=2).mean(),'worst stencil weight',round(min(r[3] for r in v.stencil(G,m,np.r_[K['A'],K['W']][np.r_[w,w]])),2),'finest level',{r[0] for r in v.stencil(G,m,np.r_[K['A'],K['W']][np.r_[w,w]])})
    print('total min',round(tot))
if __name__=='__main__':
    a=sys.argv[1:];kw=dict(x.split('=') for x in a if '=' in x)
    if a[0]=='run':run(a[1],ext=float(kw.get('ext',1)))
    elif a[0]=='empty':run(a[1],True);empty_check(a[1])
    elif a[0]=='cal':cal(a[1],int(kw.get('n',2)),int(kw.get('start',0)))
    elif a[0]=='half':half(a[1])
    else:{'prep':prep,'info':info,'score':score}[a[0]]()
