"""OpenStreetMap map.osm -> env.json (roads, rail, green, water, tree rows) in local E/N metres. usage: python3 02_osm.py map.osm"""
import xml.etree.ElementTree as ET,json,sys,collections
from pyproj import Transformer
from common import cfg
C=cfg();T=Transformer.from_crs(4326,2326,always_xy=True);E0,N0=C['origin_E'],C['origin_N'];LIM=C['radius']+80
r=ET.parse(sys.argv[1]).getroot()
nodes={n.get('id'):(float(n.get('lon')),float(n.get('lat'))) for n in r.iter('node')}
ids=list(nodes);e,n=T.transform([nodes[i][0] for i in ids],[nodes[i][1] for i in ids]);XY={i:(round(a-E0,1),round(b-N0,1)) for i,a,b in zip(ids,e,n)}
RW={'motorway':16,'trunk':14,'primary':13,'secondary':10,'tertiary':8,'motorway_link':7,'primary_link':7,'secondary_link':6,'tertiary_link':6,'residential':6,'unclassified':6,'service':4,'pedestrian':5,'footway':2,'cycleway':2.2,'path':1.6,'steps':2}
GREEN={('leisure','park'),('leisure','garden'),('leisure','pitch'),('leisure','playground'),('landuse','grass'),('landuse','greenfield'),('natural','grassland'),('natural','heath'),('natural','wood'),('landuse','farmland')}
out=dict(road=[],rail=[],green=[],water=[],wline=[],trow=[])
for w in r.iter('way'):
    t={x.get('k'):x.get('v') for x in w.iter('tag')};p=[XY[nd.get('ref')] for nd in w.iter('nd') if nd.get('ref') in XY]
    if len(p)<2 or not any(abs(x)<LIM and abs(y)<LIM for x,y in p):continue
    ls=t.get('layer','0');lay=int(ls) if ls.lstrip('-').isdigit() else 0
    br=t.get('bridge') in('yes','viaduct');tun=t.get('tunnel') in('yes','culvert') or lay<0;h=max(0,lay)*6 if br else 0
    if t.get('highway') in RW and not tun:out['road'].append(dict(w=RW[t['highway']],k=t['highway'],h=h,p=p))
    elif t.get('railway') in('rail','light_rail') and not tun:out['rail'].append(dict(k=t['railway'],h=(12 if t['railway']=='rail' and br else h),p=p))
    elif t.get('natural')=='tree_row':out['trow'].append(p)
    elif t.get('natural')=='water' or t.get('landuse')=='waterway':
        if p[0]==p[-1]:out['water'].append(p)
    elif t.get('waterway') in('drain','stream','river','canal') and not tun:out['wline'].append(dict(w=6 if t['waterway']=='drain' else 4,p=p))
    else:
        for kv in GREEN:
            if t.get(kv[0])==kv[1] and p[0]==p[-1]:out['green'].append(dict(k=kv[1],p=p));break
print({k:len(v) for k,v in out.items()},'trees in OSM:',sum(1 for _ in r.iter('node') if any(x.get('v')=='tree' for x in _.iter('tag'))))
json.dump(out,open('env.json','w'),separators=(',',':'),ensure_ascii=False)
