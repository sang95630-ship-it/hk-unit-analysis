"""usage: extend.py <work dir> [more iterations, default 800] [limit %, default 5]
Marks every case whose window ratio still moved by more than the limit (mean of the last 400 iterations against the 400 before) for more iterations; run run_all.sh again afterwards.
Looks only at how steady a case is, never at the value of the ratio."""
import sys,os,re,json,glob
W=sys.argv[1];more=int((sys.argv+[800]*2)[2]);lim=float(sys.argv[3]) if len(sys.argv)>3 else 5.
for f in sorted(glob.glob(W+'/*_*/result.json')):
    D=os.path.dirname(f);R=json.load(open(f));d={k:round(100*abs(w['ratio']-w['previous'])/w['ratio'],1) for k,w in R['windows'].items()};go=max(d.values())>lim;print(os.path.basename(D),R['iterations'],'change %',d,'-> extend' if go else 'steady')
    if go:
        p=D+'/system/controlDict';s=re.sub(r'\bendTime \d+',f"endTime {R['iterations']+more}",open(p).read());open(p,'w').write(s)
        if os.path.exists(D+'/.done'):os.remove(D+'/.done')
