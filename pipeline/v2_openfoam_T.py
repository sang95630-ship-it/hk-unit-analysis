"""Wind-tunnel case T (3x3 cubes, centre 3H) with OpenFOAM steady RANS - an independent method on the same points as v2_validate.py.
usage: v2_openfoam_T.py make <case dir> [levels=4]   then   bash <case dir>/run.sh   then   v2_openfoam_T.py read <case dir>
Half domain (symmetry plane y = 0), lengths in H = 1 (scaled by viscosity), H/16 cells near the buildings, realizable k-epsilon, wall functions."""
import sys,os,re,json,glob,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import v2_validate as q
SP=re.compile(r'\b(libs|fields|probeLocations|vertices|blocks|edges|boundary|faces|features|level|levels|inGroups|hex|simpleGrading|table)\(')   # keywords need a space before the bracket
HD='FoamFile{version 2.0;format ascii;class %s;object %s;}\n'
def make(D,lev=4):
    K=q.case('T');[os.makedirs(D+'/'+s,exist_ok=True) for s in('0','constant','system')];W=lambda n,c,t:open(D+'/'+n,'w').write(HD%(c,n.split('/')[-1])+SP.sub(r'\1 (',t))
    x0,x1,y1,zt=-18,34,18,18;W('system/blockMeshDict','dictionary',f"""scale 1;vertices(({x0} 0 0)({x1} 0 0)({x1} {y1} 0)({x0} {y1} 0)({x0} 0 {zt})({x1} 0 {zt})({x1} {y1} {zt})({x0} {y1} {zt}));
blocks(hex(0 1 2 3 4 5 6 7)({x1-x0} {y1} {zt})simpleGrading(1 1 1));edges();
boundary(inlet{{type patch;faces((0 4 7 3));}}outlet{{type patch;faces((1 2 6 5));}}ground{{type wall;faces((0 3 2 1));}}mid{{type symmetryPlane;faces((0 1 5 4));}}side{{type symmetryPlane;faces((3 7 6 2));}}top{{type symmetryPlane;faces((4 5 6 7));}});""")
    B=[((-9,0,0),(16,8,8),1),((-6,0,0),(10,5,6),2),((-4,0,0),(6,3.5,4.5),3),((-3,0,0),(4,2.9,1.5),4),((-1.2,0,0),(2.5,1.2,3.6),4)]+([((-1.7,0,0),(1.7,1.6,.3),5),((-.8,0,0),(.8,.8,3.3),5)] if lev>4 else [])
    cub=[(p[0],b,t) for p,b,t in K['prisms'] if max(a[1] for a in p)>0];cub=[(min(x for x,_ in p),max(min(y for _,y in p),-1),max(x for x,_ in p),max(y for _,y in p),t) for p,b,t in [(p,b,t) for p,b,t in K['prisms'] if max(y for _,y in p)>0]]
    W('system/snappyHexMeshDict','dictionary',"castellatedMesh true;snap false;addLayers false;geometry{"+''.join(f"c{i}{{type searchableBox;min ({a} {b} -1);max ({c} {d} {t});}}" for i,(a,b,c,d,t) in enumerate(cub))+''.join(f"r{i}{{type searchableBox;min ({a[0]} {a[1]-1} -1);max ({b[0]} {b[1]} {b[2]});}}" for i,(a,b,_) in enumerate(B))+"""}
castellatedMeshControls{maxLocalCells 4000000;maxGlobalCells 6000000;minRefinementCells 0;nCellsBetweenLevels 3;features();refinementSurfaces{"""+''.join(f"c{i}{{level(3 3);patchInfo{{type wall;inGroups(cubes);}}}}" for i in range(len(cub)))+"}resolveFeatureAngle 180;refinementRegions{"+''.join(f"r{i}{{mode inside;levels((1e15 {l}));}}" for i,(_,_,l) in enumerate(B))+"""}locationInMesh (-10.03 5.03 9.03);allowFreeStandingZoneFaces true;}
snapControls{nSmoothPatch 3;tolerance 2;nSolveIter 30;nRelaxIter 5;}addLayersControls{relativeSizes true;layers{}expansionRatio 1;finalLayerThickness .3;minThickness .1;}
meshQualityControls{maxNonOrtho 65;maxBoundarySkewness 20;maxInternalSkewness 4;maxConcave 80;minVol 1e-13;minTetQuality -1e30;minArea -1;minTwist .02;minDeterminant .001;minFaceWeight .05;minVolRatio .01;minTriangleTwist -1;nSmoothScale 4;errorReduction .75;}mergeTolerance 1e-6;""")
    P=np.r_[q.points(K,1/16)];P=P.copy();P[:,1]=np.maximum(P[:,1],1e-3);np.save(D+'/points.npy',P)
    f=q.profile(K);t=K['tab'];zz=np.r_[.03,.06,.1,t[:,0],18.];U=[f(z)[0] for z in zz];k=[.5*sum(s*s for s in f(z)[1:]) for z in zz];g=np.maximum(np.gradient(U,zz),2e-3);e=[max(.3*a*b,1e-5) for a,b in zip(k,g)]
    tb=lambda v:'('+''.join(f'({z:.4g} {a})' for z,a in zip(zz,v))+')';prof=lambda v:f"type fixedProfile;profile table {tb(v)};direction (0 0 1);origin 0;"
    W('system/controlDict','dictionary',"application simpleFoam;startFrom latestTime;startTime 0;stopAt endTime;endTime 2500;deltaT 1;writeControl timeStep;writeInterval 500;purgeWrite 1;writeFormat binary;writePrecision 8;timeFormat general;runTimeModifiable true;functions{pr{type probes;libs(sampling);writeControl timeStep;writeInterval 50;fields(U p k);interpolationScheme cellPoint;fixedLocations true;probeLocations("+''.join('(%.4f %.4f %.4f)'%tuple(p) for p in P)+");}}")
    W('system/fvSchemes','dictionary',"ddtSchemes{default steadyState;}gradSchemes{default Gauss linear;}divSchemes{default none;div(phi,U) bounded Gauss linearUpwind grad(U);div(phi,k) bounded Gauss limitedLinear 1;div(phi,epsilon) bounded Gauss limitedLinear 1;div((nuEff*dev2(T(grad(U))))) Gauss linear;}laplacianSchemes{default Gauss linear corrected;}interpolationSchemes{default linear;}snGradSchemes{default corrected;}wallDist{method meshWave;}")
    W('system/fvSolution','dictionary',"""solvers{p{solver GAMG;smoother GaussSeidel;tolerance 1e-8;relTol .05;}"(U|k|epsilon)"{solver smoothSolver;smoother symGaussSeidel;tolerance 1e-10;relTol .1;}Phi{$p;}}SIMPLE{nNonOrthogonalCorrectors 0;consistent yes;residualControl{p 1e-5;U 1e-6;}}potentialFlow{nNonOrthogonalCorrectors 3;}relaxationFactors{fields{p .8;}equations{U .7;"(k|epsilon)" .6;}}""")
    W('system/decomposeParDict','dictionary','numberOfSubdomains 4;method scotch;');W('constant/transportProperties','dictionary',f"transportModel Newtonian;nu {1/K['Re']:.6g};");W('constant/turbulenceProperties','dictionary','simulationType RAS;RAS{RASModel realizableKE;turbulence on;printCoeffs on;}')
    sym='"(mid|side|top)"{type symmetryPlane;}'
    W('0/U','volVectorField',f"dimensions [0 1 -1 0 0 0 0];internalField uniform (1 0 0);boundaryField{{inlet{{{prof([f'({a:.4f} 0 0)' for a in U])}}}outlet{{type inletOutlet;inletValue uniform (0 0 0);value uniform (1 0 0);}}ground{{type noSlip;}}cubes{{type noSlip;}}{sym}}}")
    W('0/p','volScalarField',f"dimensions [0 2 -2 0 0 0 0];internalField uniform 0;boundaryField{{inlet{{type zeroGradient;}}outlet{{type fixedValue;value uniform 0;}}ground{{type zeroGradient;}}cubes{{type zeroGradient;}}{sym}}}")
    for n,v,d,wf in(('k',k,'[0 2 -2 0 0 0 0]','kqRWallFunction'),('epsilon',e,'[0 2 -3 0 0 0 0]','epsilonWallFunction')):
        i=f"uniform {v[6]:.4g}";W('0/'+n,'volScalarField',f"dimensions {d};internalField {i};boundaryField{{inlet{{{prof(['%.5g'%a for a in v])}}}outlet{{type inletOutlet;inletValue {i};value {i};}}ground{{type {wf};value {i};}}cubes{{type {wf};value {i};}}{sym}}}")
    W('0/nut','volScalarField',f"dimensions [0 2 -1 0 0 0 0];internalField uniform 0;boundaryField{{\"(inlet|outlet)\"{{type calculated;value uniform 0;}}ground{{type nutkWallFunction;value uniform 0;}}cubes{{type nutkWallFunction;value uniform 0;}}{sym}}}")
    open(D+'/run.sh','w').write("""#!/bin/bash
cd "$(dirname "$0")"; source /usr/lib/openfoam/openfoam2412/etc/bashrc; export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1; set -e; M="mpirun -np 4"
rm -rf processor* postProcessing; blockMesh > log.block; snappyHexMesh -overwrite > log.snappy; checkMesh > log.check || true; decomposePar -force > log.dec
$M potentialFoam -parallel > log.pot || true; $M simpleFoam -parallel > log.simple; tail -3 log.simple
""")
def read(D):
    K=q.case('T');n=len(np.load(D+'/points.npy'));f=lambda v:[np.array([float(x) for x in l.replace('(',' ').replace(')',' ').split()[1:]]).reshape(n,-1) for l in open(sorted(glob.glob(D+'/postProcessing/pr/*/'+v))[-1]) if not l.startswith('#')]
    U,p=f('U'),f('p');A=np.mean(U[-6:],0);c=np.mean(p[-6:],0)[:,0];N=len(K['P']);cp=(c[N:-1]-c[-1])/.5;ob=np.array([x[3] for x in K['cp']]);fc=np.array([x[0]!='roof' for x in K['cp']]);sp=np.linalg.norm(A[:N],axis=1);so=np.linalg.norm(K['O'],axis=1);w=q.nearwall(K)
    print('iterations',50*len(U),'change over last 300 %.4f'%np.abs(np.linalg.norm(U[-1]-U[-7],axis=1)).mean());r=dict(U=q.stats(A[:N,0],K['O'][:,0],.06),speed=q.stats(sp,so,.06),near=q.stats(sp[w],so[w],.06),cp_faces=q.stats(cp[fc],ob[fc],.1),cp_roof=q.stats(cp[~fc],ob[~fc],.1));h=np.arange(N)>=95;m=h&(abs(K['P'][:,0])<=.5);r['passage']=dict(meas=round(float(K['O'][m,0].mean()),3),calc=round(float(A[:N][m,0].mean()),3));lw=np.array([x[0]=='leeward' for x in K['cp']]);r['cp_leeward']=dict(meas=round(float(ob[lw].mean()),3),calc=round(float(cp[lw].mean()),3))
    [print(k,v) for k,v in r.items()];json.dump(r,open(D+'/score.json','w'))
if __name__=='__main__':(make(sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 4) if sys.argv[1]=='make' else read(sys.argv[2]))
