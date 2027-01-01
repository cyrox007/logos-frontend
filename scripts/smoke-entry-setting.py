"""Real built editor UI: dynamic entry settings with synthetic same-origin HTTPS."""
import argparse
import importlib.util
import json
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
OLD='/workspace-old-fixture'; NEW='/workspace-new-fixture'; OTHER='/workspace-other-fixture'
API='/api/editor/settings/entry'


def run(browser,origin,dist,state,width):
    seen=[];pending=[];errors=[]
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):return route.abort()
        if not path.startswith('/api/editor/'):return route.continue_()
        seen.append((req.method,path))
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        role=state['role'];admin=role=='admin'
        if path=='/api/editor/me':return reply({'uid':public_smoke.UID,'role':role,'permissions':['read','users','audit'] if admin else ['read','write']})
        if not admin:return reply({'detail':'Нет прав'},403)
        if path==API:
            if req.method=='GET':return reply({'enabled':state['enabled'],'path':state['path'],'version':state['version']})
            if req.method=='PUT':pending.append((route,req.post_data_json));return
        if path=='/api/editor/settings':return reply({'version':1,'values':{'site_name':'Логос','wordmark':'Логос','seo_title':'Логос','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False}})
        if path=='/api/editor/pages':return reply({'items':[]})
        return reply({'detail':'Нет маршрута'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    def open_tab(name):page.get_by_role('tab',name=name,exact=True).click()
    def settings():
        open_tab('Адрес входа')
        expect(page.get_by_role('heading',name='Адрес входа редакции')).to_be_visible()
        expect(page.get_by_text('Действующий путь:')).to_be_visible()
    field=lambda:page.get_by_label('Новый адрес',exact=True)
    confirm=lambda:page.get_by_label('Подтверждаю: прежний адрес перестанет работать, новый нужно сохранить.',exact=True)
    save=lambda:page.get_by_role('button',name='Изменить адрес входа',exact=True)
    retry=lambda:page.get_by_role('button',name='Повторно запросить адрес',exact=True)
    def prepare(value):field().fill(value);confirm().check()
    def submit():
        save().click();expect(page.get_by_role('button',name='Сохраняем адрес…',exact=True)).to_be_disabled()
        assert len(pending)==1
        return pending.pop()
    try:
        state.update(path=OLD,version=None,enabled=False,role='admin')
        page.goto(origin+OLD+'/settings');settings()
        expect(page.get_by_text('Изменение из панели пока недоступно:',exact=False)).to_be_visible();expect(save()).to_have_count(0)
        state.update(enabled=True,version=1)
        page.reload();settings();expect(field()).to_have_value(OLD)
        for invalid in ('/catalog','/logos-editor-assets','//outside.invalid','/nested/path'):
            prepare(invalid);expect(save()).to_be_disabled()
        field().fill(NEW);expect(confirm()).not_to_be_checked();expect(save()).to_be_disabled();confirm().check();expect(save()).to_be_enabled()
        site=page.get_by_label('Название сайта',exact=True)
        open_tab('Оформление');site.fill('Несохранённое изменение');open_tab('Адрес входа');expect(save()).to_be_disabled();expect(page.get_by_text('Сначала сохраните другие изменения на этой странице.')).to_be_visible()
        open_tab('Оформление');site.fill('Логос');open_tab('Адрес входа');expect(save()).to_be_enabled()
        route,payload=submit();assert payload=={'path':NEW,'expected_version':1,'confirm':True}
        open_tab('Оформление');expect(site).to_be_visible();expect(site).to_be_disabled();open_tab('Адрес входа')
        # Conflicting update from a second tab: no navigation until explicitly requested.
        state.update(path=OTHER,version=2);route.fulfill(status=409,json={'detail':'Адрес изменился'})
        expect(retry()).to_be_visible();expect(page).to_have_url(origin+OLD+'/settings')
        retry().click();settings();expect(field()).to_have_value(OTHER)
        page.get_by_role('button',name='Перейти к действующему адресу',exact=True).click()
        expect(page).to_have_url(origin+OTHER+'/settings');settings();expect(field()).to_have_value(OTHER)
        # Successful HTTP alone is insufficient if path/version differs from submitted.
        prepare(NEW);route,payload=submit();route.fulfill(status=200,json={'enabled':True,'path':'/wrong-fixture','version':3})
        expect(retry()).to_be_visible();expect(page).to_have_url(origin+OTHER+'/settings')
        retry().click();settings();prepare(NEW);route,payload=submit();assert payload=={'path':NEW,'expected_version':2,'confirm':True}
        state.update(path=NEW,version=3);route.fulfill(status=200,json={'enabled':True,'path':NEW,'version':3})
        expect(page).to_have_url(origin+NEW+'/settings');settings();expect(field()).to_have_value(NEW)
        assert page.request.get(origin+OTHER+'/settings',max_redirects=0).status==404
        assert page.request.get(origin+OLD+'/settings',max_redirects=0).status==404
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        # Terminal authentication/authorization denial clears stale path and shows actionable feedback without navigation.
        for status,message in ((401,'Сеанс редакции истёк.'),(403,'Недостаточно прав для изменения адреса.')):
            prepare(OTHER);route,payload=submit();route.fulfill(status=status,json={'detail':'Стендовый отказ доступа'})
            expect(page.get_by_role('alert')).to_contain_text(message);expect(field()).to_have_count(0);expect(save()).to_have_count(0);expect(page).to_have_url(origin+NEW+'/settings');assert state['path']==NEW and state['version']==3
            # A fresh request in the synthetic still-admin session returns only the current authoritative path.
            page.reload();settings();expect(field()).to_have_value(NEW)
        assert not errors,errors
        state.update(role='editor');before=len(seen);page.reload();expect(page.get_by_text('Нет прав',exact=True)).to_be_visible()
        expect(page.get_by_role('heading',name='Адрес входа редакции')).to_have_count(0)
        assert not any(path==API for _,path in seen[before:])
        print(f'PASS width={width}: static gate, role, confirm/validation, unsaved edits, in-flight lock, stale/malformed response, full new-entry navigation, old404, terminal 401/403 explicit feedback')
    finally:ctx.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);a=p.parse_args()
    dist=a.dist.resolve(strict=True);origin=f'https://127.0.0.1:{a.port}';state={'path':OLD,'version':1,'enabled':True,'role':'admin'}
    base=public_smoke.make_handler(dist,origin,[])
    class Handler(base):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path in tuple(x+'/settings' for x in (OLD,NEW,OTHER)):
                current=path==state['path']+'/settings'; marker=state['path'] if current else ''
                html=(dist/'index.html').read_text().replace('</head>',f'<meta name="logos-editor-entry-path" content="{marker}"></head>',1).encode()
                self.send_response(200 if current else 404);self.send_header('Content-Type','text/html');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(html)));self.end_headers();self.wfile.write(html);return
            super().do_GET()
    with TemporaryDirectory(prefix='logos-entry-setting-') as tmp:
        cert,key=str(Path(tmp)/'cert.pem'),str(Path(tmp)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',a.port),Handler) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (390,1280):run(browser,origin,dist,state,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
