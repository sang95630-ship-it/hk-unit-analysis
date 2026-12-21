"""HKO daily prevailing wind CSV + PlanD site-wind txt (annual/winter/summer) -> clim.json, merged into env.json.
usage: python3 03_climate.py daily_XXX_PDIR_ALL.csv annual.txt winter.txt summer.txt [y0 y1]
HKO reports 10-degree values; each value covers +-5 deg and is split into 16 sectors by overlap (unbiased)."""
import csv,json,math,sys,re
hk,fa,fw,fs=sys.argv[1:5];Y0,Y1=(int(sys.argv[5]),int(sys.argv[6])) if len(sys.argv)>6 else (1991,2020)
rows=[]
for r in csv.reader(open(hk,encoding='utf-8-sig')):
    if len(r)<5 or not r[0].isdigit():continue
    v,c=r[3].strip(),r[4].strip()
    if c!='C' or not v.isdigit() or int(v)==0 or int(v)>360:continue
    rows.append((int(r[0]),int(r[1]),int(v)%360))
sel=[x for x in rows if Y0<=x[0]<=Y1];P16=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW']
def split(d):
    w=[0.0]*16
    for i in range(16):
        for k in(-360,0,360):a,b=i*22.5-11.25+k,i*22.5+11.25+k;w[i]+=max(0,min(d+5,b)-max(d-5,a))/10
    return w
def hist(ms):
    f=[0.0]*16;n=0
    for y,m,d in sel:
        if m in ms:
            for i,x in enumerate(split(d)):f[i]+=x
            n+=1
    return [round(x/n,3) for x in f]
vm=lambda f:round(math.degrees(math.atan2(sum(f[i]*math.sin(math.radians(i*22.5)) for i in range(16)),sum(f[i]*math.cos(math.radians(i*22.5)) for i in range(16))))%360)
mon=[]
for m in range(1,13):
    f=hist([m]);k=max(range(16),key=lambda i:f[i]);mon.append(dict(m=m,mode=P16[k],deg=k*22.5,share=f[k],f=f,vm=vm(f)))
def pland(fn):
    nums=re.findall(r'Sum\s+([\d.\s]+?)\s+00_to_01',open(fn).read().replace('\n',' '))
    v=[float(x) for x in nums[0].split()][-16:] if nums else None
    if not v or len(v)!=16:raise SystemExit('cannot parse '+fn)
    return v
plan={'annual':pland(fa),'winter':pland(fw),'summer':pland(fs)}
ground={'annual':hist(range(1,13)),'winter':hist([12,1,2]),'summer':hist([6,7,8])}
for k in plan:print(k,'PlanD200 vm',vm(plan[k]),'mode',P16[max(range(16),key=lambda i:plan[k][i])],'| ground vm',vm(ground[k]))
for m in mon:print(m['m'],m['mode'],m['share'])
C=dict(mon=mon,ground=ground,plan=plan,days=len(sel),years=[Y0,Y1])
json.dump(C,open('clim.json','w'),separators=(',',':'))
try:
    E=json.load(open('env.json'));E['clim']=C;json.dump(E,open('env.json','w'),separators=(',',':'),ensure_ascii=False);print('merged into env.json')
except FileNotFoundError:print('env.json not found; run 02_osm.py first then re-run')
