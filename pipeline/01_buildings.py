"""LandsD 3D-BIT00 VRML zips -> blds.json (all, HK1980) and site.json (L1 models within radius, local coords).
usage: python3 01_buildings.py <dir-with-zips> ; needs config.json (CFG env to override)"""
import re,glob,json,sys,os,zipfile,tempfile
from common import cfg
C=cfg();src=sys.argv[1];work=tempfile.mkdtemp()
for z in glob.glob(os.path.join(src,'*.zip')):zipfile.ZipFile(z).extractall(os.path.join(work,os.path.basename(z)[:-4]))
out=[]
for w in glob.glob(os.path.join(work,'**','*.wrl'),recursive=True):
    name=os.path.basename(w)[:-4];s=open(w,errors='ignore').read()
    m=re.search(r'translation\s+([-\d.e]+)\s+([-\d.e]+)\s+([-\d.e]+)',s)
    if not m:continue
    tx,ty,tz=map(float,m.groups());pts=[]
    for blk in re.findall(r'point\s*\[(.*?)\]',s,re.S):
        nums=list(map(float,re.findall(r'[-\d.]+(?:e[-+]?\d+)?',blk)));pts+=[nums[i:i+3] for i in range(0,len(nums)-2,3)]
    if not pts:continue
    ys=[p[1] for p in pts];y0,y1=min(ys),max(ys);ring=[]
    for p in pts:
        if abs(p[1]-y0)<1e-3:
            q=(round(tx+p[0],2),round(-(tz+p[2]),2))
            if q not in ring:ring.append(q)
    out.append(dict(id=name,lod=name[15:17],base=round(ty+y0,2),top=round(ty+y1,2),E=tx,N=-tz,ring=ring))
json.dump(out,open('blds.json','w'))
E0,N0,G,R=C['origin_E'],C['origin_N'],C['ground_mPD'],C['radius']
# Optional (config "tex_height_fix"): some L1 models are older than the textured (2E etc.) models and
# far too low. Where textured top - L1 top > min_gap, use textured top - roof_allow (rooftop structures);
# "override" gives an exact roof mPD per 10-digit id. Absent key = original behaviour.
fx=C.get('tex_height_fix')
if fx:
    tex={}
    for b in out:
        if b['lod']!='01':k=b['id'][1:11];tex[k]=max(tex.get(k,-1e9),b['top'])
    for b in out:
        k=b['id'][1:11]
        if b['lod']!='01':continue
        if k in fx.get('override',{}):b['top']=fx['override'][k];print('height override',k,b['top']);continue
        t=tex.get(k)
        if t and fx['min_gap']<t-b['top']<250 and t-fx['roof_allow']>b['top']:
            print('height fix',k,b['top'],'->',round(t-fx['roof_allow'],2));b['top']=round(t-fx['roof_allow'],2)
site=[dict(r=[[round(e-E0,1),round(-(n-N0),1)] for e,n in b['ring']],b=round(b['base']-G,1),t=round(b['top']-G,1),id=b['id'][1:11])
      for b in out if b['lod']=='01' and len(b['ring'])>=3 and (b['E']-E0)**2+(b['N']-N0)**2<R*R]
json.dump(site,open('site.json','w'),separators=(',',':'))
print('buildings',len(out),'site L1 within',R,'m:',len(site))
me=[b for b in site if b['id']==C['unit'].get('tower_id')]
print('unit tower found' if me else 'WARNING: unit tower_id not found - check config', me[0]['t'] if me else '')
