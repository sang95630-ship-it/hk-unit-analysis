"""Headless check of the tabbed site (root index.html + viewer.html + units.json).
For every tab: desktop 1600x900 and phone 390x844 screenshots, page errors, text-overflow checks.
Also clicks through all tabs in one page to confirm switching keeps a single frame.
usage: python3 07_shot_tabs.py <repo-root> <out-prefix> [id,id|switch]   (needs: npm i three@0.160.0 in cwd or /home/claude)
The optional third argument limits the run to some tabs, or to the tab-switching test only, so parts can run side by side.
Set CHROME=<path> to choose the browser; falls back to Playwright's bundled Chromium."""
import asyncio,subprocess,time,sys,shutil,os,glob,json,tempfile,socket
from playwright.async_api import async_playwright
root,pre=sys.argv[1],sys.argv[2];only=sys.argv[3].split(',') if len(sys.argv)>3 else None;tmp=tempfile.mkdtemp(prefix='shot_tabs_');site=tmp+'/site'
with socket.socket() as so:so.bind(('',0));PORT=so.getsockname()[1]
shutil.copytree(root,site,ignore=shutil.ignore_patterns('.git','.shots','node_modules'))
three=glob.glob('/home/claude/node_modules/three')+glob.glob('node_modules/three');shutil.copytree(three[0],site+'/three')
p=site+'/viewer.html';s=open(p).read().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/','./three/');open(p,'w').write(s)
units=json.load(open(site+'/units.json'))['units']
srv=subprocess.Popen(['python3','-m','http.server',str(PORT),'-d',site],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
CHECK='''()=>{const r=e=>e&&e.getBoundingClientRect(),q=s=>document.querySelector(s),out=[];
 if(document.body.classList.contains('desk')){const n=r(q('#notes')),s=r(q('#src'));if(n&&s&&n.bottom>s.top+1)out.push(`notes overlap source line by ${Math.round(n.bottom-s.top)}px`);
  const side=r(q('#side')),w=r(q('#wnote'));if(side&&w&&w.bottom>side.bottom+40)out.push('side note overflows');}
 for(const e of document.querySelectorAll('#panel *,#side *,#top *'))if(e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflow==='hidden')out.push('clipped: '+(e.id||e.className));
 if(!q('#h2').textContent.trim())out.push('empty title');return out;}'''
async def main():
    exe=os.environ.get('CHROME','/usr/bin/google-chrome');exe=exe if os.path.exists(exe) else None
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path=exe,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        errs=[];probs=[]
        for w,h,dsf,tag in [(1600,900,1,'desk'),(390,844,2,'phone')]:
            for u in units:
                if only and u['id'] not in only:continue
                pg=await b.new_page(viewport={'width':w,'height':h},device_scale_factor=dsf)
                pg.on('pageerror',lambda e,u=u:errs.append(f"{u['id']}: {e}"))
                pg.on('console',lambda m,u=u:m.type=='error' and errs.append(f"{u['id']} console: {m.text}"))
                await pg.goto(f"http://localhost:{PORT}/index.html?u={u['id']}");await pg.wait_for_timeout(18000)
                fr=pg.frames[1] if len(pg.frames)>1 else None
                if fr is None:probs.append(f"{u['id']} {tag}: no frame")
                else:
                    sel=await pg.eval_on_selector('#tabs [aria-selected=true]','e=>e.dataset.id')
                    if sel!=u['id']:probs.append(f"{u['id']} {tag}: tab {sel} selected")
                    probs+= [f"{u['id']} {tag}: {x}" for x in await fr.evaluate(CHECK)]
                await pg.screenshot(path=f"{pre}_{u['id']}_{tag}.png");await pg.close()
        # switching: click through every tab, back to first; one frame only, URL follows
        if only and 'switch' not in only:print('page errors:',errs);print('problems:',probs);await b.close();return
        pg=await b.new_page(viewport={'width':1600,'height':900});pg.on('pageerror',lambda e:errs.append(f"switch: {e}"))
        await pg.goto(f'http://localhost:{PORT}/index.html');await pg.wait_for_timeout(8000)
        for u in units[1:]+units[:1]:
            await pg.click(f"#tabs [data-id='{u['id']}']");await pg.wait_for_timeout(8000)
            n=await pg.evaluate("document.querySelectorAll('#view iframe').length");url=pg.url
            if n!=1 or f"u={u['id']}" not in url:probs.append(f"switch to {u['id']}: frames={n} url={url}")
        await pg.go_back();await pg.wait_for_timeout(4000)
        sel=await pg.eval_on_selector('#tabs [aria-selected=true]','e=>e.dataset.id')
        if sel!=units[-1]['id']:probs.append(f"back button: selected {sel}")
        print('page errors:',errs);print('problems:',probs);await b.close()
try:asyncio.run(main())
finally:srv.terminate();shutil.rmtree(tmp,True)
