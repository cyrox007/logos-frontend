"""M06 actual built editor browser; synthetic HTTP fixture, server ACL tested separately in PG."""
import argparse,importlib.util,ssl,subprocess
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/researches';SOURCES='/api/editor/research-sources'
PNG=b64decode('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGM0T+VhIAUwkaR6VMOohiGlAQA1iQDIATBIwgAAAABJRU5ErkJggg==')

def check(browser,origin,width):
    owner,other,rid,nid=str(uuid4()),str(uuid4()),str(uuid4()),str(uuid4());actor=owner;errors=[];external=[];writes=[];damage=width==390;source=None;use=None;files={};source_history={};use_history={}
    research={'id':rid,'title':'M06 fixture','initial_intent':'Замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP}
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,accept_downloads=True)
    def intercept(route):
        nonlocal damage,source,use
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path==API:reply({'items':[{**research,'label':research['title']}],'before':None});return
        if path==API+'/types':reply({'items':[],'next_before':None});return
        if path==API+'/'+rid:reply(research);return
        if path==API+'/'+rid+'/links' or path==API+'/'+rid+'/methodology':reply({'research_id':rid,'version':0,'items':[],'last_change':None});return
        if path==API+'/'+rid+'/link-options':reply({'items':[],'before':None});return
        if path=='/api/editor/notes':reply({'items':[{'id':nid,'title':'Fixture note'}],'before':None});return
        if path==SOURCES:
            if req.method=='GET':reply({'items':[source] if source else [],'before':None});return
            value=req.post_data_json;writes.append(value)
            if source is None:
                source={**value,'id':value['uid'],'scope':'research_private','version':1,'author_id':None};del source['uid']
                if damage:damage=False;reply({},201);return
                reply(source,201);return
            assert writes[0]==value;reply(source);return
        if source and path.startswith(SOURCES+'/'+source['id']+'/history/'):
            reply(source_history[int(path.rsplit('/',1)[1])]);return
        if source and path==SOURCES+'/'+source['id']:
            if req.method=='PUT':
                value=req.post_data_json;expected=value.pop('expected_version');
                if expected!=source['version']:reply({},409);return
                source={**source,**value,'version':source['version']+1};source_history[source['version']]=dict(source)
            reply(source);return
        if path==API+'/'+rid+'/sources':
            if req.method=='GET':reply({'items':[use] if use else [],'before':None});return
            value=req.post_data_json;use={**value,'research_id':rid,'id':value['uid'],'source_snapshot':dict(source),'version':1};del use['uid'];reply(use,201);return
        if use and path.startswith(API+'/'+rid+'/sources/'+use['id']+'/history/'):
            value=use_history.get(int(path.rsplit('/',1)[1]));reply(value if value else {},200 if value else 404);return
        if use and path==API+'/'+rid+'/sources/'+use['id']:
            value=req.post_data_json;expected=value.pop('expected_version');
            if research['status']=='archived' or expected!=use['version']:reply({},409);return
            use={**use,**value,'version':use['version']+1};use_history[use['version']]=dict(use);reply(use);return
        if path.startswith('/api/editor/research-media/'):
            parts=path.split('/');parent='/'.join(parts[:6]);key=parts[6] if len(parts)>6 else None
            if key is None:reply({'items':[v for (path_,_),v in files.items() if path_==parent]});return
            if req.method=='PUT':
                value={'id':key,'name':req.headers['x-logos-filename'],'mime_type':req.headers['content-type'],'size_bytes':len(PNG),'sha256':sha256(PNG).hexdigest()};files[parent,key]=value;reply(value);return
            route.fulfill(status=200,body=PNG,headers={'Content-Type':'application/octet-stream','Cache-Control':'no-store'});return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));dialogs=[];p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=research');p.get_by_role('button',name=research['title'],exact=False).click();p.get_by_role('tab',name='Источники',exact=True).click();panel=p.locator('.research-sources');expect(panel.get_by_role('heading',name='Источники и проверка свидетельств')).to_be_visible();panel.get_by_text('Источники исследования',exact=True).click()
        panel.get_by_role('button',name='Создать личный источник').click();panel.get_by_label('Название / описание').fill('Личный источник');panel.get_by_label('Вид источника').select_option('game')
        p.get_by_role('button',name='К списку',exact=True).click();assert dialogs
        expect(panel.get_by_label('Название / описание')).to_have_value('Личный источник')
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        panel.get_by_role('button',name='Сохранить источник').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible();expect(panel.get_by_label('Название / описание')).to_have_value('Личный источник');panel.get_by_role('button',name='Проверить и повторить запрос').click();expect(panel.get_by_role('button',name='Проверить и повторить запрос')).to_have_count(0);assert len(writes)==2 and writes[0]==writes[1]
        expect(panel.get_by_role('heading',name='Личный источник · версия 1')).to_be_visible()
        panel.get_by_role('button',name='Добавить свидетельство').click();panel.get_by_label('Тип локатора').select_option('game');panel.get_by_label('ID строки').fill('R42');panel.get_by_label('Проверка',exact=True).select_option('pending');panel.get_by_label('Связанная собственная заметка (необязательно)').select_option(nid);panel.get_by_role('button',name='Сохранить свидетельство').click()
        panel.get_by_role('button',name='Открыть свидетельство').click();panel.get_by_label('Проверка',exact=True).select_option('verified');panel.get_by_label('Комментарий к проверке').fill('Проверено вручную');panel.get_by_role('button',name='Сохранить свидетельство').click();expect(panel.get_by_text('Личный источник · версия 1 · Проверено',exact=False)).to_be_visible()
        panel.get_by_role('button',name='Редактировать источник').click();panel.get_by_label('Издание',exact=True).fill('Издание 2');panel.get_by_role('button',name='Сохранить источник').click();expect(panel.get_by_role('heading',name='Личный источник · версия 2')).to_be_visible();assert use['source_version']==1 and use['source_snapshot']['edition']==''
        panel.get_by_role('button',name='Редактировать источник').click();panel.get_by_label('Издание',exact=True).fill('Мой ввод');source={**source,'edition':'Конкурент','version':3};source_history[3]=dict(source)
        panel.get_by_role('button',name='Сохранить источник').click();expect(panel.get_by_text('Запись изменена. Актуальная версия 3. Ваш ввод сохранён.')).to_be_visible();expect(panel.get_by_label('Издание',exact=True)).to_have_value('Мой ввод');expect(panel.get_by_role('button',name='Проверить и повторить запрос')).to_have_count(0)
        panel.get_by_role('button',name='Продолжить с моим вводом').click();panel.get_by_role('button',name='Сохранить источник').click();expect(panel.get_by_role('heading',name='Личный источник · версия 4')).to_be_visible()
        panel.get_by_role('button',name='Открыть свидетельство').click();panel.get_by_label('Комментарий к проверке').fill('Мой комментарий');use={**use,'verification_note':'Конкурент','version':3};use_history[3]=dict(use)
        panel.get_by_role('button',name='Сохранить свидетельство').click();expect(panel.get_by_text('Запись изменена. Актуальная версия 3. Ваш ввод сохранён.')).to_be_visible();expect(panel.get_by_label('Комментарий к проверке')).to_have_value('Мой комментарий')
        panel.get_by_role('button',name='Продолжить с моим вводом').click();panel.get_by_role('button',name='Сохранить свидетельство').click();expect(panel.get_by_role('button',name='Открыть свидетельство')).to_be_enabled();assert use['version']==4 and use['verification_note']=='Мой комментарий'
        panel.get_by_role('button',name='Открыть свидетельство').click();panel.get_by_label('Комментарий к проверке').fill('Ввод до архива');research['status']='archived'
        panel.get_by_role('button',name='Сохранить свидетельство').click();expect(panel.get_by_text('Исследование переведено в архив.',exact=False)).to_be_visible();expect(panel.get_by_label('Комментарий к проверке')).to_have_value('Ввод до архива');expect(panel.get_by_role('button',name='Проверить и повторить запрос')).to_have_count(0);assert use['version']==4
        research['status']='idea';panel.get_by_role('button',name='Проверить состояние исследования').click();expect(panel.get_by_label('Комментарий к проверке')).to_be_enabled();panel.get_by_role('button',name='Сохранить свидетельство').click();expect(panel.get_by_role('button',name='Открыть свидетельство')).to_be_enabled();assert use['version']==5 and use['verification_note']=='Ввод до архива'
        filepanel=panel.locator('.private-files').first;filepanel.get_by_text('Приватные вложения',exact=True).click();expect(filepanel.locator('input[type=file]')).to_be_enabled();filepanel.locator('input[type=file]').set_input_files({'name':'test.png','mimeType':'image/png','buffer':PNG});filepanel.get_by_role('button',name='Сохранить вложение').click();expect(filepanel.get_by_role('button',name='Скачать test.png')).to_be_visible()
        with p.expect_download() as downloaded:filepanel.get_by_role('button',name='Скачать test.png').click()
        assert downloaded.value.suggested_filename=='test.png'
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        downloads=[];p.on('download',lambda d:downloads.append(d.suggested_filename))
        p.evaluate("()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0]).includes('/research-media/source/')&&String(args[0]).split('/').length===7){const read=r.arrayBuffer.bind(r);r.arrayBuffer=async()=>{window.bodyStarted=true;await new Promise(resolve=>window.releaseBody=resolve);return read()}}return r}}")
        filepanel.get_by_role('button',name='Скачать test.png').click();p.wait_for_function('window.bodyStarted===true');actor=other;p.evaluate('window.releaseBody()');expect(panel).not_to_be_visible();assert not downloads
        assert not errors and not external,(errors,external)
        print(f'M06 HTTPS Chromium {width}: dirty, exact replay, typed evidence/version pin, private upload+SHA download, actor isolation PASS')
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-sources-') as work:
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
