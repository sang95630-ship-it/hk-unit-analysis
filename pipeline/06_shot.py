"""Headless screenshots of a page folder (desktop 1600x900 + phone 390x844). Needs: npm i --no-save three@0.160.0 (or THREE_DIR=<path>) ; google-chrome (or set CHROME=<path>; falls back to Playwright's bundled Chromium).
usage: python3 06_shot.py <page-dir> <out-prefix>   (rewrites jsdelivr three imports to a local copy)"""
import asyncio,subprocess,time,sys,shutil,os
from playwright.async_api import async_playwright
src,pre=sys.argv[1],sys.argv[2];site='/tmp/shot_site';shutil.rmtree(site,True);shutil.copytree(src,site)
three=[p for p in(os.environ.get('THREE_DIR'),'node_modules/three') if p and os.path.isdir(p)]
if not three:sys.exit('three.js not found: run "npm i --no-save three@0.160.0" here, or set THREE_DIR')
shutil.copytree(three[0],site+'/three')
p=site+'/index.html';s=open(p).read().replace('https://cdn.jsdelivr.net/npm/three@0.160.0/','./three/');open(p,'w').write(s)
srv=subprocess.Popen(['python3','-m','http.server','8765','-d',site],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);time.sleep(1)
async def main():
    async with async_playwright() as pw:
        exe=os.environ.get('CHROME','/usr/bin/google-chrome');exe=exe if os.path.exists(exe) else None
        b=await pw.chromium.launch(executable_path=exe,args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        errs=[]
        for w,h,dsf,tag in [(1600,900,1,'desk'),(390,844,2,'phone')]:
            pg=await b.new_page(viewport={'width':w,'height':h},device_scale_factor=dsf);pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(20000);await pg.screenshot(path=f'{pre}_{tag}.png')
        print('page errors:',errs);await b.close()
asyncio.run(main());srv.terminate()
