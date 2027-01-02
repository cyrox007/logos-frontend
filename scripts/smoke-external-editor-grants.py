"""Synthetic browser contract for personal Sites grant management; no real secret."""
import argparse, importlib.util, ssl, subprocess
from copy import deepcopy
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import expect,sync_playwright
spec=importlib.util.spec_from_file_location('fixture',Path(__file__).with_name('smoke-editor-catalog.py'))
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
F=fixture.public_smoke;ENTRY=fixture.ENTRY;UID=fixture.UID;OTHER=fixture.OTHER;PERMISSIONS=fixture.PERMISSIONS
API='/api/editor/integrations/sites-grants';KEY='logos_ai_'+'a'*64


def check(browser,origin,width):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,permissions=['clipboard-read','clipboard-write'])
    state={'enabled':False,'actor':UID,'role':'admin','fail':False,'switch_me':0};items={UID:[],OTHER:[]};writes=[];seen=[];errors=[];external=[]
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':
            value={'uid':state['actor'],'role':state['role'],'permissions':PERMISSIONS if state['role']=='admin' else ['read','write']}
            if state['switch_me']:
                state['switch_me']-=1
                if not state['switch_me']:state['actor']=OTHER
            return reply(value)
        if path.startswith(API):
            seen.append((req.method,path,req.headers.get('x-logos-grant-actor')))
            if req.headers.get('x-logos-grant-actor')!=state['actor']:return reply({'code':'authorization_required'},401)
            if state['role']!='admin':return reply({'code':'scope_denied'},403)
            if not state['enabled']:return reply({'detail':'off'},404)
            if req.method=='GET':return reply({'items':deepcopy(items[state['actor']])})
            body=req.post_data_json;writes.append((state['actor'],path,body))
            if path==API:
                assert set(body)=={'mode','hours','confirm'} and body['confirm'] is True
                item={'id':str(uuid4()),'client':'sites-personal','mode':body['mode'],'created_at':'2027-01-02T09:00:00+00:00','expires_at':'2027-01-02T10:00:00+00:00','revoked':False,'expired':False,'calls_remaining':300};items[state['actor']].insert(0,item)
                if state['fail']:state['fail']=False;route.abort();return
                return reply({**item,'token':KEY},201)
            assert body=={'confirm':True};identity=path.split('/')[-2];item=next(i for i in items[state['actor']] if i['id']==identity);item['revoked']=True;return reply(item)
        if path=='/api/editor/settings':return reply({'version':1,'values':{'site_name':'Логос','wordmark':'Логос','seo_title':'Логос','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False}})
        if path=='/api/editor/pages':return reply({'items':[]})
        if path=='/api/editor/settings/entry':return reply({'enabled':False,'path':ENTRY,'version':None})
        return reply({'detail':'fixture unavailable'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
    def section():
        page.get_by_role('tab',name='Редакция',exact=True).click();return page.get_by_role('button',name='Внешний помощник (Sites)',exact=True)
    def open_panel():
        section().click();panel=page.locator('#sites-grant-panel');expect(panel).to_be_visible();return panel
    def issue(panel,mode='drafts'):
        panel.get_by_label('Доступ',exact=True).select_option(mode);panel.get_by_label('Срок действия').select_option('1');panel.get_by_role('checkbox').check();panel.get_by_role('button',name='Выдать доступ').click()
    try:
        page.goto(origin+ENTRY+'/settings');expect(page.get_by_role('heading',name='Настройки сайта')).to_be_visible();section();assert not seen
        panel=open_panel();expect(panel.get_by_text('Подключение пока выключено на сервере.')).to_be_visible();expect(panel.get_by_role('button',name='Выдать доступ')).to_have_count(0);assert not writes
        state['enabled']=True;panel.get_by_role('button',name='Повторить проверку').click();expect(panel.get_by_text('Разрешений пока нет.')).to_be_visible();expect(panel.get_by_role('button',name='Выдать доступ')).to_be_disabled()
        issue(panel);expect(panel.get_by_text('Разрешение выдано.',exact=False)).to_be_visible();assert len(writes)==1 and writes[0][0]==UID and writes[0][2]=={'mode':'drafts','hours':1,'confirm':True};assert KEY not in page.content()
        panel.get_by_role('button',name='Показать ключ').click();expect(panel.get_by_label('Ключ подключения')).to_have_value(KEY)
        assert not page.evaluate('key=>Object.keys(localStorage).some(k=>String(localStorage[k]).includes(key))||Object.keys(sessionStorage).some(k=>String(sessionStorage[k]).includes(key))',KEY)
        page.get_by_role('tab',name='Оформление',exact=True).click();assert KEY not in page.content();panel=open_panel();expect(panel.get_by_text('Чтение и черновики',exact=True)).to_be_visible();expect(panel.get_by_label('Ключ подключения')).to_have_count(0)
        panel.get_by_role('button',name='Отозвать').click();expect(panel.get_by_text('Разрешение отозвано.')).to_be_visible();assert items[UID][0]['revoked'] and len(writes)==2
        state['fail']=True;issue(panel,'read');expect(panel.get_by_text('Ответ потерян.',exact=False)).to_be_visible();expect(panel.get_by_role('button',name='Выдать доступ')).to_be_disabled();panel.get_by_role('button',name='Обновить список').click();expect(panel.get_by_text('Только чтение',exact=True)).to_be_visible();expect(panel.get_by_label('Ключ подключения')).to_have_count(0);panel.get_by_role('button',name='Отозвать').click();expect(panel.get_by_text('Разрешение отозвано.')).to_be_visible()
        # Stale browser owner is not silently replaced after adjacent login.
        state['actor']=OTHER;before=len(writes);issue(panel);expect(panel.get_by_text('Учётная запись или полномочия изменились.',exact=False)).to_be_visible();assert len(writes)==before and KEY not in page.content()
        section().click();panel=open_panel();expect(panel.get_by_text('Разрешений пока нет.')).to_be_visible()
        # Switch after final /me before mutation: frozen A header rejected by B.
        state['actor']=UID;section().click();panel=open_panel();expect(panel.get_by_text('Чтение и черновики',exact=True)).to_be_visible();state['switch_me']=1;before=len(writes);issue(panel);expect(panel.get_by_text('Учётная запись или полномочия изменились.',exact=False)).to_be_visible();assert len(writes)==before and seen[-1][2]==UID
        assert not external and not errors,(external,errors);assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        print(f'PASS AI09 grant UI {width}: off gate, explicit scoped issue, one-time secret, no browser storage, revoke, lost ACK, frozen actor preflight and after-check mismatch')
    finally:ctx.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);a=p.parse_args();origin=f'https://127.0.0.1:{a.port}'
    with TemporaryDirectory(prefix='logos-sites-grants-') as tmp:
        cert,key=str(Path(tmp)/'cert.pem'),str(Path(tmp)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',a.port),F.make_handler(a.dist.resolve(strict=True),origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (320,390,1280):check(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
