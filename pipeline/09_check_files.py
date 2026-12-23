"""Check that every file the pages refer to exists, and that floor-price lists are complete. Standard library only.
usage: python3 pipeline/09_check_files.py [repo-root]   (exit code 1 when something is wrong)"""
import json,os,re,sys
root=sys.argv[1] if len(sys.argv)>1 else '.';bad=[]
def need(base,rel,why):
    if not os.path.isfile(os.path.join(root,base,rel)):bad.append(f'{base}: missing {rel} ({why})');return False
    return True
def load(base,rel,why):
    if not need(base,rel,why):return None
    try:return json.load(open(os.path.join(root,base,rel),encoding='utf-8'))
    except ValueError as e:bad.append(f'{base}/{rel}: not valid JSON ({e})')
units=(load('','units.json','tab list') or {}).get('units',[])
if not units:bad.append('units.json: no units')
for p in('viewer.html','sun.js',*re.findall(r"page:'([^']+)'",open(os.path.join(root,'index.html'),encoding='utf-8').read())):need('',p,'site page')
if len({u['id'] for u in units})!=len(units):bad.append('units.json: duplicate id')
for u in units:
    d=u['dir'];U=load(d,'unit.json','tab '+u['id'])
    for f in('site.json','wind.json','env.json'):load(d,f,'loaded by viewer.html')
    for t in(load(d,'w3d.json','list of 3D cases') or {}).get('tags',[]):need(d,f'w3d_{t}.json','tag in w3d.json')
    if not U:continue
    C=U['config'];M=load(d,C['MULTI'],'config.MULTI') if C.get('MULTI') else None;F=load(d,C['FLATS'],'config.FLATS') if C.get('FLATS') else None
    for l in U.get('links') or []:
        if need(d,l['href'],'links'):   # files that a linked page fetches itself
            here=os.path.dirname(l['href'])
            for f in re.findall(r"(?:fetch|import)\('(?!three)([^':]+)'\)",open(os.path.join(root,d,l['href']),encoding='utf-8').read()):need(d,os.path.normpath(os.path.join(here,f)),'fetched by '+l['href'])
    if F:
        a,z=F['meta']['floors'];n=z-a+1
        if M and set(F['units'])!=set(M['units']):bad.append(f"{d}/{C['FLATS']}: units differ from {C['MULTI']}")
        for k,x in F['units'].items():
            need(d,x['plan'],f'plan of {k}')
            for f in('price','psf'):
                if len(x[f])!=n:bad.append(f"{d}/{C['FLATS']}: {k}.{f} has {len(x[f])} values for {n} floors")
print('\n'.join(bad) if bad else f'files OK ({len(units)} tabs)');sys.exit(bool(bad))
