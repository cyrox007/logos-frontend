"""Actual built public reader: measured sticky mobile header, synthetic fixture."""
import argparse
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PATH='/catalog/samples/sample'
NOTE='logos-section-note-'+'a'*32
PARA='Учебный текст библиотеки предназначен для проверки комфортного чтения. Содержание, типографика, ссылки и смысловые разделы сохраняются неизменными. '
BODY=('<h2 id="intro">Введение</h2><p id="sample-text">'+PARA*4+'</p><p><a href="#section-two">К следующему разделу</a></p>'
      +('<p>'+PARA*3+'</p>')*5+'<h2 id="section-two">Второй раздел</h2><p id="note-call">'+PARA+'<sup><a href="#'+NOTE+'">[*]</a></sup></p>'
      +('<p>'+PARA*3+'</p>')*8+'<p id="'+NOTE+'">Учебное примечание для проверки исходного якоря.</p>')
MENU=[('Главная','/'),('Каталог знаний','/catalog'),('Словарь','/dictionary'),('Источники','/sources'),('О проекте','/#principles')]


def handler(dist,origin):
    previous=m.fixture
    def fixture(path,base):
        if path==m.API+'/publications/sample':return {'site':m.SITE,'item':{**m.CARD,'excerpt':'','title':'Чтение в библиотеке','content':BODY,'published_version':1}}
        return previous(path,base)
    m.fixture=fixture
    Base=m.make_handler(dist,origin,[],editor_entry='/fixture-editor')
    html=re.sub(r'<noscript>.*?</noscript>','',(dist/'index.html').read_text(encoding='utf-8'),flags=re.S)
    header=('<header class="site-header"><div class="site-header__topline" aria-hidden="true"></div><div class="container site-header__inner"><a class="site-header__brand" href="/" aria-label="Логос — на главную"><span class="site-header__brand-mark">λ</span><span class="site-header__brand-name">λόγος<small>православная библиотека</small></span></a>'
      +'<nav class="site-header__nav" aria-label="Основная навигация">'+''.join(f'<a href="{path}">{label}</a>' for label,path in MENU)+'</nav><a class="site-header__action" href="/catalog">Исследовать ↗</a></div></header>')
    class Handler(Base):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path in (PATH,'/'):
                main=('<main class="container"><article class="article-sheet"><header class="article-sheet__header"><h1>Чтение в библиотеке</h1></header><div class="article-sheet__reading"><div class="article-sheet__content">'+BODY+'</div></div></article></main>') if path==PATH else '<main class="container"><h1>Логос</h1><a href="'+PATH+'">Чтение в библиотеке</a></main>'
                shell_header=header
                if urlsplit(self.path).query=='long-menu=1':
                    shell_header=header.replace('</nav>',''.join(f'<a href="/catalog/rubric-{i}">Рубрика стенда {i} с длинным названием</a>' for i in range(12))+'</nav>',1)
                doc=html.replace('</head>','<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="'+origin+path+'"></head>',1).replace('<div id="app"></div>','<div id="app"><div class="site-shell public-prerender">'+shell_header+main+'</div></div>',1)
                data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            return super().do_GET()
    return Handler


def measure(page):
    return page.evaluate('''() => {let h=document.querySelector('.site-header'),r=h.getBoundingClientRect(),brand=h.querySelector('.site-header__brand').getBoundingClientRect(),mark=h.querySelector('.site-header__brand-mark').getBoundingClientRect(),menu=h.querySelector('.site-header__menu')?.getBoundingClientRect(),nav=h.querySelector('.site-header__nav').getBoundingClientRect(),subtitle=h.querySelector('.site-header__brand-name small');return {height:r.height,top:r.top,bottom:r.bottom,brand:[brand.width,brand.height],mark:[mark.width,mark.height],menu:menu?[menu.width,menu.height]:null,nav:[nav.width,nav.height],subtitle:subtitle.textContent,scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth}}''')


def screenshot(page,screens,width):
    if screens:
        screens.mkdir(parents=True,exist_ok=True)
        page.evaluate("window.scrollTo(0,document.querySelector('#sample-text').getBoundingClientRect().top + scrollY - document.querySelector('.site-header').getBoundingClientRect().height - 20)")
        page.screenshot(path=str(screens/f'header-{width}.png'))


def run(origin,screens,baseline):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (320,390,768,1280):
            for js in (False,True):
                ctx=browser.new_context(viewport={'width':width,'height':820},ignore_https_errors=True,reduced_motion='reduce',java_script_enabled=js)
                errors=[];blocked=[]
                def route(r):
                    if not r.request.url.startswith(origin+'/') or '/api/editor/' in r.request.url:blocked.append(r.request.url);r.abort();return
                    r.continue_()
                ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(origin+PATH,wait_until='domcontentloaded')
                if js:expect(page.locator('.public-prerender')).to_have_count(0)
                else:expect(page.locator('.public-prerender')).to_be_visible()
                body=page.locator('.article-sheet__content');expect(body.locator('#sample-text')).to_be_visible();expect(page.locator('.site-header__brand-name small')).to_have_text('православная библиотека')
                data=measure(page);print(f'{"BASELINE" if baseline else "HEADER"} article width={width} JS={int(js)} {data}',flush=True)
                if js:screenshot(page,screens,width)
                if not baseline:
                    assert data['scrollWidth']<=width+1,data
                    if width<=650:
                        if js:
                            assert 60<=data['height']<=64 and data['brand'][1]>=44 and data['menu'][0]>=44 and data['menu'][1]>=44,data
                            assert data['mark']==[36,36],data
                        else:
                            assert data['brand'][1]>=44 and data['mark']==[36,36],data
                            nav=page.get_by_role('navigation',name='Основная навигация');expect(nav).to_be_visible();expect(nav.locator('a')).to_have_count(5)
                            assert nav.evaluate('el=>el.scrollWidth<=el.clientWidth+1');assert nav.locator('a').evaluate_all('els=>els.every(e=>e.getBoundingClientRect().height>=44)')
                    else:assert data['mark']==[42,42] and data['height']>=89,data
                    page.evaluate('window.scrollTo(0,700)');page.wait_for_function("document.querySelector('.site-header').getBoundingClientRect().top<=1")
                    if js:
                        progress=page.get_by_role('progressbar',name='Прогресс чтения статьи');expect(progress).to_have_css('height','3px');page.wait_for_function("Number(document.querySelector('.reader-progress').getAttribute('aria-valuenow'))>0")
                        if width<=650:
                            menu=page.get_by_role('button',name='Открыть меню');menu.click();nav=page.get_by_role('navigation',name='Мобильная навигация');expect(nav).to_be_visible();expect(nav.locator('a')).to_have_count(5);page.wait_for_function('''()=>{let el=document.querySelector('.mobile-nav'),b=el?.getBoundingClientRect();return b&&b.top>=document.querySelector('.site-header').getBoundingClientRect().bottom-1&&b.bottom<=innerHeight+1&&el.scrollWidth<=el.clientWidth+1}''')
                            page.get_by_role('button',name='Закрыть меню').click();expect(nav).not_to_be_visible()
                        if width<=950:
                            toc=page.get_by_role('button',name='Оглавление');toc.click()
                        nav=page.get_by_role('navigation',name='Оглавление статьи');target=nav.get_by_role('link',name='Второй раздел',exact=True);target.click();expect(page).to_have_url(origin+PATH+'#section-two');expect(body.locator('#section-two')).to_be_focused()
                        assert body.locator('#section-two').evaluate('e=>e.getBoundingClientRect().top>=document.querySelector(".site-header").getBoundingClientRect().bottom-1')
                        marker=body.get_by_role('link',name='Сноска 1',exact=True);marker.click();aside=body.locator('.article-footnotes__inline');expect(aside).to_be_visible();page.keyboard.press('Escape');expect(aside).not_to_be_visible();expect(marker).to_be_focused()
                        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    else:
                        body.get_by_role('link',name='К следующему разделу').click();expect(page).to_have_url(origin+PATH+'#section-two');assert body.locator('#section-two').evaluate('e=>e.getBoundingClientRect().top>=document.querySelector(".site-header").getBoundingClientRect().bottom-1')
                    assert not errors and not blocked,(errors,blocked)
                page.goto(origin+'/',wait_until='domcontentloaded')
                if js:expect(page.locator('.public-prerender')).to_have_count(0)
                else:expect(page.locator('.public-prerender')).to_be_visible()
                home=measure(page);print(f'{"BASELINE" if baseline else "HEADER"} home width={width} JS={int(js)} {home}',flush=True)
                if not baseline:
                    assert home['scrollWidth']<=width+1 and home['mark']==[42,42],home
                    if js and width<=650:assert abs(home['height']-76)<=1,home
                    if width>650:assert abs(home['height']-data['height'])<=1 and abs(home['height']-89)<=1,(home,data)
                ctx.close()
            if not baseline and width<=650:
                ctx=browser.new_context(viewport={'width':width,'height':820},ignore_https_errors=True,java_script_enabled=False);page=ctx.new_page();page.goto(origin+PATH+'?long-menu=1');nav=page.get_by_role('navigation',name='Основная навигация');expect(nav.locator('a')).to_have_count(17);assert nav.evaluate('el=>el.scrollHeight>el.clientHeight&&el.scrollWidth<=el.clientWidth+1')
                nav.locator('a').first.focus()
                for _ in range(16):page.keyboard.press('Tab')
                last=nav.locator('a').last;expect(last).to_be_focused();assert last.evaluate('e=>{let b=e.getBoundingClientRect(),n=e.closest("nav").getBoundingClientRect();return b.top>=n.top-1&&b.bottom<=n.bottom+1}')
                page.get_by_role('link',name='К следующему разделу').click();assert page.locator('#section-two').evaluate('e=>e.getBoundingClientRect().top>=document.querySelector(".site-header").getBoundingClientRect().bottom-1');ctx.close()
            if not baseline:print(f'PASS reading header width={width}: brand, native/long noJS nav, mounted menu/progress/TOC/footnotes, unchanged home',flush=True)
        browser.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);p.add_argument('--screenshots',type=Path);p.add_argument('--baseline',action='store_true');args=p.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-reading-header-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler(dist,origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:run(origin,args.screenshots,args.baseline)
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
