// Check sun.js: recorded hours of the four single-unit tabs must not change, and Hemma Sky must agree with multi.json (made by 08_multi.py, a separate program).
// usage: node pipeline/10_check_sun.mjs [repo-root]   (no packages needed; exit code 1 when something differs)
import fs from 'fs';import path from 'path';import {pathToFileURL} from 'url';
const root=path.resolve(process.argv[2]||'.'),tmp=path.join(fs.mkdtempSync('/tmp/sun_'),'sun.mjs');fs.copyFileSync(path.join(root,'sun.js'),tmp);
const S=await import(pathToFileURL(tmp)),J=f=>JSON.parse(fs.readFileSync(path.join(root,f),'utf8')),bad=[];
// hours on 春分, 夏至, 秋分, 冬至 as first published (2026-12-23). Change only when the geometry or window position of a unit is changed on purpose
// greenfields-2-5f and hop-yick-7g: changed 2026-12-23 because the window height for sunlight was corrected (config.SY: 15.1 -> 18.0 m and 27.6 -> 25.1 m, docs/input-audit.md 2.1 and 2.2); units with SY are compared to 2 decimals
const REF={'yoho-3-29h':{'客廳窗':[1.3,4.9,1.3,0],'大睡房窗':[2.8,5.4,2.9,2.6]},'greenfields-2-5f':{'睡房窗':[0,2.92,0,0],'主人房西窗':[1.5,5.25,1.5,1.83],'客廳窗':[0,2.83,0,0]},'hop-yick-7g':{'飄窗':[3.08,4.0,3.08,2.92],'廚房窗':[3.33,3.83,3.42,3.0]},'kingswood-12-24b':{'客廳窗':[0,1.2,0,0],'主人房窗':[0,0,0,0]}};
let n=0;
for(const [m,t] of [[599.7,'10:00'],[599.2,'09:59'],[330,'05:30']])if(S.hm(m)!==t)bad.push(`time of minute ${m}: ${S.hm(m)}, should be ${t}`);
for(const u of J('units.json').units){const c=J(u.dir+'/unit.json').config,site=J(u.dir+'/site.json');
 if(!c.MULTI){const B=S.blockers(site),V=c.WNV||[[0,1],[-1,0]],N=c.WL||['北窗','西窗'],ref=REF[u.id],dp=c.SY==null?1:2;if(!ref){bad.push(`${u.id}: no recorded hours, add them to REF`);continue;}
  [[c.WN,V[0],N[0]],[c.WW,V[1],N[1]],...(c.SX||[]).map(w=>[w.p,w.v,w.n])].forEach(([p,v,m])=>S.SEASONS.forEach((s,k)=>{const h=S.day(B,S.win(p[0],p[1],c.SY??c.HY,v),s.doy,c.LATLON).h;n++;if(h.toFixed(dp)!==ref[m]?.[k].toFixed(dp))bad.push(`${u.id} ${m} ${s.n}: ${h.toFixed(2)}, recorded ${ref[m]?.[k]}`);}));continue;}
 const M=J(u.dir+'/'+c.MULTI);
 for(const sc of [1,2]){const B=S.blockers(site,sc===2);for(const [k,x] of Object.entries(M.units))for(const f of M.show)for(const [r,w] of Object.entries(x.win)){const W=S.win(w.p[0],w.p[1],M.H[f],w.n);
   S.SEASONS.forEach((s,i)=>{const d=S.day(B,W,s.doy,c.LATLON),e=M.sun[k][f][r][sc][i];n++;if(Math.abs(d.h-e[0])>.006||d.f!==e[1]||d.l!==e[2]||Math.abs(d.pm-e[4])>.006)bad.push(`${u.id} ${k} ${f} ${r} ${sc} ${s.n}: ${[d.h.toFixed(2),d.f,d.l,d.pm.toFixed(2)]}, multi.json ${e}`);});
   const g=S.ahead(B,W,3000),e=M.gap[k][f][r][sc];if((g?g.d.toFixed(1):null)!==(e==null?null:e.toFixed(1)))bad.push(`${u.id} ${k} ${f} ${r} ${sc} distance ahead: ${g&&g.d.toFixed(1)}, multi.json ${e}`);}}}
console.log(bad.length?bad.slice(0,20).join('\n')+`\n${bad.length} of ${n} sets differ`:`sunlight OK (${n} sets)`);process.exit(bad.length?1:0);
