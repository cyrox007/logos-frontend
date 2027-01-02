"""Real built frontend / configured hosted-shell route, synthetic loopback HTTPS only."""
import argparse
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec); spec.loader.exec_module(public_smoke)
ENTRY='/workspace-fixture'
UID=public_smoke.UID

def check(origin, editor, observed):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        try:
            for width in (390,1280):
                ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
                errors=[]; outside=[]; editor_requests=[]; authorized=False
                draft={'publication_id':UID,'version':1,'state_version':0,'published_version':None,'status':'draft','category_id':public_smoke.CATEGORY['id'],'title':'Учебная глава','content':'<p>Текст стенда</p>','cover_asset_id':None,'metadata':None}
                def handle(route):
                    nonlocal authorized
                    req=route.request; path=urlsplit(req.url).path
                    if not req.url.startswith(origin+'/'): outside.append(req.url);route.abort();return
                    if not path.startswith('/api/editor/'): route.continue_();return
                    editor_requests.append((req.method,path))
                    if not authorized: route.continue_();return
                    def reply(data,status=200): route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
                    if path=='/api/editor/materials':
                        query=parse_qs(urlsplit(req.url).query);direct=query.get('scope')==['direct'];category=query.get('category_id',[None])[0];reply({'items':[{'publication_id':UID,'title':'Учебная глава','version':1,'updated_at':public_smoke.STAMP,'status':'draft',**({'category_id':draft['category_id']} if direct else {})}] if not direct or draft['category_id']==category else [],'next_before':None})
                    elif path=='/api/editor/categories':reply({'items':[public_smoke.CATEGORY]})
                    elif path=='/api/editor/me':reply({'uid':UID,'role':'admin','permissions':['read','write','publish','category','users']})
                    elif path=='/api/editor/drafts/'+UID:reply(draft)
                    elif path=='/api/editor/drafts/'+UID+'/workflow':reply({'publication_id':UID,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
                    elif path=='/api/editor/registry/collections':reply({'items':[],'next_before':None})
                    elif path=='/api/editor/session/qr/preview' and req.method=='POST':
                        assert req.post_data_json=={'id':UID}; reply({'code':'123456'})
                    elif path.startswith('/api/editor/registry/') or path.startswith('/api/editor/media'):reply({'items':[],'next_before':None})
                    else:reply({'detail':'Synthetic boundary'},401)
                ctx.route('**/*',handle); page=ctx.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)))
                try:
                    page.goto(origin+'/',wait_until='domcontentloaded');expect(page.get_by_text(public_smoke.CATEGORY['title'],exact=True).first).to_be_visible()
                    assert ENTRY not in page.content(); assert not editor_requests
                    for old in ('/editor','/editor/drafts/'+UID,'/editor/collections'):
                        response=page.goto(origin+old,wait_until='domcontentloaded');assert response.status==404
                        expect(page.get_by_role('heading',name='Страница не найдена',exact=True)).to_be_visible(); assert urlsplit(page.url).path==old
                        expect(page.locator('#editor-login')).to_have_count(0)
                    assert not editor_requests
                    for path in (ENTRY,ENTRY+'/drafts/'+UID):
                        page.goto(origin+path,wait_until='domcontentloaded')
                        if editor:
                            expect(page.get_by_role('heading',name='Вход в редакцию',exact=True)).to_be_visible(); expect(page.locator('#editor-login')).to_be_visible()
                            expect(page.locator('meta[name="robots"][content="noindex, nofollow"]')).to_have_count(1)
                        else:
                            expect(page.get_by_role('heading',name='Страница не найдена',exact=True)).to_be_visible();expect(page.locator('#editor-login')).to_have_count(0)
                        assert urlsplit(page.url).path==path
                    if editor:
                        assert ('GET','/api/editor/materials') in editor_requests and ('GET','/api/editor/drafts/'+UID) in editor_requests
                        authorized=True
                        page.goto(origin+ENTRY,wait_until='domcontentloaded')
                        expect(page.get_by_role('link',name='Спецпроекты и курсы',exact=True)).to_have_count(0)
                        page.get_by_role('link',name='Новый раздел',exact=True).click();page.get_by_role('tab',name='Настройки',exact=True).click()
                        link=page.get_by_role('link',name='Спецпроекты и курсы',exact=True);expect(link).to_have_attribute('href',ENTRY+'/collections');link.click()
                        expect(page.get_by_role('heading',name='Спецпроекты и курсы',exact=True)).to_be_visible()
                        assert urlsplit(page.url).path==ENTRY+'/collections'
                        page.reload(wait_until='domcontentloaded');expect(page.get_by_role('heading',name='Спецпроекты и курсы',exact=True)).to_be_visible()
                        expect(page.get_by_role('link',name='К каталогу',exact=True)).to_have_attribute('href',ENTRY)
                        page.goto(origin+ENTRY+'#qr='+UID,wait_until='domcontentloaded')
                        expect(page.get_by_text('Подтвердить вход в Логос',exact=True)).to_be_visible();expect(page.get_by_text('123456',exact=True)).to_be_visible()
                        expect(page.get_by_role('link',name='К редакции',exact=True)).to_have_attribute('href',ENTRY)
                        assert ('POST','/api/editor/session/qr/preview') in editor_requests
                    else: assert not editor_requests
                    assert not errors,errors; assert not outside,outside
                    print(f'PASS configured editor={int(editor)} width={width}: old 404, direct and deep path, no public editor API, named link/reload and QR where enabled')
                finally:ctx.close()
        finally:browser.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--editor',choices=('0','1'),required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args()
    dist=args.dist.resolve(strict=True);assert (dist/'index.html').is_file() and 1024<=args.port<=65534
    assert all(ENTRY.encode() not in p.read_bytes() for p in dist.rglob('*') if p.is_file() and p.suffix in ('.js','.html'))
    origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-entry-smoke-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        observed=[];handler=public_smoke.make_handler(dist,origin,observed,editor_entry=ENTRY)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:check(origin,args.editor=='1',observed)
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
