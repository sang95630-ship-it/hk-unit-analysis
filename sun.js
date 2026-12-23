// Direct sunlight on a window. The only copy of this calculation: used by viewer.html, sun-compare.html, the YOHO report and pipeline/10_check_sun.mjs.
// No libraries. Axes as in site.json: x = east, y = up, z = south (metres). Clear sky, no terrain, no balconies, ledges or air-conditioner hoods.
const R=Math.PI/180;
export const SEASONS=[{n:'春分',doy:79},{n:'夏至',doy:172},{n:'秋分',doy:266},{n:'冬至',doy:356}];
// about the 21st of each month; March, June, September and December are the four days above, so the month map and the season figures always agree
export const MONTHS=[21,52,79,111,141,172,202,233,266,294,325,356];
export const T0=330,T1=1200,STEP=5;   // 05:30 to 20:00, every 5 minutes
export const hm=m=>{m=Math.round(m);return String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0');};   // whole minutes first, else 599.7 reads 09:60

// NOAA solar position, Hong Kong time; v = unit vector towards the sun
export function sunPos(doy,min,[lat,lon]){const g=2*Math.PI/365*(doy-1+(min/60-12)/24);
 const eq=229.18*(0.000075+0.001868*Math.cos(g)-0.032077*Math.sin(g)-0.014615*Math.cos(2*g)-0.040849*Math.sin(2*g));
 const de=0.006918-0.399912*Math.cos(g)+0.070257*Math.sin(g)-0.006758*Math.cos(2*g)+0.000907*Math.sin(2*g)-0.002697*Math.cos(3*g)+0.00148*Math.sin(3*g);
 const ha=((min+eq+4*lon-480)/4-180)*R,la=lat*R,cz=Math.sin(la)*Math.sin(de)+Math.cos(la)*Math.cos(de)*Math.cos(ha);
 const alt=Math.asin(Math.max(-1,Math.min(1,cz))),az=Math.atan2(Math.sin(ha),Math.cos(ha)*Math.sin(la)-Math.tan(de)*Math.cos(la))+Math.PI;
 return {alt,az,v:[Math.sin(az)*Math.cos(alt),Math.sin(alt),-Math.cos(az)*Math.cos(alt)]};}

// buildings that can block the sun (over 4 m tall; b.v = deck or canopy left out; b.s 2 = future building, only with future = true)
export function blockers(site,future=false){const out=[];
 for(const b of site){const lo=Math.max(0,b.b);if(b.r.length<3||b.t-b.b<1||b.t-lo<=4||b.v||(b.s===2&&!future))continue;
  const n=b.r.length;let a=0,cx=0,cz=0,rad=0;for(let i=0;i<n;i++){const p=b.r[i],q=b.r[(i+1)%n];a+=p[0]*q[1]-q[0]*p[1];cx+=p[0]/n;cz+=p[1]/n;}
  for(const p of b.r)rad=Math.max(rad,Math.hypot(p[0]-cx,p[1]-cz));out.push({id:b.id,lo,hi:b.t,r:b.r,s:Math.sign(a),cx,cz,rad});}
 return out;}
const inside=(r,x,z)=>{let c=false;for(let i=0,j=r.length-1;i<r.length;j=i++){const [a,b]=r[i],[e,f]=r[j];if((b>z)!==(f>z)&&x<(e-a)*(z-b)/(f-b)+a)c=!c;}return c;};
// nearest building that a ray from p along d enters: {d: distance along the ray, id} or null
export function hit(B,p,d,far=3000){const h=Math.hypot(d[0],d[2]),ux=d[0]/h,uz=d[2]/h,k=d[1]/h;let best=null,bt=far*h;
 for(const b of B){const ox=b.cx-p[0],oz=b.cz-p[2],al=ox*ux+oz*uz;if(Math.abs(ox*uz-oz*ux)>b.rad+1e-6||al<-b.rad||al-b.rad>bt)continue;
  if(k>0&&p[1]<b.lo){const t=(b.lo-p[1])/k;if(t<bt&&inside(b.r,p[0]+ux*t,p[2]+uz*t)){bt=t;best=b;continue;}}
  const n=b.r.length;for(let i=0;i<n;i++){const a=b.r[i],c=b.r[(i+1)%n],ex=c[0]-a[0],ez=c[1]-a[1],D=ux*ez-uz*ex;if(D*b.s>=0)continue;   // only walls facing the ray
   const ax=a[0]-p[0],az=a[1]-p[2],t=(ax*ez-az*ex)/D,s=(ax*uz-az*ux)/D;if(t<=0||t>=bt||s<0||s>1)continue;
   const y=p[1]+k*t;if(y>=b.lo&&y<=b.hi){bt=t;best=b;}}}
 return best&&{d:bt/h,id:best.id};}

// window = {p:[x,y,z] sample point 0.6 m outside the wall, n:[x,z] outward unit normal}; from east/north coordinates:
export const win=(e,n,h,[a,b])=>{const k=Math.hypot(a,b),ne=a/k,nn=b/k;return {p:[e+ne*.6,h,-(n+nn*.6)],n:[ne,-nn]};};
// lit = sun above 1 degree, more than about 12 degrees off the window plane, and no building in between
export const lit=(B,w,s)=>s.alt>R&&s.v[0]*w.n[0]+s.v[2]*w.n[1]>.2&&!hit(B,w.p,s.v);
// one day: h = hours, f/l = first and last lit minute, pm = hours from 14:00, pf = first lit minute from noon, by = minutes per clock hour
export function day(B,w,doy,ll){let n=0,f=null,l=null,pm=0,pf=null;const by=Array(24).fill(0);
 for(let m=T0;m<=T1;m+=STEP)if(lit(B,w,sunPos(doy,m,ll))){n++;if(f===null)f=m;l=m;if(m>=840)pm++;if(m>=720&&pf===null)pf=m;by[Math.floor(m/60)]+=STEP;}
 return {h:n*STEP/60,f,l,pm:pm*STEP/60,pf,by};}
// level distance straight ahead of the window to the first building at the same height; null = none within far
export function ahead(B,w,far=480){const h=hit(B,w.p,[w.n[0],0,w.n[1]],far);return h&&{d:h.d+.6,id:h.id};}

// ---- month map: 12 rows (months) x 15 columns (05:00 to 20:00), shade = minutes of direct sun in that hour, last column = hours per day. Styles (.mm, .mml, .mmr) are in the page
export const monthMap=(B,w,ll)=>MONTHS.map(d=>day(B,w,d,ll));
const H0=5,HN=15,shade=n=>n?`style="--p:${30+Math.round(n/60*70)}%"`:'';
export const monthGrid=(name,rows)=>`<div class="mm"><b>${name}</b>${Array.from({length:HN-4},(_,i)=>`<i>${(i+H0+4)%3?'':i+H0+4}</i>`).join('')}<i class="r">小時</i>`
 +rows.map((r,m)=>`<i>${m+1}月</i>`+Array.from({length:HN},(_,i)=>`<u data-t="${name} ${m+1}月 ${i+H0}–${i+H0+1}時：${r.by[i+H0]?`直射 ${r.by[i+H0]} 分鐘`:'沒有直射'}" ${shade(r.by[i+H0])}></u>`).join('')+`<i class="r">${r.h.toFixed(1)}</i>`).join('')+'</div>';
export const monthLegend=`<p class="mml">0<u></u><u style="--p:30%"></u><u style="--p:65%"></u><u style="--p:100%"></u>60 分鐘<span class="mmr" aria-live="polite">按一格看該小時</span></p>`;
export function monthTips(el){const f=e=>{const u=e.target.closest('u[data-t]');if(!u)return;el.querySelector('.on')?.classList.remove('on');u.classList.add('on');el.querySelector('.mmr').textContent=u.dataset.t;};el.onpointerover=f;el.onclick=f;}
