"""Real browser image lightbox, with 41 synthetic same-origin snapshots only."""
import argparse
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import struct
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
import zlib

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
PATH = '/catalog/samples/gallery-fixture'
IMAGES = [f'{base.API}/publications/{base.UID}/images/00000000-0000-4000-8000-{i+100:012d}' for i in range(41)]
LONG = 'Подпись к синтетической иллюстрации. Источник: учебный стенд. ' * 35
BODY = '<h2 id="first">Синтетическая галерея</h2>' + ''.join(
    f'<figure><img loading="lazy" src="{src}" alt="Стендовый кадр {i+1}"><figcaption>{LONG if i==1 else f"Кадр {i+1}. Источник: учебный стенд."}</figcaption></figure>'
    for i,src in enumerate(IMAGES))


def png(w,h):
    # Draw a simple synthetic geometric picture: no real article images or media.
    raw=bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            stripe=(x//max(1,w//8)+y//max(1,h//6))%2
            raw.extend((int(30+100*x/w),int(60+120*y/h),130 if stripe else 200))
    def chunk(t,data): return struct.pack('!I',len(data))+t+data+struct.pack('!I',zlib.crc32(t+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b'')
LAND=png(960,540); PORT=png(480,760)


def swipe(page, ctx, dx, dy=0):
    stage=page.locator('.article-gallery__stage').bounding_box(); assert stage
    x=stage['x']+stage['width']/2; y=stage['y']+stage['height']/2
    cdp=ctx.new_cdp_session(page)
    try:
        cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
        for n in range(1,5): cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x+dx*n/4,'y':y+dy*n/4}]})
        cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
    finally:cdp.detach()


def check(browser,origin,width,screenshots):
    ctx=browser.new_context(viewport={'width':width,'height':820},ignore_https_errors=True,has_touch=width<650,reduced_motion='reduce')
    errors=[];external=[]
    def allow(route):
        if route.request.url.startswith(origin+'/'):route.continue_()
        else:external.append(route.request.url);route.abort()
    ctx.route('**/*',allow);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(origin+PATH,wait_until='domcontentloaded')
    root=page.locator('.article-sheet__content');expect(root).to_be_visible()
    triggers=root.get_by_role('button',name='Увеличить изображение',exact=False);expect(triggers).to_have_count(41)
    trigger=triggers.nth(4);trigger.scroll_into_view_if_needed();trigger.focus();page.wait_for_timeout(100)
    previous=page.evaluate('({x:scrollX,y:scrollY,body:document.body.style.cssText,root:document.documentElement.style.cssText})')
    trigger.press('Enter');dialog=page.get_by_role('dialog',name='Просмотр иллюстраций');expect(dialog).to_be_visible()
    def geometry():
        return dialog.evaluate('''d => {const r=d.getBoundingClientRect(),s=d.querySelector('.article-gallery__stage')?.getBoundingClientRect(),im=d.querySelector('img');
            return {r:[r.left,r.top,r.width,r.height],stage:s?[s.width,s.height]:null,w:innerWidth,h:innerHeight,bg:getComputedStyle(d).backgroundColor,fit:im&&getComputedStyle(im).objectFit,scroll:d.scrollWidth,client:d.clientWidth};}''')
    def shape():
        g=geometry();assert g['r'][0]<=1 and g['r'][1]<=1 and g['r'][2]>=g['w']-2 and g['r'][3]>=g['h']-2,g
        assert g['stage'] and g['stage'][0]>=g['w']-40 and g['stage'][1]>=g['h']*0.43,g
        assert g['fit']=='contain' and g['scroll']<=g['client']+1,g
        vals=[int(x) for x in g['bg'].removeprefix('rgb(').removesuffix(')').split(',')[:3]];assert max(vals)<60,g
    shape()
    close=dialog.get_by_role('button',name='Закрыть',exact=True)
    back=dialog.get_by_role('button',name='Предыдущее изображение')
    next_=dialog.get_by_role('button',name='Следующее изображение')
    counter=dialog.get_by_role('status');img=dialog.get_by_role('img')
    def count(n):
        expect(counter).to_have_text(f'{n} / 41');expect(img).to_have_attribute('alt',f'Стендовый кадр {n}')
        expect(img).to_have_attribute('src',IMAGES[n-1]);page.wait_for_function('document.querySelector(".article-gallery img").naturalWidth > 0')
    def compact():
        for button in (close,back,next_):
            box=button.bounding_box();assert box and 44<=box['width']<=64 and 44<=box['height']<=64,box
        assert close.bounding_box()['x']>=page.viewport_size['width']-80
    try:
        compact();expect(close).to_be_focused();count(5)
        # Full viewport still permits readable image and compact controls; reader controls cannot be hit.
        assert dialog.evaluate('d => [[innerWidth/2,innerHeight/2],[16,innerHeight-20],[innerWidth-16,innerHeight-20]].every(([x,y])=>d.contains(document.elementFromPoint(x,y)))')
        if screenshots:page.screenshot(path=str(screenshots/f'gallery-{width}-landscape.png'))
        # Native modal focus trap and no background scrolling.
        page.keyboard.press('Shift+Tab');expect(next_).to_be_focused();page.keyboard.press('Tab');expect(close).to_be_focused()
        for _ in range(6):
            page.keyboard.press('Tab');assert dialog.evaluate('d=>d.contains(document.activeElement)')
        page.mouse.wheel(0,1000);page.wait_for_timeout(100)
        assert page.evaluate('document.scrollingElement.scrollTop')==0
        page.keyboard.press('ArrowLeft');count(4);next_.click();count(5)
        if width<650:
            swipe(page,ctx,-100);count(6);swipe(page,ctx,100);count(5)
            swipe(page,ctx,-18);count(5);swipe(page,ctx,30,120);count(5);assert page.evaluate('document.scrollingElement.scrollTop')==0
            page.set_viewport_size({'width':820,'height':width});page.wait_for_function('Math.abs(document.querySelector(".article-gallery").getBoundingClientRect().height - innerHeight) <= 2');shape();compact();count(5)
            page.set_viewport_size({'width':width,'height':820});page.wait_for_function('Math.abs(document.querySelector(".article-gallery").getBoundingClientRect().height - innerHeight) <= 2');shape();compact()
        for _ in range(3):page.keyboard.press('ArrowLeft')
        count(2);back.click();count(1);expect(next_).to_be_focused();expect(back).to_be_disabled();page.keyboard.press('ArrowLeft');count(1)
        next_.click();count(2);caption=dialog.locator('.article-gallery__caption');expect(caption).to_have_text(LONG.strip())
        assert caption.evaluate('e=>e.scrollHeight>e.clientHeight && e.scrollWidth<=e.clientWidth+1')
        shape();compact()
        if screenshots:page.screenshot(path=str(screenshots/f'gallery-{width}-portrait-caption.png'))
        for n in range(3,41):
            page.keyboard.press('ArrowRight');expect(img).to_have_attribute('src',IMAGES[n-1])
        next_.click();count(41);expect(back).to_be_focused();expect(next_).to_be_disabled();page.keyboard.press('ArrowRight');count(41)
        page.keyboard.press('Escape');expect(dialog).not_to_be_visible();expect(trigger).to_be_focused()
        assert abs(page.evaluate('scrollY')-previous['y'])<=2,(previous,page.evaluate('scrollY'))
        assert page.evaluate('document.body.style.cssText')==previous['body'] and page.evaluate('document.documentElement.style.cssText')==previous['root']
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        # Reopen another image and close via icon; original DOM caption/source and image count remain intact.
        triggers.nth(0).scroll_into_view_if_needed();triggers.nth(0).click();count(1);close.click();expect(dialog).not_to_be_visible();expect(triggers.nth(0)).to_be_focused()
        if width<650:
            triggers.nth(4).scroll_into_view_if_needed();triggers.nth(4).click();count(5)
            page.set_viewport_size({'width':820,'height':width});page.wait_for_function('Math.abs(document.querySelector(".article-gallery").getBoundingClientRect().height - innerHeight) <= 2');close.click();expect(dialog).not_to_be_visible();expect(triggers.nth(4)).to_be_focused()
            box=triggers.nth(4).bounding_box();assert box and box['y']>=-1 and box['y']+box['height']<=width+1,box
            assert page.evaluate('document.body.style.cssText')==previous['body']
            page.set_viewport_size({'width':width,'height':820})
        expect(root.locator('figure')).to_have_count(41);expect(root.locator('figcaption').nth(1)).to_have_text(LONG.strip())
        assert not errors and not external,(errors,external)
        print(f'PASS gallery {width}: fullscreen dark contain, 41-order/caption, icon bounds, keyboard/focus/scroll, {"touch swipe/orientation" if width<650 else "desktop"}',flush=True)
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);args=parser.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    origin=f'https://127.0.0.1:{args.port}';old=base.fixture
    def fixture(path,url):
        if path==base.API+'/publications/gallery-fixture':return {'site':base.SITE,'item':{**base.CARD,'slug':'gallery-fixture','title':'Синтетическая галерея иллюстраций','content':BODY}}
        return old(path,url)
    base.fixture=fixture
    handler=base.make_handler(args.dist.resolve(strict=True),origin,[])
    class Handler(handler):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path in IMAGES:
                b=PORT if IMAGES.index(path)==1 else LAND
                self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
            super().do_GET()
    with TemporaryDirectory() as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);t=Thread(target=server.serve_forever);t.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (320,390,1280):check(browser,origin,width,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();t.join()
if __name__=='__main__':main()
