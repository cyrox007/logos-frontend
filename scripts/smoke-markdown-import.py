"""M13.2 built-editor fixture: diagnostic, exact conversion hash, immutable receipt, actor."""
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
    owner,other=str(uuid4()),str(uuid4());actor=owner;error=[];external=[];writes=[];previews=[];receipt=None;wrong_preview=width==360;wrong_receipt=width in (390,1280);dialogs=[]
    raw='# Heading {#start}\n\nText [^a].\n\n| A | B |\n|---|---|\n| x | y |\n\n[^a]: Note.\n';data=raw.encode();digest=sha256(data).hexdigest();html='<h2 id="start">Heading</h2><p id="md-ref-1">Text <sup><a href="#md-note-1">[1]</a></sup>.</p><table data-logos-block="table"><thead><tr><th>A</th><th>B</th></tr></thead><tbody><tr><td>x</td><td>y</td></tr></tbody></table><ol><li id="md-note-1"><p>Note. <a href="#md-ref-1">↩</a></p></li></ol>'
    manifest={'parser':'markdown-it-py/4.4.0+mdit-py-plugins/0.8.0','policy_version':2,'sha256':sha256(html.encode()).hexdigest(),'counts':{'headings':1,'tables':1,'table_cells':4,'footnotes':1,'footnote_refs':1,'links':0,'code_blocks':0,'paragraphs':2,'lists':0,'quotes':0},'heading_shift':1}
    ctx=browser.new_context(viewport={'width':width,'height':930},ignore_https_errors=True,accept_downloads=True)
    def intercept(route):
        nonlocal receipt,wrong_preview,wrong_receipt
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
            value=req.post_data_json;previews.append(value)
            if value['original'].startswith('!['):reply({'code':'markdown_unsupported','reason':'image','line':1},422);return
            conversion={**manifest,'html':html}
            if wrong_preview:wrong_preview=False;conversion['sha256']='0'*64
            reply({'state':'already_imported' if receipt else 'new','preview_token':'a'*64,'source_sha256':digest,'original_size':len(data),'format':'markdown','policy_version':2,'note_id':receipt['note_id'] if receipt else None,'applied_version':1 if receipt else None,'current_version':1 if receipt else None,'current_status':'active' if receipt else None,'receipt':receipt,'conversion':conversion});return
        if path==ROOT+'/commit':
            value=req.post_data_json;writes.append(value)
            if receipt is None:
                receipt={'receipt_id':value['uid'],'note_id':value['uid'],'source_revision':value['source_revision'],'source_sha256':digest,'source_format':'markdown','original_size':len(data),'target_version':1,'current_version':1,'current_status':'active','policy_version':2,'conversion':manifest}
                if wrong_receipt:
                    wrong_receipt=False;reply({**receipt,'conversion':{**manifest,'sha256':'0'*64}},201);return
                reply(receipt,201);return
            assert writes[0]==value;reply(receipt);return
        if receipt and path==ROOT+'/'+receipt['receipt_id']+'/original':reply({'source_sha256':digest,'source_format':'markdown','original_size':len(data),'original':raw});return
        if receipt and path==ROOT+'/'+receipt['receipt_id']:reply(receipt);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:error.append(str(e)));p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=notes');panel=p.locator('.note-import');panel.get_by_text('Импорт исходной заметки (TXT / HTML / Markdown)',exact=True).click();expect(panel.locator('input[type=file]')).to_be_enabled()
        def prepare(content,filename):
            panel.locator('input[type=file]').set_input_files({'name':filename,'mimeType':'text/markdown','buffer':content});expect(panel.get_by_text(filename,exact=False)).to_be_visible();panel.get_by_label('Постоянный ключ документа').fill('md-fixture');panel.get_by_role('button',name='Проверить без сохранения').click()
        prepare(b'![image](https://example.test/x)','bad.md');expect(panel.get_by_role('alert')).to_contain_text('Иллюстрации будут поддерживаться отдельным этапом. Строка 1.');assert not writes
        prepare(data,'source.md')
        if width==360:
            expect(panel.get_by_role('alert')).to_be_visible();expect(panel.get_by_role('button',name='Подтвердить импорт заметки')).to_have_count(0);panel.get_by_role('button',name='Проверить без сохранения').click()
        expect(panel.get_by_text('Будет создана одна новая личная заметка.',exact=True)).to_be_visible();conversion=panel.get_by_role('region',name='Преобразование Markdown');expect(conversion).to_contain_text('заголовки — 1; таблицы — 1; сноски — 1');expect(conversion.locator('pre')).to_have_text(html);expect(conversion.locator('table')).to_have_count(0);assert previews[-1]['source_sha256']==digest and previews[-1]['original']==raw
        panel.get_by_role('button',name='Подтвердить импорт заметки').click()
        if width in (390,1280):
            expect(panel.get_by_role('button',name='Проверить и повторить точный импорт')).to_be_visible();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_have_count(0);panel.get_by_role('button',name='Проверить и повторить точный импорт').click()
        expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(writes)==(2 if width in (390,1280) else 1)
        with p.expect_download() as downloaded:panel.get_by_role('button',name='Скачать исходный UTF-8').click()
        assert downloaded.value.path().read_bytes()==data
        panel.get_by_role('button',name='Следующий импорт').click();p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0])==='/api/editor/note-imports/preview'){const j=r.json.bind(r);r.json=async()=>{const value=await j();window.previewBody=true;await new Promise(resolve=>window.releasePreview=resolve);return value}}return r}}""");prepare(data,'source.md');p.wait_for_function('window.previewBody===true');expect(panel.get_by_role('region',name='Преобразование Markdown')).to_have_count(0);actor=other;p.evaluate('window.releasePreview()');expect(panel).not_to_be_visible();assert 'md-fixture' not in p.locator('body').inner_text() and not error and not external,(error,external)
        print(f'M13.2 HTTPS Chromium {width}: explicit diagnostics, verified inert conversion, damaged hash refusal, byte original, delayed actor PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-markdown-import-') as work:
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
