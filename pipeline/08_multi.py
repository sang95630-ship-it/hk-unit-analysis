"""Many units in one tab: collect wind ratios (w3d_*.json "mp", wind.json "mp"), direct-sun hours and distance straight ahead -> multi.json
usage: python3 08_multi.py [deg_of_convergence_run]        (run in the work folder after 04 and 05)
config "multi": floors {name: window height}, units {id:{window:{p,n,az}}}, show [floor names on the page], names {id: extra fields}, latlon,
 balcony {depth,up,window}: slab above that window, underside `up` metres above the window sample point (second sun figure only).
Sun rule equals viewer.html: normal dot > 0.2, altitude > 1 deg, 5-minute steps 05:30-20:00, NOAA position, clear sky, no terrain."""
import json,math,sys,glob,re,os,numpy as np
from common import cfg
C=cfg();S=json.load(open('site.json'));M=C['multi'];U=M['units'];F={f:M['floors'][f] for f in M['show']};LAT,LON=M['latlon'];BAL=M.get('balcony')
SEAS=[('春分',79),('夏至',172),('秋分',266),('冬至',356)]
def segs(s2):
    o=[]
    for b in S:
        if (b.get('s')==2 and not s2) or b.get('v') or b['t']-max(0,b['b'])<=4:continue
        r=[(p[0],-p[1]) for p in b['r']]
        for a,c in zip(r,r[1:]+r[:1]):o.append((*a,*c,max(0,b['b']),b['t']))
    return np.array(o)
SG={1:segs(False)}
if any(b.get('s')==2 for b in S):SG[2]=segs(True)
def sun(doy,m):
    g=2*math.pi/365*(doy-1+(m/60-12)/24)
    eq=229.18*(0.000075+0.001868*math.cos(g)-0.032077*math.sin(g)-0.014615*math.cos(2*g)-0.040849*math.sin(2*g))
    de=0.006918-0.399912*math.cos(g)+0.070257*math.sin(g)-0.006758*math.cos(2*g)+0.000907*math.sin(2*g)-0.002697*math.cos(3*g)+0.00148*math.sin(3*g)
    ha=math.radians((m+eq+4*LON-480)/4-180);la=math.radians(LAT);cz=math.sin(la)*math.sin(de)+math.cos(la)*math.cos(de)*math.cos(ha)
    return math.asin(max(-1,min(1,cz))),math.atan2(math.sin(ha),math.cos(ha)*math.sin(la)-math.tan(de)*math.cos(la))+math.pi
SP={d:[(m,*sun(d,m)) for m in range(330,1201,5)] for _,d in SEAS}
def hits(sg,o,d):                                   # distance along a horizontal ray to every wall (inf = no crossing)
    a=sg[:,:2]-o;e=sg[:,2:4]-sg[:,:2];D=d[0]*e[:,1]-d[1]*e[:,0]
    with np.errstate(all='ignore'):t=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/D;s=(a[:,0]*d[1]-a[:,1]*d[0])/D
    return np.where((t>1e-3)&(s>=0)&(s<=1),t,np.inf)
def sunwin(p,n,sg,slabwin):
    """per floor, per season: [hours, first, last, hours with balcony slab, hours from 14:00]"""
    out={f:[] for f in F}
    for _,doy in SEAS:
        acc={f:([],[]) for f in F}
        for m,alt,az in SP[doy]:
            d=np.array([math.sin(az),math.cos(az)]);cn=float(d@n)
            if alt<=math.radians(1) or cn*math.cos(alt)<=.2:continue
            t=hits(sg,p,d);ok=np.isfinite(t);h=t[ok]*math.tan(alt);lo,hi=sg[ok,4],sg[ok,5]
            slab=slabwin and (BAL['depth']-.6)*math.tan(alt)/cn>BAL['up']
            for f,H in F.items():
                if not((H+h>=lo)&(H+h<=hi)).any():
                    acc[f][0].append(m)
                    if not slab:acc[f][1].append(m)
        for f in F:a,b=acc[f];out[f].append([round(len(a)/12,2),a[0] if a else None,a[-1] if a else None,round(len(b)/12,2),round(sum(m>=840 for m in a)/12,2)])
    return out
SUN={};GAP={}
for u,ws in U.items():
    SUN[u]={f:{} for f in F};GAP[u]={f:{} for f in F}
    for k,w in ws.items():
        n=np.array(w['n'],float);n/=np.hypot(*n);p=np.array(w['p'])+.6*n
        for sc,sg in SG.items():
            r=sunwin(p,n,sg,bool(BAL) and k==BAL['window']);t=hits(sg,p,n)
            for f,H in F.items():
                SUN[u][f].setdefault(k,{})[sc]=r[f];ok=np.isfinite(t)&(H>=sg[:,4])&(H<=sg[:,5]);GAP[u][f].setdefault(k,{})[sc]=round(float(t[ok].min())+.6,1) if ok.any() else None
W3={};conv={}
for fn in sorted(glob.glob('w3d_*.json')):
    m=re.fullmatch(r'w3d_(\d+(?:s2)?)(?:_([\d.]+m))?\.json',os.path.basename(fn));mp=json.load(open(fn)).get('mp')
    if not m or not mp:continue
    (conv if m[2] else W3)[m[1]+('|'+m[2] if m[2] else '')]=mp
W2={str(int(c['deg'])):c['mp'] for c in json.load(open('wind.json'))['cases'] if 'mp' in c} if os.path.exists('wind.json') else {}
units={u:dict(**M.get('names',{}).get(u,{}),win={k:dict(p=w['p'],n=w['n'],az=w['az']) for k,w in ws.items()}) for u,ws in U.items()}
json.dump(dict(show=M['show'],H=M['floors'],units=units,w3=W3,w2=W2,conv=conv,sun=SUN,gap=GAP,seas=[s for s,_ in SEAS]),open('multi.json','w'),separators=(',',':'),ensure_ascii=False)
print('multi.json: units',len(units),'3D cases',list(W3),'2D cases',list(W2),'convergence',list(conv))
