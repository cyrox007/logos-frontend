"""M13.5.7: private DOCX note binary frame and receipt browser contract."""
import argparse,importlib.util,io,json,ssl,subprocess,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('pack',Path(__file__).with_name('smoke-note-package.py'));pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
ROOT=pack.ROOT;ENTRY=pack.ENTRY;MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document';sha=pack.sha;js=pack.js

def kit(base,marker):
    base.mkdir();(base/'units').mkdir();folder=base/'units/native';folder.mkdir()
    native=io.BytesIO()
    with zipfile.ZipFile(native,'w') as archive:
        archive.writestr('word/document.xml','<fixture>native binary contract</fixture>')
    raw=native.getvalue();html='<h2 id="docx-block-1">Заметка '+marker+'</h2><p>Точный текст</p><table><tbody><tr><td>Ячейка</td></tr></tbody></table>'
    conversion={'parser':'logos-offline-docx/1','target':'note','counts':{'headings':1,'paragraphs':1,'tables':1,'table_cells':1,'bookmarks':1,'footnotes':0},'heading_shift':1,'bookmarks':{'2':'docx-block-1','10':'docx-block-1'},'footnotes':[],'links':[],'image_refs':[],'media':[],'table_metadata':[],'layout_not_projected':{},'used_styles':[],'metadata_parts':[],'unused_hyperlinks':[]}
    ident={'provider':'local','document_key':marker,'tab_key':'native','logical_role':'observation','source_revision':'r1'}
    unit={'key':'native','identity':ident,'target':'note','title':'Fixture note','format':'docx','source':{'path':'texts/note.docx','size':len(raw),'sha256':sha(raw)},'images':[]}
    meta={'key':'native','identity':ident,'target':'note','title':unit['title'],'source_format':'docx','original_file':'original.docx','original_path':'texts/note.docx','original_sha256':sha(raw),'original_size':len(raw),'canonical_format':'html','canonical_file':'canonical.html','canonical_sha256':sha(html.encode()),'canonical_size':len(html.encode()),'conversion':conversion,'media':[],'image_refs':[],'not_uploaded':True}
    meta_raw=js(meta);(folder/'manifest.json').write_bytes(meta_raw);(folder/'original.docx').write_bytes(raw);(folder/'canonical.html').write_bytes(html.encode())
    source=js({'format':'logos-research-package-v1','units':[unit]});out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:z.writestr('texts/note.docx',raw);z.writestr('manifest.json',source)
    outer=out.getvalue();(base/'original.zip').write_bytes(outer);(base/'source-manifest.json').write_bytes(source)
    (base/'manifest.json').write_bytes(js({'parser':'logos-offline-package/1','archive_size':len(outer),'archive_sha256':sha(outer),'archive_file':'original.zip','source_manifest_sha256':sha(source),'units':[{'key':'native','manifest_file':'units/native/manifest.json','manifest_sha256':sha(meta_raw),'original_sha256':meta['original_sha256'],'canonical_sha256':meta['canonical_sha256']}],'not_uploaded':True}))
    return raw,html,meta

def check(browser,origin,width,work):
    marker='native-docx-'+str(width);base=work/marker;raw,html,meta=kit(base,marker);owner,other=str(uuid4()),str(uuid4());actor=owner
    digest=sha(json.dumps(meta['conversion'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode());summary={'parser':'logos-offline-docx/1','policy_version':3,'sha256':meta['canonical_sha256'],'conversion_sha256':digest,'counts':meta['conversion']['counts'],'heading_shift':1}
    ctx=browser.new_context(viewport={'width':width,'height':930},ignore_https_errors=True,accept_downloads=True);errors=[];external=[];writes=[];previews=[];downloads=[];receipt=None;bad_preview=True;bad_download=True;lost=width==390
    def intercept(route):
        nonlocal receipt,bad_preview,bad_download,lost
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path=='/api/editor/notes':reply({'items':[],'before':None});return
        if path in (ROOT+'/docx-preview',ROOT+'/docx-commit'):
            assert req.headers.get('content-type')=='application/vnd.logos.note-docx+octet-stream';frame=req.post_data_buffer;n=int.from_bytes(frame[:4],'big');body=json.loads(frame[4:4+n]);assert frame[4+n:]==raw and n<=49152
            assert 'original' not in body and body['original_size']==len(raw) and body['source_sha256']==sha(raw) and body['canonical_sha256']==meta['canonical_sha256'] and body['conversion_sha256']==digest and body['document_key']==marker
            if path.endswith('preview'):
                previews.append(body);prior=receipt;state='already_imported' if prior else 'new';plan={'state':state,'preview_token':'a'*64,'source_sha256':sha(raw),'original_size':len(raw),'format':'docx','policy_version':3,'note_id':prior['note_id'] if prior else None,'applied_version':1 if prior else None,'current_version':1 if prior else None,'current_status':'active' if prior else None,'receipt':prior,'conversion':{**summary,'html':html}}
                if bad_preview:bad_preview=False;plan['conversion']['conversion_sha256']='0'*64
                reply(plan);return
            writes.append(body);assert body['preview_token']=='a'*64
            if receipt:reply(receipt);return
            receipt={'receipt_id':body['uid'],'note_id':body['uid'],'source_revision':body['source_revision'],'source_sha256':sha(raw),'source_format':'docx','original_size':len(raw),'target_version':1,'current_version':1,'current_status':'active','policy_version':3,'conversion':summary}
            if lost:lost=False;reply({},201);return
            reply(receipt,201);return
        if receipt and path==ROOT+'/'+receipt['receipt_id']:reply(receipt);return
        if receipt and path==ROOT+'/'+receipt['receipt_id']+'/docx-original':
            value=raw[:-1]+bytes([raw[-1]^1]) if bad_download else raw;bad_download=False
            route.fulfill(status=200,body=value,content_type=MIME,headers={'X-Logos-Source-Sha256':sha(raw),'Cache-Control':'no-store'});return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('download',lambda dl:downloads.append(dl));p.on('dialog',lambda d:d.dismiss())
    try:
        p.goto(origin+ENTRY+'?section=notes');panel=p.locator('.note-import');panel.get_by_text('Импорт исходной заметки (TXT / HTML / Markdown)',exact=True).click();panel.get_by_role('button',name='Выбрать подготовленный пакет').click();panel.get_by_label('Локальная папка подготовленного пакета').set_input_files(str(base));expect(panel.get_by_label('Единица пакета')).to_be_visible()
        def select():
            panel.get_by_label('Единица пакета').select_option('native');panel.get_by_role('button',name='Подготовить выбранную заметку').click();expect(panel.get_by_label('Ключ вкладки / части')).to_have_value('native')
        select();assert not previews and not writes
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        preview=panel.get_by_role('button',name='Проверить без сохранения');preview.click();expect(panel.get_by_role('alert')).to_be_visible();expect(panel.get_by_role('button',name='Подтвердить импорт заметки')).to_have_count(0);assert not writes
        preview.click();expect(panel.get_by_text('Будет создана одна новая личная заметка.',exact=True)).to_be_visible();expect(panel.locator('.note-import__preview').first).to_have_text(html);assert len(previews)==2 and not writes
        panel.get_by_role('button',name='Подтвердить импорт заметки').click()
        if width==390:
            retry=panel.get_by_role('button',name='Проверить и повторить точный импорт');expect(retry).to_be_visible();retry.click()
        expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(writes)==(2 if width==390 else 1)
        dl=panel.get_by_role('button',name='Скачать исходный DOCX');dl.click();expect(panel.get_by_role('alert')).to_be_visible();assert not downloads
        with p.expect_download() as downloaded:dl.click()
        assert downloaded.value.path().read_bytes()==raw
        panel.get_by_role('button',name='Следующий импорт').click();expect(panel.get_by_label('Единица пакета')).to_be_enabled();select();preview.click();expect(panel.get_by_text('Эта точная редакция уже импортирована.',exact=False)).to_be_visible();panel.get_by_role('button',name='Открыть найденную квитанцию').click();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible()
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0]).endsWith('/docx-original'))window.rawResponse=true;return r};const d=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=async(...args)=>{const value=await d(...args);if(window.rawResponse&&!window.rawDigest){window.rawDigest=true;await new Promise(resolve=>window.releaseRaw=resolve)}return value}}""");dl.click();p.wait_for_function('window.rawDigest===true');actor=other;p.evaluate('window.releaseRaw()');expect(panel).not_to_be_visible();assert len(downloads)==1 and not external and not errors,(external,errors)
        print(f'M13.5.7 HTTPS Chromium {width}: binary note, forged conversion rejected, lost ACK replay, corrupt original blocked, post-body actor guard PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-note-docx-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),pack.public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width,Path(work))
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
