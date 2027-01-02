"""M08 built workspace: lazy tabs, private deep link, scroll/keyboard/back/dirty."""
import argparse,importlib.util,ssl,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/researches'
def check(browser,origin,width):
    owner,other,rid,nid=str(uuid4()),str(uuid4()),str(uuid4()),str(uuid4());actor=owner;errors=[];external=[];requests=[];dialogs=[];source=None
    title='Личное исследование fixture';research={'id':rid,'title':title,'initial_intent':'Замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP}
    note={'id':nid,'title':'Корзина fixture','content_format':'text','provenance_kind':None,'status':'trashed','version':2,'updated_at':public_smoke.STAMP}
    ctx=browser.new_context(viewport={'width':width,'height':650},ignore_https_errors=True)
    def intercept(route):
        nonlocal source
        req=route.request;parsed=urlsplit(req.url);path=parsed.path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        requests.append(path)
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        if req.headers.get('x-logos-research-actor')!=actor:reply({'code':'research_actor_mismatch'},409);return
        if actor!=owner:
            if path==API:reply({'items':[],'before':None});return
            reply({},404);return
        if path==API:reply({'items':[{**research,'label':title}],'before':None});return
        if path==API+'/types':reply({'items':[],'next_before':None});return
        if path==API+'/'+rid:reply(research);return
        if path in (API+'/'+rid+'/links',API+'/'+rid+'/methodology'):reply({'research_id':rid,'version':0,'items':[],'last_change':None});return
        if path in (API+'/'+rid+'/link-options',API+'/'+rid+'/sources',API+'/'+rid+'/claims'):reply({'items':[],'before':None});return
        if path=='/api/editor/research-sources':
            if req.method=='GET':reply({'items':[source] if source else [],'before':None});return
            value=req.post_data_json;source={**value,'id':value['uid'],'scope':'research_private','author_id':None,'version':1};del source['uid'];reply(source,201);return
        if path=='/api/editor/notes':reply({'items':[note] if parse_qs(parsed.query).get('status')==['trashed'] else [],'before':None});return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        deep=origin+ENTRY+'?section=research&research='+rid+'&pane=overview';p.goto(deep);expect(p.get_by_label('Название (необязательно)',exact=True)).to_have_value(title)
        nav=p.get_by_role('tablist',name='Разделы исследования');assert nav.get_by_role('tab').count()==6
        for button in nav.get_by_role('tab').all():assert button.evaluate('(x)=>x.getBoundingClientRect().height')>=44
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');assert not any(path in requests for path in (API+'/'+rid+'/methodology',API+'/'+rid+'/links',API+'/'+rid+'/claims',API+'/'+rid+'/sources'))
        overview=p.get_by_label('Обзор',exact=True);overview.fill('Несохранённый обзор');nav.get_by_role('tab',name='Замысел',exact=True).focus();overflow=p.evaluate('document.documentElement.scrollHeight-innerHeight');assert overflow>0;y=min(350,overflow);p.evaluate('(y)=>window.scrollTo({top:y,behavior:"instant"})',y);p.wait_for_function('(y)=>Math.abs(scrollY-y)<5',arg=y)
        p.keyboard.press('ArrowRight');expect(nav.get_by_role('tab',name='Мысли',exact=True)).to_have_attribute('aria-selected','true');expect(p.locator('.research-claims')).to_be_visible();expect(overview).to_be_hidden()
        p.go_back();expect(nav.get_by_role('tab',name='Замысел',exact=True)).to_have_attribute('aria-selected','true');expect(overview).to_have_value('Несохранённый обзор');p.wait_for_function('(y)=>Math.abs(scrollY-y)<8',arg=y);overview.fill('')
        nav.get_by_role('tab',name='Источники',exact=True).click();panel=p.locator('.research-sources');expect(panel).to_be_visible();panel.get_by_text('Источники исследования',exact=True).click();panel.get_by_role('button',name='Создать личный источник').click();panel.get_by_label('Название / описание').fill('Локальный источник')
        nav.get_by_role('tab',name='Мысли',exact=True).click();expect(panel).to_be_hidden();p.go_back();expect(panel).to_be_visible();expect(panel.get_by_label('Название / описание')).to_have_value('Локальный источник')
        n=len(dialogs);p.get_by_role('navigation',name='Разделы редакции').get_by_role('button',name='Заметки').click();expect(panel).to_be_visible();assert len(dialogs)==n+1;expect(panel.get_by_label('Название / описание')).to_have_value('Локальный источник')
        panel.get_by_role('button',name='Сохранить источник').click();expect(panel.get_by_role('heading',name='Локальный источник · версия 1')).to_be_visible()
        p.get_by_role('navigation',name='Разделы редакции').get_by_role('button',name='Источники',exact=True).click();expect(p.get_by_text('Каталог источников',exact=True)).to_be_visible();expect(p.get_by_label('Выбрать источник')).to_contain_text('Локальный источник')
        p.get_by_role('navigation',name='Разделы редакции').get_by_role('button',name='Исследования',exact=True).click();p.get_by_role('link',name='Корзина заметок',exact=True).click();expect(p.get_by_role('button',name=note['title'],exact=False)).to_be_visible()
        list_url=origin+ENTRY+'?section=research';p.goto(list_url);expect(p.get_by_role('button',name=title,exact=False)).to_be_visible()
        p.evaluate("""id=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(!window.cardStarted&&String(args[0]).endsWith('/researches/'+id)){window.cardStarted=true;await new Promise(resolve=>window.releaseCard=resolve)}return r}}""",rid)
        p.get_by_role('button',name=title,exact=False).click();p.wait_for_function('window.cardStarted===true');p.go_back();expect(p.get_by_role('button',name=title,exact=False)).to_be_visible();p.evaluate('window.releaseCard()');p.go_forward();expect(p.get_by_label('Название (необязательно)',exact=True)).to_have_value(title)
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{if(!window.listFailed&&String(args[0]).startsWith('/api/editor/researches?')){window.listFailed=true;return new Response('{}',{status:503,headers:{'Content-Type':'application/json'}})}return f(...args)}}""")
        p.go_back();expect(p.get_by_role('alert')).to_contain_text('Не удалось получить подтверждение');expect(p.get_by_text(title,exact=True)).to_have_count(0)
        p.get_by_role('button',name='Обновить',exact=True).click();expect(p.get_by_role('button',name=title,exact=False)).to_be_visible()
        p.get_by_role('button',name=title,exact=False).click();expect(p.get_by_label('Название (необязательно)',exact=True)).to_have_value(title)
        second=ctx.new_page();second.goto(deep);expect(second.get_by_label('Название (необязательно)',exact=True)).to_have_value(title)
        nav2=second.get_by_role('tablist',name='Разделы исследования');nav2.get_by_role('tab',name='Мысли',exact=True).click();expect(second.locator('.research-claims')).to_be_visible()
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(!window.listStarted&&String(args[0]).startsWith('/api/editor/researches?')){window.listStarted=true;await new Promise(resolve=>window.releaseList=resolve)}return r}}""")
        p.get_by_role('button',name='К списку',exact=True).click();p.wait_for_function('window.listStarted===true');expect(p.get_by_text(title,exact=True)).to_have_count(0)
        actor=other;p.evaluate('window.releaseList()');expect(p.locator('.research')).not_to_be_visible();expect(p.get_by_text(title,exact=True)).to_have_count(0)
        nav2.get_by_role('tab',name='Замысел',exact=True).click();expect(second.locator('.research')).not_to_be_visible();expect(second.get_by_text(title,exact=True)).to_have_count(0);second.close()
        p.goto(deep);expect(p.get_by_role('alert')).to_contain_text('Исследование не найдено');expect(p.get_by_text(title,exact=True)).to_have_count(0)
        assert not errors and not external,(errors,external);print(f'M08 HTTPS Chromium {width}: lazy tabs, keyboard/back, retained scroll+dirty, catalogue/trash, mounted and deep-link ACL PASS')
    finally:ctx.close()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-workspace-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
