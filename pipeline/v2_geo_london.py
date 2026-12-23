"""Digitise the London (Southwark, 1:200) wind-tunnel model for v2_validate2.py. The polygon file is NOT committed (the plan has no stated licence).
usage: v2_geo_london.py <numbered plan B-000.png> <paper fig. 1 png> <paper fig. 2 png> <out.json>
plan = image B in readme.pdf of Zenodo 2563700; figures = Hertwig et al. 2019 (doi 10.1007/s10546-019-00450-7), full size.
Outlines come from the plan; roof heights from the 4 m colour classes of the figures (class centre, i.e. +-2 m); presence and raised roofs from fig. 2(g) (Increased, SE).
Output polygons are full-scale metres in the tunnel frame of the south-east orientation (wind from 101 deg): x downwind, y to the left, origin St George's Circus."""
import cv2,numpy as np,json,sys,math
S,OX,OY=.51600,49.8,-3.5            # plan px -> fig. 1a px (overlap maximised, score 0.847); replaced by reg.npy if given
C1=(375.5,273.8,248.5);CG=(224.5,1406.,211.5)      # turntable circles (centre, radius in px) in fig. 1a and fig. 2g; radius = 348 m
CL1=[((42,54,138),2),((84,108,180),6),((132,150,186),10),((168,168,168),14),((192,156,132),18),((192,120,96),22),((174,78,60),26),((144,0,30),30),((0,0,0),99),((250,250,250),0)]
CL2=[((80,105,180),6),((122,145,190),10),((158,167,176),14),((186,163,146),18),((192,128,102),22),((178,80,62),26),((144,0,28),30),((0,0,0),99),((255,255,255),0)]
near=lambda c,T:min(T,key=lambda t:sum((x-y)**2 for x,y in zip(t[0],c)))[1]
def main(plan,f1,f2,out,reg=None):
    s,a,b=np.load(reg) if reg else (S,OX,OY);B=cv2.imread(plan);A=cv2.imread(f1)[...,::-1].astype(float);G=cv2.imread(f2)[...,::-1].astype(float);M=348/C1[2]
    n,lab,st,cen=cv2.connectedComponentsWithStats(1-(B.max(axis=2)<110).astype(np.uint8),connectivity=4);W=np.float32([[s,0,a],[0,s,b]]);O=[];d=np.array([math.sin(math.radians(281)),math.cos(math.radians(281))]);l=np.array([-d[1],d[0]])
    for i in range(1,n):
        if not 25<=st[i,4]<=60000:continue
        m=(lab==i);w=cv2.warpAffine(m.astype(np.float32),W,(700,545));k=A[:545,:700][w>.98] if (w>.98).sum()>5 else A[:545,:700][w>.6];H1=near(np.median(k,axis=0),CL1) if len(k) else 0
        c,_=cv2.findContours(cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8)),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE);p=cv2.approxPolyDP(max(c,key=cv2.contourArea),1.2,True)[:,0,:].astype(float)
        f=np.c_[s*p[:,0]+a,s*p[:,1]+b];q=(f-[C1[0],C1[1]])/C1[2]*CG[2]+[CG[0],CG[1]];g=np.zeros(G.shape[:2],np.uint8);cv2.fillPoly(g,[np.round(q*16).astype(np.int32)],1,shift=4);e=cv2.erode(g,np.ones((3,3),np.uint8));Hg=near(np.median(G[e>0] if e.sum()>4 else G[g>0],axis=0),CL2)
        EN=np.c_[(f[:,0]-C1[0])*M,-(f[:,1]-C1[1])*M]
        if not Hg and not (H1 and i==20):continue      # not placed in this configuration (id 20: colour hidden by a label in fig. 2g)
        H=H1
        if Hg in(30,99) and H1 not in(30,99):H=30. if Hg==30 else 34.      # raised blocks
        elif not H1:H=Hg
        if H==99:cx=EN[:,0].mean();H=134.3 if cx>280 else 81. if abs(cx)<60 else 36.9      # published heights of T134, T81 and building 94
        O.append(dict(id=int(i),H=float(H),p=np.round(np.c_[EN@d,EN@l],2).tolist()))
    json.dump(O,open(out,'w'));H=np.array([o['H'] for o in O]);print(len(O),'buildings, height classes',{h:int((H==h).sum()) for h in sorted(set(H))})
if __name__=='__main__':main(*sys.argv[1:])
