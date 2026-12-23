"""Independent check of a published unit x wind direction with OpenFOAM v2412 (steady RANS, realizable k-epsilon, wall functions).
usage: case.py make <unit folder> <deg> <background dx, m> <case dir>   then   run.sh <case dir>   then   case.py read <unit folder> <deg> <case dir>
       case.py empty <unit folder> <background dx, m> <case dir>        same inflow and ground without buildings (one cell wide)
Taken from the published 3D LBM case (05_lbm3d.py): site.json solids, log inflow (z0, speed ratio 1 at window height), 27 probe points per window, points inside
buildings left out, ratio = mean speed at the probes / inflow speed at window height. Different on purpose: domain size, grid, turbulence model (see README.md)."""
import sys,os,re,json,math,glob,numpy as np
H0=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,os.path.join(H0,'..'));from common import cfg,ddir
from matplotlib.path import Path
ROOT=os.path.join(H0,'..','..');UREF=5.;KAP=.41;CMU=.09;NP=4;ZCITY=.1
def area(p):x,y=np.array(p).T;return .5*np.sum(x*np.roll(y,-1)-np.roll(x,-1)*y)
def ears(p):
    """triangulate a simple polygon by ear clipping -> (counter-clockwise ring, triangles)"""
    p=[tuple(a) for a in p];p=[a for i,a in enumerate(p) if a!=p[i-1]];p=p if area(p)>0 else p[::-1];ix=list(range(len(p)));o=[];cr=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    while len(ix)>3:
        for i in range(len(ix)):
            a,b,c=ix[i-1],ix[i],ix[(i+1)%len(ix)];A,B,D=p[a],p[b],p[c]
            if cr(A,B,D)>1e-9 and not any(cr(A,B,p[j])>=0 and cr(B,D,p[j])>=0 and cr(D,A,p[j])>=0 for j in ix if p[j] not in(A,B,D)):o.append((A,B,D));ix.pop(i);break
        else:ix.pop(min(range(len(ix)),key=lambda i:abs(cr(p[ix[i-1]],p[ix[i]],p[ix[(i+1)%len(ix)]]))))   # degenerate corner
    return p,o+[tuple(p[j] for j in ix)]
def setup(un,deg):
    C=cfg(f'{ROOT}/{un}/config.json');S=[b for b in json.load(open(f'{ROOT}/{un}/site.json')) if not b.get('v') and b.get('s')!=2 and len(b['r'])>=3]
    w=C['unit']['windows'];c=np.mean([x['probe'] for x in w.values()],0);d=np.array(ddir(deg));n=np.array([-d[1],d[0]]);tr=lambda p:np.stack([(np.asarray(p,float)-c)@d,(np.asarray(p,float)-c)@n],-1)   # x downwind, y left, origin at the windows
    return C,[(tr([[x,-z] for x,z in b['r']]),b['b'],b['t']) for b in S],tr,w
def probes(C,tr,w):return np.array([(*tr((x['probe'][0]+a,x['probe'][1]+b)),C['slice_h']+c) for x in w.values() for a in(-1.5,0,1.5) for b in(-1.5,0,1.5) for c in(-1.5,0,1.5)])
def inside(pr,P):return np.array([any(max(b,0)<=q[2]<=t and Path(pg).contains_point(q[:2]) for pg,b,t in pr) for q in P])
def stl(fn,pr):
    n=0;f=open(fn,'w');f.write('solid buildings\n');tri=lambda *v:f.write('facet normal 0 0 0\nouter loop\n'+''.join('vertex %.4f %.4f %.4f\n'%tuple(q) for q in v)+'endloop\nendfacet\n')
    for pg,b,t in pr:
        if t-max(b,0)<2 or abs(area(pg))<9:continue          # kiosks, plant boxes: smaller than one cell
        z0=-2. if b<3 else b;q,E=ears(pg);n+=1                # a gap of less than 3 m under a block is closed (one cell of the published grid)
        for A,B,D in E:tri((*A,t),(*B,t),(*D,t));tri((*A,z0),(*D,z0),(*B,z0))
        for i in range(len(q)):A,B=q[i],q[(i+1)%len(q)];tri((*A,z0),(*B,z0),(*B,t));tri((*A,z0),(*B,t),(*A,t))
    f.write('endsolid buildings\n');return n
SP=re.compile(r'\b(libs|fields|probeLocations|vertices|blocks|edges|boundary|faces|features|level|levels|inGroups|hex|simpleGrading|table)\(')   # keywords need a space before the bracket
def writer(D):
    [os.makedirs(D+'/'+s,exist_ok=True) for s in('0.orig','constant/triSurface','system')]
    return lambda n,c,t:open(D+'/'+n,'w').write('FoamFile{version 2.0;format ascii;class %s;object %s;}\n'%(c,n.split('/')[-1])+SP.sub(r'\1 (',t))
def common(W,C,P,side,wall):
    H=C['slice_h'];z0=C['lbm3d']['z0'];us=UREF*KAP/math.log((H+z0)/z0);k0=us*us/math.sqrt(CMU);e0=us**3/(KAP*(H+z0));zt=1e3
    abl=f"flowDir (1 0 0);zDir (0 0 1);Uref {UREF};Zref {H};z0 uniform {z0};d uniform 0;kappa {KAP};Cmu {CMU};";sd=f'"({side})"'
    W('system/controlDict','dictionary',"application simpleFoam;startFrom latestTime;startTime 0;stopAt endTime;endTime 1200;deltaT 1;writeControl timeStep;writeInterval 100;purgeWrite 2;writeFormat binary;writePrecision 8;timeFormat general;runTimeModifiable true;\nlibs(atmosphericModels);functions{pr{type probes;libs(sampling);writeControl timeStep;writeInterval 20;fields(U k);interpolationScheme cellPoint;fixedLocations true;probeLocations("+''.join('(%.3f %.3f %.3f)'%tuple(p) for p in P)+");}}")
    W('system/fvSchemes','dictionary',"ddtSchemes{default steadyState;}gradSchemes{default cellLimited Gauss linear 1;}divSchemes{default none;div(phi,U) bounded Gauss linearUpwindV grad(U);div(phi,k) bounded Gauss limitedLinear 1;div(phi,epsilon) bounded Gauss limitedLinear 1;div((nuEff*dev2(T(grad(U))))) Gauss linear;}laplacianSchemes{default Gauss linear limited 0.5;}interpolationSchemes{default linear;}snGradSchemes{default limited 0.5;}wallDist{method meshWave;}")
    W('system/fvSolution','dictionary',"""solvers{p{solver GAMG;smoother GaussSeidel;tolerance 1e-8;relTol .05;}"(U|k|epsilon)"{solver smoothSolver;smoother symGaussSeidel;tolerance 1e-10;relTol .1;}Phi{$p;}}SIMPLE{nNonOrthogonalCorrectors 0;consistent yes;residualControl{p 1e-5;U 1e-6;}}potentialFlow{nNonOrthogonalCorrectors 5;}relaxationFactors{fields{p .7;}equations{U .7;"(k|epsilon)" .5;}}""")
    W('system/decomposeParDict','dictionary',f'numberOfSubdomains {NP};method scotch;');W('constant/transportProperties','dictionary','transportModel Newtonian;nu 1.5e-05;');W('constant/turbulenceProperties','dictionary','simulationType RAS;RAS{RASModel realizableKE;turbulence on;printCoeffs on;}')
    sym=f"{sd}{{type {'empty' if side=='sides' and not wall else 'symmetry'};}}top{{type symmetry;}}";both='"(ground|city%s)"'%('|buildings' if wall else '')
    W('0.orig/U','volVectorField',f"dimensions [0 1 -1 0 0 0 0];internalField uniform ({UREF} 0 0);boundaryField{{#includeEtc \"caseDicts/setConstraintTypes\"\ninlet{{type atmBoundaryLayerInletVelocity;{abl}}}outlet{{type inletOutlet;inletValue uniform (0 0 0);value uniform ({UREF} 0 0);}}{both}{{type noSlip;}}{sym}}}")
    W('0.orig/p','volScalarField',f"dimensions [0 2 -2 0 0 0 0];internalField uniform 0;boundaryField{{#includeEtc \"caseDicts/setConstraintTypes\"\ninlet{{type zeroGradient;}}outlet{{type fixedValue;value uniform 0;}}{both}{{type zeroGradient;}}{sym}}}")
    W('0.orig/k','volScalarField',f"dimensions [0 2 -2 0 0 0 0];internalField uniform {k0:.5g};boundaryField{{#includeEtc \"caseDicts/setConstraintTypes\"\ninlet{{type atmBoundaryLayerInletK;{abl}}}outlet{{type inletOutlet;inletValue uniform {k0:.5g};value uniform {k0:.5g};}}{both}{{type kqRWallFunction;value uniform {k0:.5g};}}{sym}}}")
    W('0.orig/epsilon','volScalarField',f"dimensions [0 2 -3 0 0 0 0];internalField uniform {e0:.5g};boundaryField{{#includeEtc \"caseDicts/setConstraintTypes\"\ninlet{{type atmBoundaryLayerInletEpsilon;{abl}}}outlet{{type inletOutlet;inletValue uniform {e0:.5g};value uniform {e0:.5g};}}{both}{{type epsilonWallFunction;value uniform {e0:.5g};}}{sym}}}")
    W('0.orig/nut','volScalarField',f"dimensions [0 2 -1 0 0 0 0];internalField uniform 0;boundaryField{{#includeEtc \"caseDicts/setConstraintTypes\"\n\"(inlet|outlet)\"{{type calculated;value uniform 0;}}ground{{type atmNutkWallFunction;z0 uniform {z0};value uniform 0;}}city{{type atmNutkWallFunction;z0 uniform {ZCITY if wall else z0};value uniform 0;}}{'buildings{type nutkWallFunction;value uniform 0;}' if wall else ''}{sym}}}")
def block(W,xs,ys,zt,n,side):
    """background grid; the ground is one patch 'ground' (approach roughness) and one patch 'city' (modelled area)"""
    nx,ny=len(xs),len(ys);v=lambda i,j,k:k*nx*ny+j*nx+i;V=''.join(f'({x} {y} {z})' for z in(0,zt) for y in ys for x in xs);B='';F={k:'' for k in('inlet','outlet','ground','city','sides','top')};q=lambda *a:'('+' '.join(map(str,a))+')'
    for j in range(ny-1):
        for i in range(nx-1):
            a,b,c,d=v(i,j,0),v(i+1,j,0),v(i+1,j+1,0),v(i,j+1,0);A,E,G,K=v(i,j,1),v(i+1,j,1),v(i+1,j+1,1),v(i,j+1,1);B+=f"hex({a} {b} {c} {d} {A} {E} {G} {K})({n[0][i]} {n[1][j]} {n[2]})simpleGrading(1 1 1)"
            F['city' if (i==1 and (ny==2 or j==1)) else 'ground']+=q(a,d,c,b);F['top']+=q(A,E,G,K)
            if i==0:F['inlet']+=q(a,A,K,d)
            if i==nx-2:F['outlet']+=q(b,c,G,E)
            if j==0:F['sides']+=q(a,b,E,A)
            if j==ny-2:F['sides']+=q(d,K,G,c)
    ty=dict(inlet='patch',outlet='patch',ground='wall',city='wall',sides=side,top='symmetry');W('system/blockMeshDict','dictionary',f"scale 1;vertices({V});blocks({B});edges();boundary("+''.join(f"{k}{{type {ty[k]};faces({F[k]});}}" for k in F)+");")
def domain(pr,d0):
    """5 x tallest building upwind, sideways and above, 10 x downwind, from the edge of the modelled buildings; all lengths multiples of d0"""
    a=np.concatenate([p[0] for p in pr]);lo,hi=a.min(0),a.max(0);Hm=max(p[2] for p in pr);dn,up=lambda v:math.floor(v/d0)*d0,lambda v:math.ceil(v/d0)*d0
    return lo,hi,Hm,[dn(lo[0]-5*Hm),dn(lo[0]-d0),up(hi[0]+d0),up(hi[0]+10*Hm)],[dn(lo[1]-5*Hm),dn(lo[1]-d0),up(hi[1]+d0),up(hi[1]+5*Hm)],up(6*Hm)
def make(un,deg,d0,D):
    C,pr,tr,w=setup(un,deg);H=C['slice_h'];W=writer(D);nb=stl(D+'/constant/triSurface/buildings.stl',pr);P=probes(C,tr,w);common(W,C,P,'sides',True)
    lo,hi,Hm,xs,ys,zt=domain(pr,d0);n=([round((b-a)/d0) for a,b in zip(xs,xs[1:])],[round((b-a)/d0) for a,b in zip(ys,ys[1:])],round(zt/d0));block(W,xs,ys,zt,n,'symmetry')
    bx=[((lo[0]-100,lo[1]-60,0),(hi[0]+250,hi[1]+60,1.35*Hm),2),((-330,-230,0),(230,230,1.15*Hm),3),((-130,-90,0),(100,90,Hm*.8),4),((-36,-36,H-24),(36,36,H+24),5)]   # fixed boxes, so a finer background refines everything alike
    W('system/surfaceFeatureExtractDict','dictionary','buildings.stl{extractionMethod extractFromSurface;includedAngle 150;writeObj no;}')
    W('system/snappyHexMeshDict','dictionary',"castellatedMesh true;snap true;addLayers false;geometry{buildings.stl{type triSurfaceMesh;name buildings;}"+''.join(f"b{i}{{type searchableBox;min ({a[0]} {a[1]} {a[2]});max ({b[0]} {b[1]} {b[2]});}}" for i,(a,b,_) in enumerate(bx))+"""}
castellatedMeshControls{maxLocalCells 6000000;maxGlobalCells 9000000;minRefinementCells 10;maxLoadUnbalance 0.2;nCellsBetweenLevels 3;features({file "buildings.eMesh";level 0;});refinementSurfaces{buildings{level(3 3);patchInfo{type wall;}}}resolveFeatureAngle 180;refinementRegions{"""+''.join(f"b{i}{{mode inside;levels((1e15 {l}));}}" for i,(_,_,l) in enumerate(bx))+f"""}}locationInMesh ({xs[0]+13.1} 7.3 {zt-11.7});allowFreeStandingZoneFaces true;}}
snapControls{{nSmoothPatch 3;tolerance 2;nSolveIter 30;nRelaxIter 5;nFeatureSnapIter 10;implicitFeatureSnap false;explicitFeatureSnap true;multiRegionFeatureSnap false;}}addLayersControls{{relativeSizes true;layers{{}}expansionRatio 1;finalLayerThickness .3;minThickness .1;}}
meshQualityControls{{maxNonOrtho 65;maxBoundarySkewness 20;maxInternalSkewness 4;maxConcave 80;minVol 1e-13;minTetQuality -1e30;minArea -1;minTwist .02;minDeterminant .001;minFaceWeight .05;minVolRatio .01;minTriangleTwist -1;nSmoothScale 4;errorReduction .75;}}mergeTolerance 1e-6;""")
    fr=np.zeros((400,1400),bool);yy=np.arange(1400)*2-1400.;zz=np.arange(400)*1.
    for pg,b,t in pr:fr[np.ix_((zz>=max(b,0))&(zz<t),(yy>=pg[:,1].min())&(yy<=pg[:,1].max()))]=1
    I=dict(unit=un,deg=deg,d0=d0,window_height=H,buildings=nb,of=len(pr),background=[sum(n[0]),sum(n[1]),n[2]],domain=[xs[0],xs[-1],ys[0],ys[-1],zt],cell_windows=d0/32,cell_tower=d0/16,cell_walls=d0/8,blockage=round(float(fr.sum()*2/((ys[-1]-ys[0])*zt)),4),windows=list(w),solid=inside(pr,P).tolist());json.dump(I,open(D+'/info.json','w'));print({k:v for k,v in I.items() if k!='solid'},'solid points',sum(I['solid']))
def empty(un,d0,D):
    C,pr,tr,w=setup(un,315);lo,hi,Hm,xs,ys,zt=domain(pr,d0);W=writer(D);z=[2,5,10,20,40,C['slice_h'],120,170,300,600];P=np.array([(x,d0/2,a) for x in(xs[0]+d0/2,lo[0],0.) for a in z]);common(W,C,P,'sides',False)
    block(W,xs,[0,d0],zt,([round((b-a)/d0*4) for a,b in zip(xs,xs[1:])],[1],round(zt/6)),'empty');json.dump(dict(empty=True,z=z,H=C['slice_h'],z0=C['lbm3d']['z0']),open(D+'/info.json','w'))
def hist(D,n):   # restarts write a new folder; later folders win where iterations overlap
    q={}
    for f in sorted(glob.glob(D+'/postProcessing/pr/*/U'),key=lambda f:float(f.split('/')[-2])):
        for l in open(f):
            if l[0]!='#':a=[float(x) for x in l.replace('(',' ').replace(')',' ').split()];q[int(a[0])]=np.array(a[1:]).reshape(n,3)
    t=sorted(q);return t,np.array([q[i] for i in t])
def read(D):
    I=json.load(open(D+'/info.json'))
    if I.get('empty'):
        t,U=hist(D,3*len(I['z']));s=np.linalg.norm(U[-1],axis=1).reshape(3,-1)/UREF;ex=[math.log((z+I['z0'])/I['z0'])/math.log((I['H']+I['z0'])/I['z0']) for z in I['z']];o=dict(iterations=t[-1],z=I['z'],target=np.round(ex,3).tolist(),inlet=s[0].round(3).tolist(),city_edge=s[1].round(3).tolist(),windows=s[2].round(3).tolist());print(json.dumps(o));json.dump(o,open(D+'/result.json','w'));return
    w=I['windows'];t,U=hist(D,27*len(w));so=np.array(I['solid']);o={};last=[i for i,a in enumerate(t) if a>t[-1]-400];mid=[i for i,a in enumerate(t) if t[-1]-800<a<=t[-1]-400]
    for i,k in enumerate(w):
        z=[j for j in range(27*i,27*i+27) if not so[j] and (np.abs(U[:,j,0])<1e10).all()];r=np.linalg.norm(U[:,z],axis=2).mean(1)/UREF;a=np.linalg.norm(U[last][:,z],axis=2).mean(0)/UREF;o[k]=dict(ratio=round(float(r[last].mean()),3),min=round(float(r[last].min()),3),max=round(float(r[last].max()),3),previous=round(float(r[mid].mean()),3) if mid else None,points=len(z),point_min=round(float(a.min()),2),point_max=round(float(a.max()),2))
    L=open(D+'/log.simple').read();res={v:float(re.findall(r'Solving for %s, Initial residual = ([-\d.e+]+)'%v,L)[-1]) for v in('p','Ux','k','epsilon')};nc=re.search(r'cells:\s+(\d+)',open(D+'/log.check').read())
    o=dict(deg=I['deg'],d0=I['d0'],cells=int(nc.group(1)),iterations=t[-1],residual=res,windows=o);print(json.dumps(o));json.dump(o,open(D+'/result.json','w'))
if __name__=='__main__':
    a=sys.argv[1:];make(a[1],float(a[2]),float(a[3]),a[4]) if a[0]=='make' else empty(a[1],float(a[2]),a[3]) if a[0]=='empty' else read(a[-1])
