"""M13.5.3: actual prepared-folder article flow over synthetic HTTPS."""
import argparse,hashlib,importlib.util,io,json,ssl,subprocess,zipfile
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('article',Path(__file__).with_name('smoke-article-import.py'));legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
F=legacy.F;ENTRY=legacy.ENTRY;UID=legacy.UID;ROOT=legacy.ROOT;OTHER=legacy.OTHER;PERMISSIONS=legacy.PERMISSIONS;API=legacy.API
def sha(data):return hashlib.sha256(data).hexdigest()
def js(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2).encode()
def fingerprint(value):return sha(json.dumps({k:v for k,v in value.items() if k not in ('uid','origin_preview_token')},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())

def make_kit(base,marker):
    base.mkdir();(base/'units').mkdir()
    content='<h2 id="chapter">Глава '+marker+'</h2>\n<p id="ref">Текст <sup><a href="#note">1</a></sup>.</p>\n<figure><img src="/api/editor/import-media/i1" alt="Первая"><figcaption>Первая подпись</figcaption><img src="/api/editor/import-media/i2" alt="Вторая"></figure><ol><li id="note">Сноска <a href="#ref">↩</a> <a href="https://example.test/one" data-logos-citation="true">Источник</a></li></ol>'
    image=legacy.FILES[0]['buffer'];image_path='media/pic.png';image_sha=sha(image);media_file=f'media/{image_sha}.png'
    source={'path':'texts/article.html','size':len(content.encode()),'sha256':sha(content.encode())}
    ident={'provider':'local','document_key':'private-'+marker,'tab_key':'article','logical_role':'publication','source_revision':'r1'}
    unit={'key':'article','identity':ident,'target':'publication-draft','title':'Статья '+marker,'format':'html','source':source,
          'images':[{'key':k,'file':{'path':image_path,'size':len(image),'sha256':image_sha}} for k in ('i1','i2')]}
    meta={'key':'article','identity':ident,'target':'publication-draft','title':unit['title'],'source_format':'html','original_file':'original.html','original_path':source['path'],
          'original_sha256':source['sha256'],'original_size':source['size'],'canonical_format':'html','canonical_file':'canonical.html','canonical_sha256':source['sha256'],'canonical_size':source['size'],
          'conversion':None,'media':[{'path':image_path,'sha256':image_sha,'size':len(image),'mime':'image/png','width':1,'height':1,'extension':'png','file':media_file,'referenced':True}],
          'image_refs':[{'key':key,'sha256':image_sha,'file':media_file,'alt':alt} for key,alt in [('i1','Первая'),('i2','Вторая')]],'not_uploaded':True}
    note=b'Private note not selected';nident={**ident,'tab_key':'note','logical_role':'note'}
    nunit={'key':'note','identity':nident,'target':'note','title':'Не импортировать '+marker,'format':'txt','source':{'path':'texts/note.txt','size':len(note),'sha256':sha(note)},'images':[]}
    nmeta={'key':'note','identity':nident,'target':'note','title':nunit['title'],'source_format':'txt','original_file':'original.txt','original_path':'texts/note.txt','original_sha256':sha(note),'original_size':len(note),
           'canonical_format':'text','canonical_file':'canonical.txt','canonical_sha256':sha(note),'canonical_size':len(note),'conversion':None,'media':[],'image_refs':[],'not_uploaded':True}
    rows=[]
    for m,raw in ((meta,content.encode()),(nmeta,note)):
        folder=base/'units'/m['key'];folder.mkdir();metabytes=js(m);(folder/'manifest.json').write_bytes(metabytes)
        (folder/m['original_file']).write_bytes(raw);(folder/m['canonical_file']).write_bytes(raw)
        rows.append({'key':m['key'],'manifest_file':'units/'+m['key']+'/manifest.json','manifest_sha256':sha(metabytes),'original_sha256':m['original_sha256'],'canonical_sha256':m['canonical_sha256']})
    (base/'units/article/media').mkdir();(base/'units/article'/media_file).write_bytes(image)
    source_manifest=js({'format':'logos-research-package-v1','units':[unit,nunit]});out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as archive:
        for path,raw in {source['path']:content.encode(),'texts/note.txt':note,image_path:image,'manifest.json':source_manifest}.items():archive.writestr(path,raw)
    raw=out.getvalue();(base/'original.zip').write_bytes(raw);(base/'source-manifest.json').write_bytes(source_manifest)
    (base/'manifest.json').write_bytes(js({'parser':'logos-offline-package/1','archive_size':len(raw),'archive_sha256':sha(raw),'archive_file':'original.zip','source_manifest_sha256':sha(source_manifest),'units':rows,'not_uploaded':True}))
    return unit,content,image

def check(browser,origin,width,work):
    marker='pkg-'+str(width);kit=work/marker;unit,content,image=make_kit(kit,marker)
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    actor=UID;errors=[];external=[];writes=[];previews=[];stage=None;receipt=None;draft=None;bad_preview=True;bad_original=width==390
    def reply(route,value,status=200):route.fulfill(status=status,json=value,headers={'Cache-Control':'no-store'})
    def handle(route):
        nonlocal stage,receipt,draft,bad_preview,bad_original
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        if path=='/api/editor/me':reply(route,{'uid':actor,'role':'admin','permissions':PERMISSIONS});return
        if path=='/api/editor/categories':reply(route,{'items':legacy.fixture.CATEGORIES});return
        if path=='/api/editor/materials':reply(route,{'items':[],'next_before':None});return
        if path=='/api/editor/settings/entry':reply(route,{'enabled':False,'path':ENTRY,'version':None});return
        if path.startswith(API):
            frozen=req.headers.get('x-logos-import-actor')
            if frozen!=actor:reply(route,{'code':'import_actor_mismatch'},409);return
        if path==API+'/current':
            if stage and stage['owner']==actor and not stage['completed']:
                reply(route,{**stage['state'],'fingerprint':sha(json.dumps(stage['payload'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'expires_at':'2027-01-02T18:00:00+00:00'})
            else:route.fulfill(status=200,body='null',content_type='application/json');return
            return
        if path==API+'/origin-preview':
            payload=req.post_data_json;previews.append(payload);fp=fingerprint(payload);src=payload['origin']
            state='new' if receipt is None else 'already_imported' if receipt['request_fingerprint']==fp else 'origin_conflict'
            val={'state':state,'reason':'different_revision_or_payload' if state=='origin_conflict' else None,
                 'publication_id':receipt['publication_id'] if receipt else None,'target_version':1 if receipt else None,
                 'current_version':1 if receipt else None,'current_state_version':0 if receipt else None,'published_version':None,'archived':False if receipt else None,
                 'source_sha256':src['source_sha256'],'canonical_sha256':src['canonical_sha256'],'source_revision':src['source_revision'],'source_format':src['format'],
                 'original_size':len(src['original'].encode()),'policy_version':1,'request_fingerprint':fp,'preview_token':'a'*64}
            if bad_preview:bad_preview=False;val['request_fingerprint']='0'*64
            reply(route,val);return
        if path==API and req.method=='POST':
            payload=req.post_data_json;uid=payload['uid'];writes.append(('begin',payload))
            assert payload['content']==content and payload['origin']['original']==content and payload['origin']['document_key']==unit['identity']['document_key'] and payload['origin_preview_token']=='a'*64
            assert [(x['key'],x['sha256']) for x in payload['images']]==[('i1',sha(image)),('i2',sha(image))]
            stage={'owner':actor,'payload':payload,'completed':False,'state':{'uid':uid,'status':'uploading','images':[{'key':x['key'],'status':'pending'} for x in payload['images']]}}
            reply(route,stage['state'],201);return
        if path.startswith(API+'/origins/'):
            assert receipt
            if bad_original:bad_original=False;reply(route,{**receipt,'source_sha256':'0'*64});return
            reply(route,receipt);return
        if path.startswith(API+'/'):
            if not stage:reply(route,{'code':'import_not_found'},404);return
            uid=stage['payload']['uid'];assert path.startswith(API+'/'+uid)
            if req.method=='GET':reply(route,stage['state']);return
            if req.method=='PUT':
                key=path.split('/')[-1];writes.append(('upload',key));assert req.post_data_buffer==image
                row=next(x for x in stage['state']['images'] if x['key']==key);row.update(status='uploaded',normalized_sha256='a'*64,normalized_bytes=len(image));reply(route,stage['state']);return
            if path.endswith('/complete'):
                writes.append(('complete',uid));payload=stage['payload'];src=payload['origin'];mapped=content
                for n,row in enumerate(stage['state']['images'],1):
                    aid=f'00000000-0000-4000-8000-{n+2000:012d}';mapped=mapped.replace(f'src="/api/editor/import-media/{row["key"]}"',f'data-logos-editor-image="{aid}"')
                receipt={'publication_id':uid,'target_version':1,'request_fingerprint':fingerprint(payload),'original':src['original'],'original_size':len(src['original'].encode()),'source_sha256':src['source_sha256'],'canonical_sha256':src['canonical_sha256'],'source_revision':src['source_revision'],'source_format':src['format']}
                draft={'publication_id':uid,'title':payload['title'],'content':mapped,'version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None}
                stage=None;reply(route,{},200);return
        if path.startswith('/api/editor/drafts/') and draft:
            uid=path.split('/')[4]
            if path.endswith('/workflow'):reply(route,{'publication_id':uid,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]});return
            if req.method=='GET':reply(route,draft);return
        if path.startswith('/api/editor/media/') and path.endswith('/preview'):route.fulfill(status=200,content_type='image/png',body=image);return
        if path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply(route,{'items':[],'next_before':None,'next':None});return
        reply(route,{},404)
    ctx.route('**/*',handle);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    def open_form():
        p.get_by_role('button',name='Импорт материала',exact=True).click();panel=p.get_by_role('dialog',name='Импорт материала');expect(panel).to_be_visible();return panel
    def select(panel):
        panel.get_by_role('button',name='Выбрать подготовленный пакет').click();panel.get_by_label('Локальная папка подготовленного пакета').set_input_files(str(kit));expect(panel.get_by_label('Статья из пакета')).to_be_visible()
        assert panel.get_by_label('Статья из пакета').locator('option[value="note"]').evaluate('(node)=>node.disabled')
        panel.get_by_label('Статья из пакета').select_option('article');panel.get_by_role('button',name='Подготовить выбранную статью').click();expect(panel.get_by_label('Название статьи')).to_have_value(unit['title']);expect(panel.get_by_label('Название статьи')).to_be_disabled()
        expect(panel.get_by_label('HTML статьи')).to_have_value(content);assert panel.get_by_label('HTML статьи').evaluate('(node)=>node.readOnly')
        panel.get_by_label('Адрес (slug)').fill(marker);panel.get_by_label('Рубрика').select_option(ROOT)
        expect(panel.get_by_text('Файл выбран',exact=True)).to_have_count(2)
    try:
        p.goto(origin+ENTRY);panel=open_form();select(panel);assert not writes and not previews
        save=panel.get_by_role('button',name='Создать черновик');expect(save).to_be_disabled()
        panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Не удалось подтвердить точную квитанцию',exact=False)).to_be_visible();expect(save).to_be_disabled();assert not writes
        panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Новый источник. Черновик будет создан',exact=False)).to_be_visible();expect(save).to_be_enabled();assert not writes
        save.click();expect(panel.get_by_text('Не удалось подтвердить результат',exact=False)).to_be_visible();assert len(writes)==4 and receipt
        retry=panel.get_by_role('button',name='Проверить и продолжить');retry.click()
        if width==390:
            expect(panel.get_by_text('Исходная квитанция статьи не подтверждена.',exact=False)).to_be_visible();retry.click()
        uid=receipt['publication_id'];expect(p).to_have_url(origin+ENTRY+'/drafts/'+uid);assert len(writes)==4
        expect(p.locator('#editor-body img[data-logos-editor-image]')).to_have_count(2)
        p.goto(origin+ENTRY);panel=open_form();select(panel)
        panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Этот точный исходник уже импортирован.',exact=False)).to_be_visible();expect(panel.get_by_role('button',name='Создать черновик')).to_be_disabled();assert len(writes)==4
        panel.get_by_role('button',name='Открыть найденную статью').click();expect(p).to_have_url(origin+ENTRY+'/drafts/'+uid);assert len(writes)==4
        p.goto(origin+ENTRY);panel=open_form();select(panel);panel.get_by_label('Адрес (slug)').fill(marker+'-different');panel.get_by_role('button',name='Проверить происхождение без сохранения').click()
        expect(panel.get_by_text('Этот источник уже связан',exact=False)).to_be_visible();expect(panel.get_by_role('button',name='Создать черновик')).to_be_disabled();assert len(writes)==4
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1') and panel.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        # Reopening a previously prepared package must not show old names
        # while the actor check is delayed or after a neighboring login.
        panel.get_by_role('button',name='Закрыть',exact=True).click();expect(panel).not_to_be_visible()
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0])==='/api/editor/article-imports/current'){const j=r.json.bind(r);r.json=async()=>{const value=await j();window.currentBody=true;await new Promise(resolve=>window.releaseCurrent=resolve);return value}}return r}}""")
        panel=open_form();p.wait_for_function('window.currentBody===true');assert marker not in panel.inner_text();actor=OTHER;p.evaluate('window.releaseCurrent()')
        expect(panel).not_to_be_visible();assert len(writes)==4 and not errors and not external,(errors,external)
        print(f'M13.5.3 HTTPS Chromium {width}: exact canonical/2 original image keys, preview gate, expired receipt replay, conflict, actor reopen PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-article-package-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),F.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width,Path(work))
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
