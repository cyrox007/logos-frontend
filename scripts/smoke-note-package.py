"""M13.5.1: actual directory chooser and one explicit existing note import at a time."""
import argparse,importlib.util,io,json,ssl,subprocess,zipfile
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

def sha(raw):return sha256(raw).hexdigest()
def js(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2).encode()
def make_kit(base, marker):
    """Independent synthetic fixture of the exact M13.4 output contract."""
    base.mkdir();(base/'units').mkdir()
    parts={};source_units=[];rows=[]
    for key,fmt,target,raw,title in [
        ('first','txt','note',('Строка '+marker+'\r\nДругая строка').encode(),'Первая '+marker),
        ('second','html','note',('<p id="a">Вторая '+marker+'</p><p><a href="#a">Назад</a></p>').encode(),'Вторая '+marker),
        ('article','html','publication-draft',b'<p>Separate article fixture</p>','Статья '+marker),
    ]:
        ext=fmt;path=f'texts/{key}.{ext}';parts[path]=raw
        ident={'provider':'local','document_key':'package-'+marker,'tab_key':key,'logical_role':'observation','source_revision':'r1-'+key}
        canonical_file='canonical.txt' if fmt=='txt' else 'canonical.html'
        data={'key':key,'identity':ident,'target':target,'title':title,'source_format':fmt,
              'original_file':'original.'+ext,'original_path':path,'original_sha256':sha(raw),'original_size':len(raw),
              'canonical_format':'text' if fmt=='txt' else 'html','canonical_file':canonical_file,'canonical_sha256':sha(raw),'canonical_size':len(raw),'conversion':None,'media':[],'image_refs':[],'not_uploaded':True}
        source_units.append({'key':key,'identity':ident,'target':target,'title':title,'format':fmt,
                             'source':{'path':path,'size':len(raw),'sha256':sha(raw)},'images':[]})
        folder=base/'units'/key;folder.mkdir();meta=js(data)
        (folder/data['original_file']).write_bytes(raw);(folder/canonical_file).write_bytes(raw);(folder/'manifest.json').write_bytes(meta)
        rows.append({'key':key,'manifest_file':f'units/{key}/manifest.json','manifest_sha256':sha(meta),'original_sha256':sha(raw),'canonical_sha256':sha(raw)})
    manifest=js({'format':'logos-research-package-v1','units':source_units})
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as archive:
        for path,raw in {**parts,'manifest.json':manifest}.items():archive.writestr(path,raw)
    raw=out.getvalue();(base/'original.zip').write_bytes(raw);(base/'source-manifest.json').write_bytes(manifest)
    (base/'manifest.json').write_bytes(js({'parser':'logos-offline-package/1','archive_size':len(raw),'archive_sha256':sha(raw),'archive_file':'original.zip','source_manifest_sha256':sha(manifest),'units':rows,'not_uploaded':True}))
    return source_units

def check(browser,origin,width,work):
    owner,other=str(uuid4()),str(uuid4());actor=owner;marker='fixture-'+str(width);source=make_kit(work/marker,marker);kit=work/marker;errors=[];external=[];writes=[];previews=[];receipts={};damaged=width==390
    ctx=browser.new_context(viewport={'width':width,'height':930},ignore_https_errors=True,accept_downloads=True)
    def intercept(route):
        nonlocal damaged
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
            body=req.post_data_json;previews.append(body);prior=receipts.get(body['tab_key']);state='already_imported' if prior else 'new'
            reply({'state':state,'preview_token':'a'*64,'source_sha256':body['source_sha256'],'original_size':len(body['original'].encode()),'format':body['format'],'policy_version':1,'note_id':prior['note_id'] if prior else None,'applied_version':1 if prior else None,'current_version':1 if prior else None,'current_status':'active' if prior else None,'receipt':prior});return
        if path==ROOT+'/commit':
            body=req.post_data_json;writes.append(body);prior=receipts.get(body['tab_key'])
            if prior:reply(prior);return
            prior={'receipt_id':body['uid'],'note_id':body['uid'],'source_revision':body['source_revision'],'source_sha256':body['source_sha256'],'source_format':body['format'],'original_size':len(body['original'].encode()),'target_version':1,'current_version':1,'current_status':'active','policy_version':1}
            receipts[body['tab_key']]=prior
            if damaged:damaged=False;reply({},201);return
            reply(prior,201);return
        for prior in receipts.values():
            if path==ROOT+'/'+prior['receipt_id']:reply(prior);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.dismiss())
    try:
        p.goto(origin+ENTRY+'?section=notes');panel=p.locator('.note-import');panel.get_by_text('Импорт исходной заметки (TXT / HTML / Markdown)',exact=True).click()
        panel.get_by_role('button',name='Выбрать подготовленный пакет').click()
        choose=panel.get_by_label('Локальная папка подготовленного пакета')
        p.evaluate("""()=>{window.originalDigest=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=async(...args)=>{const value=await window.originalDigest(...args);if(!window.focusDigestPending){window.focusDigestPending=true;await new Promise(resolve=>window.releaseFocusDigest=resolve)}return value}}""")
        choose.set_input_files(str(kit));p.wait_for_function('window.focusDigestPending===true')
        p.evaluate("window.dispatchEvent(new Event('focus'))");p.evaluate('window.releaseFocusDigest()')
        expect(panel.get_by_label('Единица пакета')).to_be_visible();p.evaluate('()=>{crypto.subtle.digest=window.originalDigest}')

        assert not previews and not writes
        assert panel.get_by_label('Единица пакета').locator('option[value="article"]').evaluate('(node)=>node.disabled')
        def select(key):
            panel.get_by_label('Единица пакета').select_option(key);panel.get_by_role('button',name='Подготовить выбранную заметку').click()
            expect(panel.get_by_label('Ключ вкладки / части')).to_have_value(key)
            expect(panel.get_by_label('Ключ вкладки / части')).to_be_disabled()
        select('first');assert not previews and not writes
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        panel.get_by_role('button',name='Проверить без сохранения').click();expect(panel.get_by_text('Будет создана одна новая личная заметка.',exact=True)).to_be_visible()
        assert not writes and previews[-1]['source_revision']=='r1-first' and previews[-1]['document_key']=='package-'+marker
        assert previews[-1]['source_sha256']==source[0]['source']['sha256']
        panel.get_by_role('button',name='Подтвердить импорт заметки').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить точный импорт')).to_be_visible();panel.get_by_role('button',name='Проверить и повторить точный импорт').click()
        expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(receipts)==1 and len(writes)==(2 if width==390 else 1)
        panel.get_by_role('button',name='Следующий импорт').click()
        expect(panel.get_by_label('Единица пакета')).to_be_enabled()
        select('first');panel.get_by_role('button',name='Проверить без сохранения').click();expect(panel.get_by_text('Эта точная редакция уже импортирована.',exact=False)).to_be_visible()
        panel.get_by_role('button',name='Открыть найденную квитанцию').click();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(receipts)==1
        panel.get_by_role('button',name='Следующий импорт').click();select('second')
        panel.get_by_role('button',name='Проверить без сохранения').click();expect(panel.get_by_role('button',name='Подтвердить импорт заметки')).to_be_visible();assert previews[-1]['source_sha256']==source[1]['source']['sha256']
        panel.get_by_role('button',name='Подтвердить импорт заметки').click();expect(panel.get_by_role('heading',name='Квитанция сохранена')).to_be_visible();assert len(receipts)==2
        panel.get_by_role('button',name='Следующий импорт').click();panel.get_by_role('button',name='Закрыть пакет').click()
        # A same-size altered selected original passes inventory size checks,
        # but must fail SHA before exposing text or invoking preview.
        altered=kit/'units/second/original.html';original=altered.read_bytes();altered.write_bytes(original.replace(b'fixture',b'changed'))
        panel.get_by_role('button',name='Выбрать подготовленный пакет').click();panel.get_by_label('Локальная папка подготовленного пакета').set_input_files(str(kit))
        expect(panel.get_by_label('Единица пакета')).to_be_visible();panel.get_by_label('Единица пакета').select_option('second')
        before=len(previews);panel.get_by_role('button',name='Подготовить выбранную заметку').click();expect(panel.get_by_role('alert')).to_contain_text('Байты выбранной единицы не совпали')
        assert len(previews)==before
        panel.get_by_role('button',name='Закрыть пакет').click()
        altered.write_bytes(original)
        # Actual browser file digest suspended after bytes, then adjacent actor
        # changes; no old package names or selectable options may be rendered.
        p.evaluate("""()=>{const d=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=async(...args)=>{const value=await d(...args);if(!window.digestPending){window.digestPending=true;await new Promise(resolve=>window.releaseDigest=resolve)}return value}}""")
        panel.get_by_role('button',name='Выбрать подготовленный пакет').click();panel.get_by_label('Локальная папка подготовленного пакета').set_input_files(str(kit));p.wait_for_function('window.digestPending===true')
        actor=other;p.evaluate('window.releaseDigest()');expect(panel).not_to_be_visible();assert marker not in p.locator('body').inner_text() and len(receipts)==2 and not errors and not external,(errors,external)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');print(f'M13.5.1 HTTPS Chromium {width}: directory integrity, explicit per-unit note, replay, unsupported article, tampered original, delayed actor PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-note-package-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width,Path(work))
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
