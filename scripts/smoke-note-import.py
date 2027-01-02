"""M13.1 strict built-editor browser fixture: preview, receipt replay, conflict, actor."""
import argparse,importlib.util,ssl,subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';ROOT='/api/editor/note-imports'

def check(browser,origin,width):
    owner,other=str(uuid4()),str(uuid4());actor=owner;error=[];external=[];writes=[];previews=[];receipt=None;original=None;damaged=width==390;conflict=False;dialogs=[];approve=False
    data=b'<p>Exact original</p>' if width==390 else 'Точный исходник\r\nСинтетика'.encode();name='original.html' if width==390 else 'original.txt';digest=sha256(data).hexdigest();document='fixture-document-'+str(width)
    ctx=browser.new_context(viewport={'width':width,'height':930},ignore_https_errors=True,accept_downloads=True)
    def intercept(route):
        nonlocal receipt,original,damaged
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path=='/api/editor/notes':reply({'items':[],'before':None});return
        if path==ROOT+'/preview':
            value=req.post_data_json;previews.append(value);same=receipt is not None and value['source_sha256']==receipt['source_sha256'];state='already_imported' if same else 'target_conflict' if conflict else 'update' if receipt else 'new'
            reply({'state':state,'preview_token':'a'*64,'source_sha256':value['source_sha256'],'original_size':len(value['original'].encode()),'format':value['format'],'policy_version':1,'note_id':receipt['note_id'] if receipt else None,'applied_version':1 if receipt else None,'current_version':2 if conflict else 1 if receipt else None,'current_status':'active' if receipt else None,'receipt':receipt if same else None});return
        if path==ROOT+'/commit':
            value=req.post_data_json;writes.append(value)
            if conflict:reply({},409);return
            if receipt is None:
                original=value['original'];receipt={'receipt_id':value['uid'],'note_id':value['uid'],'source_revision':value['source_revision'],'source_sha256':value['source_sha256'],'source_format':value['format'],'original_size':len(original.encode()),'target_version':1,'current_version':1,'current_status':'active','policy_version':1}
                if damaged:damaged=False;reply({},201);return
                reply(receipt,201);return
            assert writes[0]==value;reply(receipt);return
        if receipt and path==ROOT+'/'+receipt['receipt_id']:reply(receipt);return
        if receipt and path==ROOT+'/'+receipt['receipt_id']+'/original':reply({'source_sha256':receipt['source_sha256'],'source_format':receipt['source_format'],'original_size':receipt['original_size'],'original':original});return
        if path==ROOT:reply({'items':[dict(receipt,provider='local',document_key=document,tab_key='main',logical_role='notes')] if receipt else [],'before':None});return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:error.append(str(e)));p.on('dialog',lambda d:(dialogs.append(d.type),d.accept() if approve else d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=notes');panel=p.locator('.note-import');panel.get_by_text('Импорт исходной заметки (TXT / HTML / Markdown)',exact=True).click();expect(panel.locator('input[type=file]')).to_be_enabled()
        def prepare(content):
            panel.locator('input[type=file]').set_input_files({'name':name,'mimeType':'text/html' if name.endswith('html') else 'text/plain','buffer':content});expect(panel.get_by_text(name,exact=False)).to_be_visible();panel.get_by_label('Постоянный ключ документа').fill(document);panel.get_by_role('button',name='Проверить без сохранения').click()
        prepare(data);expect(panel.get_by_text('Будет создана одна новая личная заметка.',exact=True)).to_be_visible();assert not writes and previews[-1]['source_sha256']==digest and previews[-1]['original'].encode()==data
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        p.get_by_role('navigation',name='Разделы редакции').get_by_role('button',name='Исследования').click();assert dialogs;expect(panel.get_by_label('Постоянный ключ документа')).to_have_value(document)
        panel.get_by_role('button',name='Подтвердить импорт заметки').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить точный импорт')).to_be_visible();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_have_count(0);panel.get_by_role('button',name='Проверить и повторить точный импорт').click()
        expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(writes)==(2 if width==390 else 1)
        with p.expect_download() as downloaded:panel.get_by_role('button',name='Скачать исходный UTF-8').click()
        assert downloaded.value.path().read_bytes()==data
        panel.get_by_role('button',name='Следующий импорт').click();prepare(data);expect(panel.get_by_text('Эта точная редакция уже импортирована.',exact=False)).to_be_visible();panel.get_by_role('button',name='Открыть найденную квитанцию').click();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(writes)==(2 if width==390 else 1)
        panel.get_by_role('button',name='Следующий импорт').click();prepare(data+b' new');expect(panel.get_by_text('Будет добавлена новая редакция',exact=False)).to_be_visible();conflict=True;panel.get_by_role('button',name='Подтвердить импорт заметки').click();expect(panel.get_by_role('alert')).to_contain_text('Сохранение отклонено');expect(panel.get_by_label('Постоянный ключ документа')).to_have_value(document);panel.get_by_role('button',name='Проверить без сохранения').click();expect(panel.get_by_text('Текущая заметка изменена вручную',exact=False)).to_be_visible()
        approve=True;panel.get_by_role('button',name='Отменить подготовку').click();approve=False
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0])==='/api/editor/note-imports'){const j=r.json.bind(r);r.json=async()=>{const value=await j();window.historyBody=true;await new Promise(resolve=>window.releaseHistory=resolve);return value}}return r}}""");panel.get_by_role('button',name='История импорта').click();p.wait_for_function('window.historyBody===true');expect(panel.get_by_role('list',name='История импорта заметок')).to_have_count(0);actor=other;p.evaluate('window.releaseHistory()');expect(panel).not_to_be_visible();assert document not in p.locator('body').inner_text() and not error and not external,(error,external)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');print(f'M13.1 HTTPS Chromium {width}: exact original SHA, dry preview, dirty guard, byte download, replay, conflict, delayed actor PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-note-import-') as work:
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
