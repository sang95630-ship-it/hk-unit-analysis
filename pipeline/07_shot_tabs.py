"""Headless check of the tabbed site (root index.html + viewer.html + units.json).
For every tab: desktop 1600x900 and phone 390x844 screenshots, page errors, text-overflow checks, and no wind-ratio figures in the opening screen, window notes or labels in any of the 7 cases.
Opens the month map in every tab, the sun comparison page, and every linked report (also with three.js blocked: a message must appear and the text must stay).
Also clicks through all tabs in one page to confirm switching keeps a single frame.
Uses one single-unit and one multi-unit tab like a visitor (laptop 1366x650 and phone): text size, keyboard shortcuts, wind buttons in the sunlight mode, sources panel, finger swipes; and follows the chapter links of the reports.
usage: python3 07_shot_tabs.py <repo-root> <out-prefix> [id,id|switch|sun|report|use]   (exit code 1 when a problem is found)
Needs Playwright for Python and three.js: npm i --no-save three@0.160.0 in the repo root or the current folder, or THREE_DIR=<path of the three package>.
The optional third argument limits the run to some tabs, or to the tab-switching test, the comparison page, the reports or the visitor test. JOBS=<n> pages run side by side (default 3).
Set CHROME=<path> to choose the browser; falls back to Playwright's bundled Chromium."""
import asyncio,subprocess,time,sys,shutil,os,json,re,tempfile,socket
from playwright.async_api import async_playwright
root,pre=sys.argv[1],sys.argv[2];only=sys.argv[3].split(',') if len(sys.argv)>3 else None
three=next((p for p in(os.environ.get('THREE_DIR'),root+'/node_modules/three','node_modules/three') if p and os.path.isfile(p+'/build/three.module.js')),None)
if not three:sys.exit('three.js not found: run "npm i --no-save three@0.160.0" in the repo root, or set THREE_DIR')
tmp=tempfile.mkdtemp(prefix='shot_tabs_');site=tmp+'/site'
with socket.socket() as so:so.bind(('',0));PORT=so.getsockname()[1]
shutil.copytree(root,site,ignore=shutil.ignore_patterns('.git','.shots','node_modules'));shutil.copytree(three,site+'/three')
units=json.load(open(site+'/units.json',encoding='utf-8'))['units'];have=json.load(open(three+'/package.json'))['version']
reports=[f"{u['dir']}/{l['href']}" for u in units for l in json.load(open(f"{site}/{u['dir']}/unit.json",encoding='utf-8')).get('links') or [] if l['href'].endswith('.html')]
for f in ['viewer.html',*reports]:   # three.js from the local copy, same version
    p=site+'/'+f;s=open(p,encoding='utf-8').read();want=set(re.findall(r'npm/three@([\d.]+)/',s))
    if want!={have}:sys.exit(f'{f} uses three.js {want}, but {three} is {have}')
    open(p,'w',encoding='utf-8').write(re.sub(r'https://cdn\.jsdelivr\.net/npm/three@[\d.]+/','/three/',s))
srv=subprocess.Popen([sys.executable,'-m','http.server',str(PORT),'-d',site],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
READY='''()=>{const q=s=>document.querySelector(s);return !!q('#wnote')&&q('#wnote').textContent.trim()!==''&&q('#h2').textContent.trim()!==''&&(!q('#sunS')||!!q('#sunS').dataset.ok);}'''
# month map: 12 rows for every window, June and December totals equal the hours in the opening screen (single-unit tabs), and it fits in the side panel
MONTH='''()=>{const q=s=>document.querySelector(s),out=[],G=[...document.querySelectorAll('.mm')],tot=g=>[...g.querySelectorAll('i.r')].slice(1).map(e=>e.textContent);if(G.length<2||G.some(g=>tot(g).length!==12||g.querySelectorAll('u').length!==180||/undefined|NaN/.test(g.innerHTML)))out.push('month map incomplete');
 const f=q('.fig').textContent.match(/([\\d.]+)／([\\d.]+) 時/);if(!f||!G.some(g=>tot(g)[5]===f[1]&&tot(g)[11]===f[2]))out.push('month map and opening screen disagree: '+(f&&f[0]));
 const a=q('#dcap').getBoundingClientRect(),s=q('#side').getBoundingClientRect();if(document.body.classList.contains('desk')&&a.bottom>s.bottom+4)out.push('month map too tall');if(G.some(g=>g.scrollWidth>g.clientWidth+1)||document.documentElement.scrollWidth>innerWidth+1)out.push('month map too wide');return out;}'''
CHECK='''()=>{const r=e=>e&&e.getBoundingClientRect(),q=s=>document.querySelector(s),out=[];
 if(document.body.classList.contains('desk')){const n=r(q('#notes')),s=r(q('#src'));if(n&&s&&n.bottom>s.top+1)out.push(`notes overlap source line by ${Math.round(n.bottom-s.top)}px`);
  const side=r(q('#side')),w=r(q('#wnote'));if(side&&w&&w.bottom>side.bottom+40)out.push('side note overflows');}
 else if(document.documentElement.scrollWidth>innerWidth+1)out.push('page wider than the phone screen');
 for(const e of document.querySelectorAll('#panel *,#side *,#top *'))if(e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflow==='hidden')out.push('clipped: '+(e.id||e.className));
 for(const e of document.querySelectorAll('#h2,#lede,.fig,.nt,#wnote'))if(e.scrollWidth>e.clientWidth+2)out.push('text too wide: '+(e.id||e.className));
 // rough levels only: no wind ratios (0.37, 1.05, "0.4 times") outside the sources panel. Each block is read on its own so that neighbouring figures are not joined
 for(const e of document.querySelectorAll('#h2,#lede,.fig,.nt,#wnote,#dcap,.pin,#wsec text,#cmpT th,#cmpT td')){const t=e.textContent,m=t.match(/(?<![\\d.])[01]\\.\\d{2}(?!\\d)|風速比|[\\d.]+\\s*倍/);if(m)out.push(`wind ratio "${m[0]}" in ${e.id||e.className||e.tagName}: ${t.slice(0,40)}`);if(/undefined|NaN/.test(t))out.push('bad text: '+t.slice(0,40));}
 // the headline is written by hand, the sunlight sentence is computed: they must agree
 if(q('#sunS')&&/沒有西斜/.test(q('#h2').textContent)!==/沒有西斜/.test(q('#sunS').textContent))out.push('headline and computed sunlight disagree');
 if(q('.sun1')){const w=e=>(e.textContent.match(/睡房有西斜|沒有西斜|有西斜/)||[])[0];if(!w(q('.sun1'))||w(q('.sun1'))!==w(q('#h2')))out.push('headline and sunlight sentence disagree');}
 // phone, single-unit tabs: the two window labels stay inside the 3D view
 if(q('#sunS')&&!document.body.classList.contains('desk')){const v=r(q('#view'));for(const e of [...document.querySelectorAll('.pin')].filter(e=>e.style.getPropertyValue('--c').includes('--risk'))){const c=r(e.querySelector('.cap'));if(e.style.opacity==='1'&&(c.top<v.top||c.left<v.left||c.right>v.right))out.push('window label cut off: '+e.textContent.trim());}}
 if(!q('#h2').textContent.trim())out.push('empty title');return out;}'''
errs=[];probs=[]
async def one(b,gate,u,w,h,tag):
    async with gate:
        t0=time.time();name=f"{u['id']} {tag}";pg=await b.new_page(viewport={'width':w,'height':h})
        pg.on('pageerror',lambda e:errs.append(f"{name}: {e}"))
        pg.on('console',lambda m:m.type=='error' and 'fonts.g' not in (m.location or {}).get('url','') and errs.append(f"{name} console: {m.text}"))
        try:
            await pg.goto(f"http://localhost:{PORT}/index.html?u={u['id']}");await pg.wait_for_selector('#view iframe',state='attached')
            fr=await (await pg.query_selector('#view iframe')).content_frame()
            await fr.wait_for_function(READY,timeout=90000);await pg.wait_for_timeout(2500)
            sel=await pg.eval_on_selector('#tabs [aria-selected=true]','e=>e.dataset.id')
            if sel!=u['id']:probs.append(f"{name}: tab {sel} selected")
            await pg.screenshot(path=f"{pre}_{u['id']}_{tag}.png");n=await fr.evaluate("document.querySelectorAll('#chap button').length")
            if n!=7:probs.append(f"{name}: {n} wind cases")
            seen=set()
            for i in range(n):
                await fr.evaluate("i=>document.querySelectorAll('#chap button')[i].click()",i);await pg.wait_for_timeout(300)
                for x in await fr.evaluate(CHECK):
                    if x not in seen:seen.add(x);probs.append(f"{name}: case {i+1}: {x}")
            await fr.evaluate("document.querySelector('.tabs [data-t=Y]').click()");await pg.wait_for_timeout(500);probs.extend(f"{name}: {x}" for x in await fr.evaluate(MONTH))
        except Exception as e:probs.append(f"{name}: {str(e).splitlines()[0]}")
        await pg.close();print(f"{name} {time.time()-t0:.0f}s",flush=True)
PLAIN='''()=>{const out=[];if(document.documentElement.scrollWidth>innerWidth+1)out.push('page wider than the screen');if(/undefined|NaN/.test(document.body.innerText))out.push('bad text');return out;}'''
async def sun(b,gate,w,h,tag):   # comparison page: one row per window, no wind, no empty figures
    async with gate:
        t0=time.time();name=f"sun {tag}";pg=await b.new_page(viewport={'width':w,'height':h});pg.on('pageerror',lambda e:errs.append(f"{name}: {e}"))
        try:
            await pg.goto(f"http://localhost:{PORT}/index.html?u=sun");await pg.wait_for_selector('#view iframe',state='attached');fr=await (await pg.query_selector('#view iframe')).content_frame()
            await fr.wait_for_function("document.body.dataset.ok",timeout=30000);await pg.wait_for_timeout(500);await pg.screenshot(path=f"{pre}_sun_{tag}.png")
            probs.extend(f"{name}: {x}" for x in await fr.evaluate(PLAIN))
            n=await fr.evaluate("[document.querySelectorAll('tbody').length,document.querySelectorAll('tbody tr').length,document.body.innerText.includes('未能載入'),/風速|通風|偏靜/.test(document.body.innerText)]")
            if n[0]!=len(units) or n[1]<2*len(units) or n[2] or n[3]:probs.append(f"{name}: blocks, rows, failed, wind = {n}")
        except Exception as e:probs.append(f"{name}: {str(e).splitlines()[0]}")
        await pg.close();print(f"{name} {time.time()-t0:.0f}s",flush=True)
async def report(b,gate,f,w,h,tag,block=False):
    async with gate:
        t0=time.time();name=f"report {f.split('/')[0]} {tag}{' without three.js' if block else ''}";pg=await b.new_page(viewport={'width':w,'height':h})
        if block:await pg.route('**/three/**',lambda r:r.abort())
        else:
            pg.on('pageerror',lambda e:errs.append(f"{name}: {e}"));pg.on('console',lambda m:m.type=='error' and 'fonts.g' not in (m.location or {}).get('url','') and errs.append(f"{name} console: {m.text}"))
        try:
            await pg.goto(f"http://localhost:{PORT}/{f}");await pg.wait_for_function("()=>!document.querySelector('#load')||document.querySelector('#load button')",timeout=60000);await pg.wait_for_timeout(800)
            if not block:await pg.screenshot(path=f"{pre}_report_{f.split('/')[0]}_{tag}.png")
            probs.extend(f"{name}: {x}" for x in await pg.evaluate(PLAIN))
            msg,empty=await pg.evaluate("[!!document.querySelector('#load button'),[...document.querySelectorAll('[data-h],[data-d]')].filter(e=>!/\\d|相同/.test(e.textContent)).length]")
            if msg!=block:probs.append(f"{name}: failure message shown = {msg}")
            if empty:probs.append(f"{name}: {empty} sunlight figures not filled in")
        except Exception as e:probs.append(f"{name}: {str(e).splitlines()[0]}")
        await pg.close();print(f"{name} {time.time()-t0:.0f}s",flush=True)
async def chapters(b,gate,f,w,h,tag):   # a chapter link has to arrive at its chapter
    async with gate:
        t0=time.time();name=f"chapters {f.split('/')[0]} {tag}";pg=await b.new_page(viewport={'width':w,'height':h});await pg.route('**/three/**',lambda r:r.abort())
        try:
            await pg.goto(f"http://localhost:{PORT}/{f}");await pg.wait_for_selector('#nav a')
            ids=await pg.evaluate("[...document.querySelectorAll('#nav a')].map(a=>a.dataset.id)")
            for i in [ids[-1],ids[1],ids[len(ids)//2]]:
                await pg.evaluate("i=>document.querySelector(`#nav [data-id=${i}]`).click()",i)
                for _ in range(30):   # smooth scrolling: wait until it arrives, at most 4.5 s
                    await pg.wait_for_timeout(150);top,end=await pg.evaluate("i=>[document.getElementById(i).getBoundingClientRect().top,innerHeight+scrollY>=document.documentElement.scrollHeight-2]",i)
                    if end and i==ids[-1] or -5<=top<=130:break
                else:probs.append(f"{name}: link {i} stops {top:.0f}px from its chapter")
        except Exception as e:probs.append(f"{name}: {str(e).splitlines()[0]}")
        await pg.close();print(f"{name} {time.time()-t0:.0f}s",flush=True)
STATE="()=>[document.querySelector('#wnote b').textContent,document.querySelector('.vm [aria-pressed=true]').dataset.v,document.querySelector('#auto').getAttribute('aria-pressed'),!!document.fullscreenElement]"
async def use(b,gate,u,phone):
    async with gate:
        t0=time.time();name=f"use {u['id']} {'phone' if phone else 'laptop'}";cx=await b.new_context(viewport={'width':390,'height':844} if phone else {'width':1366,'height':650},is_mobile=phone,has_touch=phone)
        # behaviour only: drawing is left out so that the test stays quick
        await cx.add_init_script("for(const k of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced'])WebGL2RenderingContext.prototype[k]=function(){};")
        pg=await cx.new_page();pg.on('pageerror',lambda e:errs.append(f"{name}: {e}"));bad=lambda t:probs.append(f"{name}: {t}")
        try:
            await pg.goto(f"http://localhost:{PORT}/index.html?u={u['id']}");await pg.wait_for_selector('#view iframe',state='attached');fr=await (await pg.query_selector('#view iframe')).content_frame();await fr.wait_for_function(READY,timeout=60000);await pg.wait_for_timeout(900)
            if phone:
                cd=await cx.new_cdp_session(pg);v=await fr.locator('#view canvas').bounding_box();x,y=v['x']+v['width']/2,min(v['y']+v['height']*.7,760)
                turn=lambda:fr.evaluate("[scrollY,document.querySelector('#cn').getAttribute('transform')]")
                async def swipe(dx,dy):
                    await cd.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
                    for i in range(1,11):await cd.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*i/10,'y':y+dy*i/10}]});await pg.wait_for_timeout(12)
                    await cd.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});await pg.wait_for_timeout(500)
                await swipe(-150,0);a=await turn();await fr.evaluate('scrollTo(0,0)');await swipe(0,-200);z=await turn()
                if a[0]:bad('sideways swipe on the 3D view scrolls the page')
                if z[0]<100:bad('the page cannot be scrolled with a finger on the 3D view')
            else:
                small=await fr.evaluate("()=>{const S=+(/scale\\(([\\d.]+)/.exec(document.querySelector('#stage').style.transform)||[0,1])[1];return ['.lede','.nt','#sgM button','.wnote','.src','.fig .l','.tabs button'].map(q=>[q,parseFloat(getComputedStyle(document.querySelector(q)).fontSize)*S]).filter(x=>x[1]<10).map(x=>x[0]+' '+x[1].toFixed(1)+'px');}")
                if small:bad('text too small on a laptop: '+', '.join(small))
                s0=await fr.evaluate(STATE);await fr.focus('.tabs [data-t=S]');await pg.keyboard.press('Space');await pg.keyboard.press('Control+f');await pg.wait_for_timeout(300);s1=await fr.evaluate(STATE)
                if s1!=s0 or not await fr.evaluate("document.querySelector('.tabs [data-t=S]').getAttribute('aria-pressed')==='true'"):bad(f'space or Ctrl+F on a button: {s0} -> {s1}')
                await fr.click('.vm [data-v=S]');await fr.focus('#st');s0=await fr.evaluate(STATE);await pg.keyboard.press('ArrowRight');await pg.wait_for_timeout(100);s1=await fr.evaluate(STATE)
                if s1!=s0:bad(f'arrow key on the time slider changes the wind: {s0} -> {s1}')
                await fr.click('.vm [data-v=\"3\"]')
            press=fr.tap if phone else fr.click
            await press('.vm [data-v=S]');await press('#sgT button');await pg.wait_for_timeout(300);s=await fr.evaluate(STATE)
            if s[1]=='S':bad('a wind button leaves the sunlight picture on')
            await press('#srcb');await press('#srcx')
            if await fr.evaluate("getComputedStyle(document.querySelector('#srcbox')).display")!='none':bad('sources panel does not close')
        except Exception as e:bad(str(e).splitlines()[0])
        await cx.close();print(f"{name} {time.time()-t0:.0f}s",flush=True)
async def switch(b,gate):   # click through every tab, back to first; one frame only, URL follows
    async with gate:
        t0=time.time();pg=await b.new_page(viewport={'width':1600,'height':900});pg.on('pageerror',lambda e:errs.append(f"switch: {e}"))
        try:
            await pg.goto(f'http://localhost:{PORT}/index.html');await pg.wait_for_timeout(3000)
            for u in units[1:]+units[:1]:
                await pg.click(f"#tabs [data-id='{u['id']}']");await pg.wait_for_timeout(3000)
                n=await pg.evaluate("document.querySelectorAll('#view iframe').length")
                if n!=1 or f"u={u['id']}" not in pg.url:probs.append(f"switch to {u['id']}: frames={n} url={pg.url}")
            await pg.go_back();await pg.wait_for_timeout(2000)
            sel=await pg.eval_on_selector('#tabs [aria-selected=true]','e=>e.dataset.id')
            if sel!=units[-1]['id']:probs.append(f"back button: selected {sel}")
        except Exception as e:probs.append(f"switch: {str(e).splitlines()[0]}")
        await pg.close();print(f"switch {time.time()-t0:.0f}s",flush=True)
async def main():
    exe=os.environ.get('CHROME','/usr/bin/google-chrome');exe=exe if os.path.exists(exe) else None
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=exe,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']);gate=asyncio.Semaphore(int(os.environ.get('JOBS','3')))
        jobs=[one(b,gate,u,w,h,tag) for w,h,tag in[(1600,900,'desk'),(390,844,'phone')] for u in units if not only or u['id'] in only]
        for w,h,tag in[(1600,900,'desk'),(390,844,'phone')]:
            if not only or 'sun' in only:jobs.append(sun(b,gate,w,h,tag))
            if not only or 'report' in only:jobs.extend(t(b,gate,f,w,h,tag) for f in reports for t in(report,chapters))
        if not only or 'report' in only:jobs.extend(report(b,gate,f,390,844,'phone',True) for f in reports)
        if not only or 'use' in only:   # first single-unit tab and first multi-unit tab
            multi=lambda u:'MULTI' in json.load(open(f"{site}/{u['dir']}/unit.json",encoding='utf-8'))['config'];jobs.extend(use(b,gate,x,p) for x in [next((u for u in units if multi(u)==k),None) for k in(False,True)] if x for p in(False,True))
        if not only or 'switch' in only:jobs.append(switch(b,gate))
        await asyncio.gather(*jobs);await b.close()
try:asyncio.run(main())
finally:srv.terminate();shutil.rmtree(tmp,True)
print('page errors:',*(errs or ['none']),sep='\n  ');print('problems:',*(probs or ['none']),sep='\n  ');sys.exit(bool(errs or probs))
