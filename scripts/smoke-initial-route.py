"""Real built Logos initial-route regression over isolated HTTPS with a delayed lazy chunk.

Uses only synthetic hosted editor metadata / API fixtures; no production URL or data.
MutationObserver records even transient creation of the public shell before routing resolves.
"""
import argparse
import base64
import importlib.util
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/workspace-initial-fixture'
SELECTOR='.site-header,.footer,.brand-intro'
OBSERVER="""(() => {window.__shellFlash=[];const selectors='.site-header,.footer,.brand-intro';
 const capture=node=>{if(node.nodeType!==1)return;const found=[...(node.matches(selectors)?[node]:[]),...node.querySelectorAll(selectors)];for(const el of found)window.__shellFlash.push(el.className)};
 new MutationObserver(records=>records.forEach(record=>record.addedNodes.forEach(capture))).observe(document,{subtree:true,childList:true});})();"""

class Gate:
    def __init__(self,fail=False): self.started=Event();self.release=Event();self.fail=fail


def make_handler(dist,origin,state):
    base=public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)
    html=(dist/'index.html').read_text(encoding='utf-8')
    initial=set(re.findall(r'<script[^>]+src="([^"]+)"',html))
    class Handler(base):
        def do_GET(self):
            path=urlsplit(self.path).path
            gate=state.get('gate')
            if gate and path.startswith('/js/') and path.endswith('.js') and path not in initial:
                gate.started.set()
                if not gate.release.wait(60):return self.send_error(504)
                if gate.fail:return self.send_error(503)
            if path=='/projects/culture':
                document=html.replace('</head>',f'<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="{origin}/projects/culture"></head>',1)
                # Representative markup emitted by backend public_shell; the real PG/HTTPS
                # backend contract separately verifies the authoritative settings and links.
                document=re.sub(r'<noscript>.*?</noscript>','',document,flags=re.S)
                root_links=''.join(f'<a href="/catalog/rubric-{i}">Рубрика стенда {i} — название материала</a>' for i in range(12))
                document=document.replace('<div id="app"></div>', '<div id="app"><div class="site-shell public-prerender">'
                    '<header class="site-header"><div class="site-header__topline"></div><div class="container site-header__inner">'
                    '<a class="site-header__brand" href="/"><span class="site-header__brand-mark">λ</span><span class="site-header__brand-name">λόγος<small>православная библиотека</small></span></a>'
                    '<nav class="site-header__nav" aria-label="Основная навигация"><a href="/">Главная</a>'+root_links+'</nav>'
                    '<a class="site-header__action" href="/catalog">Исследовать</a></div></header>'
                    '<main class="container" id="ssr-public-proof"><h1>Богословие и современная культура</h1><p>Описание стенда</p><a href="/catalog">Каталог знаний</a>'
                    '<form action="/materials" method="get"><label>Поиск по архиву <input name="q" maxlength="160"></label><button>Найти</button></form></main>'
                    '<footer class="footer"><div class="container footer__inner"><div class="footer__identity"><a class="footer__logo" href="/">λόγος</a><p>Православная библиотека</p></div><nav class="footer__links" aria-label="Навигация внизу страницы"><a href="/materials">Все материалы</a></nav></div></footer></div></div>')
                body=document.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
            return super().do_GET()
    return Handler


def screen(page,path):
    if path:
        path.parent.mkdir(parents=True,exist_ok=True)
        # CDP captures the actual current frame without waiting on the intentionally held chunk/fonts.
        session=page.context.new_cdp_session(page)
        try:path.write_bytes(base64.b64decode(session.send('Page.captureScreenshot',{'format':'png'})['data']))
        finally:session.detach()


def context(browser,origin,width,authorized=False):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,reduced_motion='reduce')
    ctx.add_init_script(OBSERVER)
    outside=[];editor_requests=[]
    uid=public_smoke.UID
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):outside.append(req.url);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        editor_requests.append((req.method,path))
        if not authorized:route.continue_();return
        draft={'publication_id':uid,'version':1,'state_version':0,'published_version':None,'status':'draft','category_id':public_smoke.CATEGORY['id'],'title':'Учебная глава','content':'<p>Текст стенда</p>','cover_asset_id':None,'metadata':None}
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/materials':
            query=parse_qs(urlsplit(req.url).query);direct=query.get('scope')==['direct'];category=query.get('category_id',[None])[0];reply({'items':[{'publication_id':uid,'title':draft['title'],'version':1,'updated_at':public_smoke.STAMP,'status':'draft',**({'category_id':draft['category_id']} if direct else {})}] if not direct or draft['category_id']==category else [],'next_before':None})
        elif path=='/api/editor/me':reply({'uid':uid,'role':'admin','permissions':['read','write','publish','category','users']})
        elif path=='/api/editor/categories':reply({'items':[dict(public_smoke.CATEGORY,is_visible=True,sort_order=0,category_version=1)]})
        elif path=='/api/editor/drafts/'+uid:reply(draft)
        elif path=='/api/editor/drafts/'+uid+'/workflow':reply({'publication_id':uid,'version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path.startswith('/api/editor/registry/') or path.startswith('/api/editor/media'):reply({'items':[],'next_before':None})
        else:reply({'detail':'Synthetic boundary'},401)
    ctx.route('**/*',handle)
    return ctx,outside,editor_requests


def delayed(page,origin,path,state,fail=False):
    gate=Gate(fail);state['gate']=gate
    page.goto(origin+path,wait_until='domcontentloaded')
    # Keep Playwright's synchronous dispatcher pumping while the HTTP fixture waits.
    for _ in range(200):
        if gate.started.is_set():break
        page.wait_for_timeout(50)
    assert gate.started.is_set(),'No real asynchronous route chunk captured'
    return gate


def check_editor(browser,origin,state,width,authorized,path,screens):
    ctx,outside,editor_requests=context(browser,origin,width,authorized)
    page=ctx.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    gate=None
    try:
        gate=delayed(page,origin,path,state)
        page.wait_for_function("document.querySelector('.site-header,.route-bootstrap') !== null")
        flash_during=page.evaluate("[...new Set([...window.__shellFlash,...Array.from(document.querySelectorAll('.site-header,.footer,.brand-intro'), el=>el.className)])]")
        status=page.get_by_role('status').filter(has_text='Загрузка страницы')
        neutral=status.is_visible()
        print(f'held initial route: neutral={neutral}, public DOM mutations={flash_during}',flush=True)
        screen(page,screens/f'initial-{width}-{int(authorized)}.png' if screens else None)
        gate.release.set()
        if authorized:
            expect(page.get_by_role('navigation',name='Разделы редакции')).to_be_visible(timeout=15000)
            # The unified catalog also loads the administrator's category list.
            # Do not let a transient navigation frame pass before a fixture 401.
            expect(page.get_by_role('list',name='Вложенные разделы').get_by_role('button',name=public_smoke.CATEGORY['title'],exact=True)).to_be_visible()
            expect(page.get_by_role('heading',name='Вход в редакцию',exact=True)).to_have_count(0)
            assert ('GET','/api/editor/categories') in editor_requests
        else:expect(page.get_by_role('heading',name='Вход в редакцию',exact=True)).to_be_visible()
        expect(page.locator('.route-bootstrap')).to_have_count(0)
        expect(page.locator(SELECTOR)).to_have_count(0)
        screen(page,screens/f'resolved-{width}-{int(authorized)}.png' if screens else None)
        flash=page.evaluate('window.__shellFlash')
        print(f'width={width} authorized={authorized} initial visible neutral={neutral}, public DOM mutations={flash_during}, total={flash}, editor API={len(editor_requests)}',flush=True)
        assert neutral and not flash_during and not flash,'Initial editor route inserted public header/footer/intro or lacked neutral loading'
        assert editor_requests and not outside and not errors,(outside,errors)
    finally:
        if gate:gate.release.set()
        state['gate']=None;ctx.close()


def check_styled_public(page,width):
    shell=page.locator('.public-prerender');expect(shell).to_be_visible()
    expect(shell.locator('.site-header')).to_have_count(1);expect(shell.locator('.footer')).to_have_count(1)
    nav=page.get_by_role('navigation',name='Основная навигация');expect(nav).to_be_visible()
    assert nav.locator('a').count()==13
    assert nav.evaluate('el=>el.scrollWidth <= el.clientWidth + 1')
    assert page.locator('body').evaluate('el=>el.scrollWidth')<=width+1
    assert shell.locator('h1').evaluate('el=>parseFloat(getComputedStyle(el).fontSize)')>=36
    assert shell.locator('form input').evaluate('el=>el.getBoundingClientRect().height')>=48
    expect(page.get_by_role('textbox',name='Поиск по архиву')).to_be_visible()
    nav.locator('a').first.focus()
    for _ in range(12):page.keyboard.press('Tab')
    expect(nav.locator('a').last).to_be_focused()
    # Scroll back to top after verifying last link remains keyboard reachable.
    page.evaluate('window.scrollTo(0,0)')


def check_no_js(browser,origin,width,screens):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,java_script_enabled=False)
    page=ctx.new_page()
    try:
        page.goto(origin+'/projects/culture')
        check_styled_public(page,width)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+'/projects/culture')
        screen(page,screens/f'public-no-js-{width}.png' if screens else None)
        page.get_by_role('textbox',name='Поиск по архиву').fill('fixture')
        page.get_by_role('button',name='Найти').click();expect(page).to_have_url(origin+'/materials?q=fixture')
        print(f'PASS styled no-JS shell, native search and keyboard navigation {width}',flush=True)
    finally:ctx.close()


def check_public(browser,origin,state,width,screens):
    ctx,outside,editor_requests=context(browser,origin,width);page=ctx.new_page();gate=None
    try:
        gate=delayed(page,origin,'/projects/culture',state)
        expect(page.locator('#ssr-public-proof')).to_be_visible()
        check_styled_public(page,width)
        screen(page,screens/f'public-held-{width}.png' if screens else None)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+'/projects/culture')
        expect(page.locator('.route-bootstrap')).to_have_count(0)
        gate.release.set()
        expect(page.get_by_role('heading',name=public_smoke.PROJECTS[0]['title'],exact=True)).to_be_visible()
        expect(page.get_by_role('link',name=public_smoke.CARD['title'],exact=True)).to_be_visible()
        expect(page.locator('#ssr-public-proof')).to_have_count(0)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+'/projects/culture')
        expect(page.locator('.site-header')).to_be_visible();expect(page.locator('.footer')).to_have_count(1)
        assert ENTRY not in page.content() and not outside and not editor_requests
        # Direct public hash navigation still resolves after the first mount.
        state['gate']=None
        page.goto(origin+'/#principles',wait_until='domcontentloaded')
        expect(page.locator('#principles')).to_be_visible()
        page.wait_for_function('scrollY > 0')
        assert urlsplit(page.url).fragment=='principles'
        assert not outside and not editor_requests
        print(f'PASS public SSR retained across delayed route and direct hash navigation, width={width}',flush=True)
    finally:
        if gate:gate.release.set()
        state['gate']=None;ctx.close()


def check_public_error(browser,origin,state):
    ctx,outside,editor_requests=context(browser,origin,390);page=ctx.new_page();gate=None
    try:
        gate=delayed(page,origin,'/projects/culture',state,fail=True)
        expect(page.locator('#ssr-public-proof')).to_be_visible()
        check_styled_public(page,390)
        gate.release.set()
        expect(page.get_by_role('alert').filter(has_text='Не удалось загрузить страницу')).to_be_visible()
        expect(page.locator('#ssr-public-proof')).to_be_visible()
        check_styled_public(page,390)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+'/projects/culture')
        expect(page.locator('.route-bootstrap--inline')).to_be_visible()
        state['gate']=None
        page.get_by_role('button',name='Повторить',exact=True).click()
        expect(page.get_by_role('link',name=public_smoke.CARD['title'],exact=True)).to_be_visible()
        expect(page.locator('#ssr-public-proof')).to_have_count(0)
        assert not outside and not editor_requests
        print('PASS failed public lazy route preserves readable SSR/canonical with retry',flush=True)
    finally:
        if gate:gate.release.set()
        state['gate']=None;ctx.close()


def check_error(browser,origin,state,screens):
    ctx,outside,editor_requests=context(browser,origin,390);page=ctx.new_page();gate=None
    try:
        gate=delayed(page,origin,ENTRY,state,fail=True)
        expect(page.get_by_role('status').filter(has_text='Загрузка страницы')).to_be_visible()
        gate.release.set()
        expect(page.get_by_role('alert').filter(has_text='Не удалось загрузить страницу')).to_be_visible()
        expect(page.locator(SELECTOR)).to_have_count(0)
        assert not page.evaluate('window.__shellFlash') and not editor_requests
        screen(page,screens/'chunk-error-390.png' if screens else None)
        state['gate']=None
        page.get_by_role('button',name='Повторить',exact=True).click()
        expect(page.get_by_role('heading',name='Вход в редакцию',exact=True)).to_be_visible()
        assert not page.evaluate('window.__shellFlash') and not outside
        print('PASS initial lazy chunk failure: accessible retry and no leaked public chrome',flush=True)
    finally:
        if gate:gate.release.set()
        state['gate']=None;ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--editor',choices=('0','1'),required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);args=parser.parse_args()
    dist=args.dist.resolve(strict=True);assert (dist/'index.html').is_file() and 1024<=args.port<=65534
    assert all(ENTRY.encode() not in p.read_bytes() for p in dist.rglob('*') if p.is_file() and p.suffix in ('.js','.html'))
    origin=f'https://127.0.0.1:{args.port}';state={'gate':None}
    with TemporaryDirectory(prefix='logos-initial-route-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(dist,origin,state)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        if args.editor=='1':
                            check_editor(browser,origin,state,1280,True,ENTRY,args.screenshots)
                            check_editor(browser,origin,state,390,False,ENTRY+'/drafts/'+public_smoke.UID,args.screenshots)
                            check_error(browser,origin,state,args.screenshots)
                        for width in (390,1151,1280):
                            check_no_js(browser,origin,width,args.screenshots)
                            check_public(browser,origin,state,width,args.screenshots)
                        check_public_error(browser,origin,state)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
