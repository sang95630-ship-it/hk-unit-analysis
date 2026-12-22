"""Independent check of one real case with OpenFOAM (steady RANS, realizable k-epsilon, simpleFoam) - same geometry, inflow profile and probe points as v2_case.py.
usage: v2_openfoam.py make <unit folder> <deg> <case dir>   then   bash <case dir>/run.sh   then   v2_openfoam.py read <unit folder> <deg> <case dir>
Mesh: blockMesh background + snappyHexMesh (castellated + snapped), refined towards the unit; log-law inlet of Richards & Hoxey (z0 = 1 m)."""
import sys,os,re,json,math,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import v2_case as K
from matplotlib.path import Path
def area(p):x,y=np.array(p).T;return .5*np.sum(x*np.roll(y,-1)-np.roll(x,-1)*y)
def ears(p):   # ear clipping for simple polygons
    p=[tuple(a) for a in p];p=[a for i,a in enumerate(p) if a!=p[i-1]];p=p if area(p)>0 else p[::-1];ix=list(range(len(p)));o=[];g=0
    cr=lambda a,b,c:(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    while len(ix)>3 and g<5000:
        g+=1;ok=False
        for i in range(len(ix)):
            a,b,c=ix[i-1],ix[i],ix[(i+1)%len(ix)];A,B,D=p[a],p[b],p[c]
            if cr(A,B,D)<=1e-9:continue
            if any(cr(A,B,p[j])>=0 and cr(B,D,p[j])>=0 and cr(D,A,p[j])>=0 for j in ix if j not in(a,b,c) and p[j] not in(A,B,D)):continue
            o.append((A,B,D));ix.pop(i);ok=True;break
        if not ok:   # drop a degenerate corner
            j=min(range(len(ix)),key=lambda i:abs(cr(p[ix[i-1]],p[ix[i]],p[ix[(i+1)%len(ix)]])));ix.pop(j)
    if len(ix)==3:o.append(tuple(p[j] for j in ix))
    return p,o
def stl(fn,pr,H0=-2.):
    n=0
    with open(fn,'w') as f:
        f.write('solid buildings\n')
        def tri(a,b,c):
            f.write('facet normal 0 0 0\nouter loop\n'+''.join('vertex %.4f %.4f %.4f\n'%tuple(v) for v in(a,b,c))+'endloop\nendfacet\n')
        for pg,b,t in pr:
            if t-max(b,0)<2 or abs(area(pg))<9:continue
            q,E=ears(pg);z0=H0 if b<=1 else b;n+=1
            for A,B,C in E:tri((*A,t),(*B,t),(*C,t));tri((*A,z0),(*C,z0),(*B,z0))
            for i in range(len(q)):A,B=q[i],q[(i+1)%len(q)];tri((*A,z0),(*B,z0),(*B,t));tri((*A,z0),(*B,t),(*A,t))
        f.write('endsolid buildings\n')
    return n
SP=re.compile(r'\b(libs|fields|probeLocations|vertices|blocks|edges|boundary|faces|features|level|levels|inGroups|hex|simpleGrading|table)\(')   # keywords need a space before the bracket
HD='FoamFile{version 2.0;format ascii;class %s;object %s;}\n'
def make(un,deg,D):
    C,G,pr,tr,Hm,w=K.setup(un,deg,1.5);H=C['slice_h'];f,us=K.prof(H);[os.makedirs(D+'/'+s,exist_ok=True) for s in('0','constant/triSurface','system')];nb=stl(D+'/constant/triSurface/buildings.stl',pr)
    W=lambda n,c,t:open(D+'/'+n,'w').write(HD%(c,n.split('/')[-1])+SP.sub(r'\1 (',t))
    allp=np.concatenate([p[0] for p in pr]);lo,hi=allp.min(0),allp.max(0);d0=48.;x0,x1=lo[0]-5*Hm,hi[0]+10*Hm;y=max(-lo[1],hi[1])+5*Hm;nx,ny,nz=int((x1-x0)/d0),int(2*y/d0),int(6.6*Hm/d0);x1=x0+nx*d0;y=ny*d0/2;zt=nz*d0
    f1,m1=K.SET[un]['fine'],K.SET[un]['mid']
    W('system/blockMeshDict','dictionary',f"""scale 1;vertices(({x0} {-y} 0)({x1} {-y} 0)({x1} {y} 0)({x0} {y} 0)({x0} {-y} {zt})({x1} {-y} {zt})({x1} {y} {zt})({x0} {y} {zt}));
blocks(hex(0 1 2 3 4 5 6 7)({nx} {ny} {nz})simpleGrading(1 1 1));edges();
boundary(inlet{{type patch;faces((0 4 7 3));}}outlet{{type patch;faces((1 2 6 5));}}ground{{type wall;faces((0 3 2 1));}}sides{{type symmetry;faces((0 1 5 4)(3 7 6 2));}}top{{type symmetry;faces((4 5 6 7));}});""")
    bx=[((lo[0]-250,lo[1]-100,0),(hi[0]+300,hi[1]+100,330),2),((-420,-330,0),(330,330,230),3),((-m1[0]*.8,-m1[1]*.8,0),(m1[0]*.8,m1[1]*.8,m1[2]*.9),4),((-f1[0]*.6,-f1[1]*.6,max(H-25,0)),(f1[0]*.6,f1[1]*.6,H+25),5)]
    W('system/snappyHexMeshDict','dictionary',"""castellatedMesh true;snap true;addLayers false;geometry{buildings.stl{type triSurfaceMesh;name buildings;}"""+''.join(f"b{i}{{type searchableBox;min ({a[0]} {a[1]} {a[2]});max ({b[0]} {b[1]} {b[2]});}}" for i,(a,b,_) in enumerate(bx))+"""}
castellatedMeshControls{maxLocalCells 6000000;maxGlobalCells 9000000;minRefinementCells 20;maxLoadUnbalance 0.2;nCellsBetweenLevels 3;features();refinementSurfaces{buildings{level(3 3);patchInfo{type wall;}}}resolveFeatureAngle 180;refinementRegions{"""+''.join(f"b{i}{{mode inside;levels((1e15 {l}));}}" for i,(_,_,l) in enumerate(bx))+f"""}}locationInMesh ({x0+13.1} {7.3} {zt-11.7});allowFreeStandingZoneFaces true;}}
snapControls{{nSmoothPatch 3;tolerance 2;nSolveIter 30;nRelaxIter 5;nFeatureSnapIter 10;implicitFeatureSnap true;explicitFeatureSnap false;}}addLayersControls{{relativeSizes true;layers{{}}expansionRatio 1;finalLayerThickness .3;minThickness .1;}}
meshQualityControls{{maxNonOrtho 65;maxBoundarySkewness 20;maxInternalSkewness 4;maxConcave 80;minVol 1e-13;minTetQuality -1e30;minArea -1;minTwist .02;minDeterminant .001;minFaceWeight .05;minVolRatio .01;minTriangleTwist -1;nSmoothScale 4;errorReduction .75;}}mergeTolerance 1e-6;""")
    P=K.points(C,tr,w,1.5);P.append((G.L[1]['x0'][0]+60,0.,300.));json.dump(P,open(D+'/points.json','w'));Ur=5.
    W('system/controlDict','dictionary',"""application simpleFoam;startFrom latestTime;startTime 0;stopAt endTime;endTime 1500;deltaT 1;writeControl timeStep;writeInterval 500;purgeWrite 2;writeFormat binary;writePrecision 8;timeFormat general;runTimeModifiable true;
functions{pr{type probes;libs(sampling);writeControl timeStep;writeInterval 50;fields(U p k);interpolationScheme cellPoint;fixedLocations true;probeLocations("""+''.join('(%.3f %.3f %.3f)'%tuple(p) for p in P)+""");}}""")
    W('system/fvSchemes','dictionary',"""ddtSchemes{default steadyState;}gradSchemes{default cellLimited Gauss linear 1;}divSchemes{default none;div(phi,U) bounded Gauss linearUpwindV grad(U);div(phi,k) bounded Gauss linearUpwind grad(k);div(phi,epsilon) bounded Gauss linearUpwind grad(epsilon);div((nuEff*dev2(T(grad(U))))) Gauss linear;}laplacianSchemes{default Gauss linear limited 0.5;}interpolationSchemes{default linear;}snGradSchemes{default limited 0.5;}wallDist{method meshWave;}""")
    W('system/fvSolution','dictionary',"""solvers{p{solver GAMG;smoother GaussSeidel;tolerance 1e-7;relTol .05;}"(U|k|epsilon)"{solver smoothSolver;smoother symGaussSeidel;tolerance 1e-9;relTol .1;}Phi{$p;}}SIMPLE{nNonOrthogonalCorrectors 0;consistent yes;residualControl{p 1e-5;U 1e-6;}}potentialFlow{nNonOrthogonalCorrectors 5;}relaxationFactors{fields{p .7;}equations{U .7;"(k|epsilon)" .5;}}""")
    W('system/decomposeParDict','dictionary','numberOfSubdomains 4;method scotch;')
    W('constant/transportProperties','dictionary','transportModel Newtonian;nu 1.5e-05;');W('constant/turbulenceProperties','dictionary','simulationType RAS;RAS{RASModel realizableKE;turbulence on;printCoeffs on;}')
    abl=f"flowDir (1 0 0);zDir (0 0 1);Uref {Ur};Zref {H};z0 uniform {K.Z0};zGround uniform 0;";k0=(us*Ur)**2/.3
    W('0/U','volVectorField',f"dimensions [0 1 -1 0 0 0 0];internalField uniform ({Ur} 0 0);boundaryField{{inlet{{type atmBoundaryLayerInletVelocity;{abl}}}outlet{{type inletOutlet;inletValue uniform (0 0 0);value uniform ({Ur} 0 0);}}ground{{type noSlip;}}buildings{{type noSlip;}}sides{{type symmetry;}}top{{type symmetry;}}}}")
    W('0/p','volScalarField',"dimensions [0 2 -2 0 0 0 0];internalField uniform 0;boundaryField{inlet{type zeroGradient;}outlet{type fixedValue;value uniform 0;}ground{type zeroGradient;}buildings{type zeroGradient;}sides{type symmetry;}top{type symmetry;}}")
    W('0/k','volScalarField',f"dimensions [0 2 -2 0 0 0 0];internalField uniform {k0:.4g};boundaryField{{inlet{{type atmBoundaryLayerInletK;{abl}}}outlet{{type inletOutlet;inletValue uniform {k0:.4g};value uniform {k0:.4g};}}ground{{type kqRWallFunction;value uniform {k0:.4g};}}buildings{{type kqRWallFunction;value uniform {k0:.4g};}}sides{{type symmetry;}}top{{type symmetry;}}}}")
    e0=(us*Ur)**3/(.4*H)
    W('0/epsilon','volScalarField',f"dimensions [0 2 -3 0 0 0 0];internalField uniform {e0:.4g};boundaryField{{inlet{{type atmBoundaryLayerInletEpsilon;{abl}}}outlet{{type inletOutlet;inletValue uniform {e0:.4g};value uniform {e0:.4g};}}ground{{type epsilonWallFunction;value uniform {e0:.4g};}}buildings{{type epsilonWallFunction;value uniform {e0:.4g};}}sides{{type symmetry;}}top{{type symmetry;}}}}")
    W('0/nut','volScalarField',f"dimensions [0 2 -1 0 0 0 0];internalField uniform 0;boundaryField{{inlet{{type calculated;value uniform 0;}}outlet{{type calculated;value uniform 0;}}ground{{type atmNutkWallFunction;z0 uniform {K.Z0*.1};value uniform 0;}}buildings{{type nutkWallFunction;value uniform 0;}}sides{{type symmetry;}}top{{type symmetry;}}}}")
    open(D+'/run.sh','w').write("""#!/bin/bash
cd "$(dirname "$0")"; source /usr/lib/openfoam/openfoam2412/etc/bashrc; export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1; set -e; M="mpirun -np 4"
blockMesh > log.block; decomposePar -force > log.dec; $M snappyHexMesh -overwrite -parallel > log.snappy; $M checkMesh -parallel > log.check || true
$M potentialFoam -parallel > log.pot || true; $M simpleFoam -parallel > log.simple; tail -3 log.simple
""");print('buildings',nb,'background',nx,ny,nz,'domain',round(x0),round(x1),round(y),zt)
def read(un,deg,D):
    import glob;C,G,pr,tr,Hm,w=K.setup(un,deg,1.5);Ur=5.;P=json.load(open(D+'/points.json'));q=sorted(glob.glob(D+'/postProcessing/pr/*/U'))[-1];L=[l for l in open(q) if not l.startswith('#')];nP=len(P)
    U=[np.array([float(x) for x in l.replace('(',' ').replace(')',' ').split()[1:]]).reshape(nP,3) for l in L];p=[np.array([float(x) for x in l.split()[1:]]) for l in open(q[:-1]+'p') if not l.startswith('#')];so=K.solids(G,pr,P);o={}
    for i,k in enumerate(w):
        z=[j for j in range(27*i,27*i+27) if not so[j] and abs(U[-1][j,0])<1e10];r=lambda u:float(np.linalg.norm(u[z],axis=1).mean()/Ur);j=[t for t in range(27*len(w)+3*i,27*len(w)+3*i+3) if abs(p[-1][t])<1e10][0]
        o[k]=dict(ratio=round(np.mean([r(u) for u in U[-6:]]),3),last=[round(r(u),3) for u in U[-6:]],cp=round(float((p[-1][j]-p[-1][-1])/(.5*Ur**2)),3),pts=len(z))
    print(json.dumps(o));json.dump(o,open(D+'/score.json','w'))
if __name__=='__main__':(make if sys.argv[1]=='make' else read)(sys.argv[2],float(sys.argv[3]),sys.argv[4])
