"""M13.5.5 real browser DOCX package path; synthetic same-origin HTTPS fixture."""
import argparse,importlib.util,io,json,re,ssl,subprocess,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('pack',Path(__file__).with_name('smoke-article-package.py'));pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
legacy=pack.legacy;F=pack.F;ENTRY=pack.ENTRY;UID=pack.UID;ROOT=pack.ROOT;OTHER=pack.OTHER;PERMISSIONS=pack.PERMISSIONS;API=pack.API
sha=pack.sha;js=pack.js;fingerprint=pack.fingerprint
MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
def digest(value):return sha(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())

def make_kit(base,marker):
    base.mkdir();(base/'units').mkdir()
    # Synthetic native ZIP bytes distinct from canonical, with two refs of
    # one image and one unused image retained only inside the original.
    image=legacy.FILES[0]['buffer'];unused=legacy.FILES[1]['buffer']
    native={'[Content_Types].xml':b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>',
            'word/document.xml':b'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Native fixture</w:t></w:r></w:p></w:body></w:document>',
            'word/media/image1.png':image,'word/media/unused.png':unused}
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as archive:
        for path,raw in native.items():archive.writestr(path,raw)
    raw=out.getvalue();content='<h2 id="docx-block-1">DOCX '+marker+'</h2><p>Точный текст</p><figure><img src="/api/editor/import-media/i1" alt="Первая"><figcaption>Подпись</figcaption><img src="/api/editor/import-media/i2" alt="Вторая"></figure>'
    media=[]
    for path,data,referenced in [('word/media/image1.png',image,True),('word/media/unused.png',unused,False)]:
        media.append({'path':path,'sha256':sha(data),'size':len(data),'mime':'image/png','width':1,'height':1,'extension':'png','file':'media/'+sha(data)+'.png','referenced':referenced})
    refs=[{**{k:v for k,v in media[0].items() if k!='referenced'},'key':key,'alt':alt,'title':'','extent_emu':{},'part':'document','relationship_id':'rImage'} for key,alt in [('i1','Первая'),('i2','Вторая')]]
    manifest={'parser':'logos-offline-docx/1','target':'publication-draft','counts':{'headings':1,'image_refs':2},'heading_shift':1,
        'bookmarks':{'2':'docx-block-1','10':'docx-block-1','😀':'docx-block-1','\ue000':'docx-block-1'},'footnotes':[],'links':[],
        'image_refs':refs,'media':media,'table_metadata':[],'layout_not_projected':{},'used_styles':[],'metadata_parts':[],'unused_hyperlinks':[]}
    ident={'provider':'local','document_key':'native-private-'+marker,'tab_key':'article','logical_role':'publication','source_revision':'r1'}
    unit={'key':'article','identity':ident,'target':'publication-draft','title':'DOCX '+marker,'format':'docx','source':{'path':'texts/article.docx','size':len(raw),'sha256':sha(raw)},'images':[]}
    meta={'key':'article','identity':ident,'target':'publication-draft','title':unit['title'],'source_format':'docx','original_file':'original.docx','original_path':'texts/article.docx',
          'original_sha256':sha(raw),'original_size':len(raw),'canonical_format':'html','canonical_file':'canonical.html','canonical_sha256':sha(content.encode()),'canonical_size':len(content.encode()),'conversion':manifest,'media':media,'image_refs':refs,'not_uploaded':True}
    folder=base/'units/article';folder.mkdir();(folder/'media').mkdir();meta_raw=js(meta);(folder/'manifest.json').write_bytes(meta_raw);(folder/'original.docx').write_bytes(raw);(folder/'canonical.html').write_bytes(content.encode())
    (folder/media[0]['file']).write_bytes(image);(folder/media[1]['file']).write_bytes(unused)
    row={'key':'article','manifest_file':'units/article/manifest.json','manifest_sha256':sha(meta_raw),'original_sha256':sha(raw),'canonical_sha256':sha(content.encode())}
    source_manifest=js({'format':'logos-research-package-v1','units':[unit]});out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as archive:archive.writestr('texts/article.docx',raw);archive.writestr('manifest.json',source_manifest)
    package=out.getvalue();(base/'original.zip').write_bytes(package);(base/'source-manifest.json').write_bytes(source_manifest)
    (base/'manifest.json').write_bytes(js({'parser':'logos-offline-package/1','archive_size':len(package),'archive_sha256':sha(package),'archive_file':'original.zip','source_manifest_sha256':sha(source_manifest),'units':[row],'not_uploaded':True}))
    return unit,raw,content,image,manifest

def check(browser,origin,width,work):
    marker='docx-'+str(width);kit=work/marker;unit,raw,content,image,manifest=make_kit(kit,marker);conversion_sha=digest(manifest)
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,accept_downloads=True)
    actor=UID;errors=[];external=[];writes=[];previews=[];stage=None;receipt=None;draft=None;bad_preview=True;lost_raw=width==390;lost_complete=width==1280;bad_download=True
    report={'source_sha256':sha(raw),'original_size':len(raw),'canonical_sha256':sha(content.encode()),'conversion_sha256':conversion_sha,'canonical_html':content,'manifest':manifest}
    def reply(route,value,status=200):route.fulfill(status=status,json=value,headers={'Cache-Control':'no-store'})
    def handle(route):
        nonlocal stage,receipt,draft,bad_preview,lost_raw,lost_complete,bad_download
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        if path=='/api/editor/me':reply(route,{'uid':actor,'role':'admin','permissions':PERMISSIONS});return
        if path=='/api/editor/categories':reply(route,{'items':legacy.fixture.CATEGORIES});return
        if path=='/api/editor/materials':reply(route,{'items':[],'next_before':None});return
        if path=='/api/editor/settings/entry':reply(route,{'enabled':False,'path':ENTRY,'version':None});return
        if path.startswith(API) and req.headers.get('x-logos-import-actor')!=actor:reply(route,{'code':'import_actor_mismatch'},409);return
        if path==API+'/current':
            if stage and stage['owner']==actor and not stage['completed']:
                reply(route,{**stage['state'],'fingerprint':sha(json.dumps(stage['payload'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()),'expires_at':'2027-01-02T18:00:00+00:00'})
            else:route.fulfill(status=200,body='null',content_type='application/json',headers={'Cache-Control':'no-store'})
            return
        if path==API+'/origin-preview':
            payload=req.post_data_json;previews.append(payload);fp=fingerprint(payload);src=payload['origin']
            state='new' if receipt is None else 'already_imported' if receipt['request_fingerprint']==fp else 'origin_conflict'
            val={'state':state,'reason':'different_revision_or_payload' if state=='origin_conflict' else None,
                 'publication_id':receipt['publication_id'] if receipt else None,'target_version':1 if receipt else None,
                 'current_version':1 if receipt else None,'current_state_version':0 if receipt else None,'published_version':None,'archived':False if receipt else None,
                 'source_sha256':src['source_sha256'],'canonical_sha256':src['canonical_sha256'],'source_revision':src['source_revision'],'source_format':'docx',
                 'original_size':src['original_size'],'conversion_sha256':src['conversion_sha256'],'policy_version':3,'request_fingerprint':fp,'preview_token':'a'*64}
            reply(route,val);return
        if path==API+'/docx-preview':
            assert req.headers.get('content-type')==MIME and req.post_data_buffer==raw
            if bad_preview:bad_preview=False;reply(route,{**report,'canonical_html':content+'<p>forged</p>'});return
            reply(route,report);return
        if path==API and req.method=='POST':
            payload=req.post_data_json;uid=payload['uid'];writes.append(('begin',payload))
            assert payload['content']==content and payload['origin']['source_sha256']==sha(raw) and payload['origin']['conversion_sha256']==conversion_sha
            assert 'original' not in payload['origin'] and payload['origin']['original_size']==len(raw)
            assert [(x['key'],x['sha256']) for x in payload['images']]==[('i1',sha(image)),('i2',sha(image))]
            stage={'owner':actor,'payload':payload,'completed':False,'state':{'uid':uid,'status':'uploading','docx_ready':False,'docx_sha256':None,'images':[{'key':x['key'],'status':'pending'} for x in payload['images']]}}
            reply(route,stage['state'],201);return
        if path.startswith(API+'/origins/'):
            assert receipt
            if path.endswith('/docx-original'):
                data=raw[:-1]+bytes([raw[-1]^1]) if bad_download else raw;bad_download=False
                route.fulfill(status=200,body=data,content_type=MIME,headers={'X-Logos-Source-Sha256':sha(raw),'Cache-Control':'no-store'});return
            reply(route,receipt);return
        if path.startswith(API+'/'):
            if not stage:reply(route,{'code':'import_not_found'},404);return
            uid=stage['payload']['uid'];assert path.startswith(API+'/'+uid)
            if req.method=='GET':reply(route,stage['state']);return
            if req.method=='PUT' and path.endswith('/docx-original'):
                assert not stage['state']['docx_ready'] and req.post_data_buffer==raw and req.headers.get('content-type')==MIME
                writes.append(('docx-upload',uid));stage['state'].update(docx_ready=True,docx_sha256=sha(raw))
                if lost_raw:lost_raw=False;route.abort();return
                reply(route,stage['state']);return
            if req.method=='PUT':
                key=path.split('/')[-1];writes.append(('upload',key));assert req.post_data_buffer==image and stage['state']['docx_ready']
                row=next(x for x in stage['state']['images'] if x['key']==key);row.update(status='uploaded',normalized_sha256='a'*64,normalized_bytes=len(image));reply(route,stage['state']);return
            if path.endswith('/complete'):
                writes.append(('complete',uid));payload=stage['payload'];src=payload['origin'];mapped=content
                assert stage['state']['docx_ready']
                for n,row in enumerate(stage['state']['images'],1):
                    aid=f'00000000-0000-4000-8000-{n+3000:012d}';row['asset_id']=aid;mapped=mapped.replace(f'src="/api/editor/import-media/{row["key"]}"',f'data-logos-editor-image="{aid}"')
                receipt={'publication_id':uid,'target_version':1,'request_fingerprint':fingerprint(payload),'original':None,'original_size':len(raw),'source_sha256':sha(raw),'canonical_sha256':src['canonical_sha256'],'conversion_sha256':conversion_sha,'source_revision':src['source_revision'],'source_format':'docx'}
                draft={'publication_id':uid,'title':payload['title'],'content':mapped,'version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None}
                stage['completed']=True;stage['state'].update(status='completed',publication_id=uid,version=1)
                if lost_complete:lost_complete=False;stage=None;reply(route,{},200);return
                reply(route,stage['state']);return
        if path.startswith('/api/editor/drafts/') and draft:
            uid=path.split('/')[4]
            if path.endswith('/workflow'):reply(route,{'publication_id':uid,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]});return
            if req.method=='GET':reply(route,draft);return
        if path.startswith('/api/editor/media/') and path.endswith('/preview'):route.fulfill(status=200,content_type='image/png',body=image);return
        if path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply(route,{'items':[],'next_before':None,'next':None});return
        reply(route,{},404)
    ctx.route('**/*',handle);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept());downloads=[];p.on('download',lambda dl:downloads.append(dl))
    def select():
        p.goto(origin+ENTRY);p.get_by_role('button',name='Импорт материала',exact=True).click();panel=p.get_by_role('dialog',name='Импорт материала');expect(panel).to_be_visible()
        panel.get_by_role('button',name='Выбрать подготовленный пакет').click();panel.get_by_label('Локальная папка подготовленного пакета').set_input_files(str(kit));expect(panel.get_by_label('Статья из пакета')).to_be_visible()
        panel.get_by_label('Статья из пакета').select_option('article');panel.get_by_role('button',name='Подготовить выбранную статью').click();expect(panel.get_by_label('Название статьи')).to_have_value(unit['title']);expect(panel.get_by_label('HTML статьи')).to_have_value(content)
        panel.get_by_label('Адрес (slug)').fill(marker);panel.get_by_label('Рубрика').select_option(ROOT);expect(panel.get_by_text('Файл выбран',exact=True)).to_have_count(2)
        return panel
    try:
        panel=select();assert not writes and not previews
        save=panel.get_by_role('button',name='Создать черновик');expect(save).to_be_disabled()
        panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Серверная конверсия DOCX не совпала',exact=False)).to_be_visible();expect(save).to_be_disabled();assert not writes
        panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Новый источник. Черновик будет создан',exact=False)).to_be_visible();expect(save).to_be_enabled();assert not writes
        save.click()
        if width==390:
            expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();panel.get_by_role('button',name='Проверить и продолжить').click()
        if width==1280:
            expect(panel.get_by_text('Не удалось подтвердить результат',exact=False)).to_be_visible();panel.get_by_role('button',name='Проверить и продолжить').click()
        expect(p).to_have_url(re.compile(origin+ENTRY+"/drafts/"));assert receipt;uid=receipt['publication_id'];expect(p).to_have_url(origin+ENTRY+'/drafts/'+uid);expect(p.locator('#editor-body img[data-logos-editor-image]')).to_have_count(2)
        assert [x[0] for x in writes]==['begin','docx-upload','upload','upload','complete']
        panel=select();panel.get_by_role('button',name='Проверить происхождение без сохранения').click();expect(panel.get_by_text('Этот точный исходник уже импортирован.',exact=False)).to_be_visible()
        download=panel.get_by_role('button',name='Скачать исходный DOCX')
        download.click();expect(panel.get_by_text('Размер или контрольная сумма исходного DOCX не совпали.',exact=False)).to_be_visible();assert not downloads
        with p.expect_download() as downloaded:download.click()
        assert downloaded.value.path().read_bytes()==raw and downloaded.value.suggested_filename.endswith('.docx')
        assert len(writes)==5
        # Pause actual digest only after the binary response has been fetched.
        # Changing actor before the final check must prevent a second click.
        p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0]).endsWith('/docx-original')&&(!args[1]?.method||args[1].method==='GET'))window.rawResponse=true;return r};const d=crypto.subtle.digest.bind(crypto.subtle);crypto.subtle.digest=async(...args)=>{const value=await d(...args);if(window.rawResponse&&!window.rawDigest){window.rawDigest=true;await new Promise(resolve=>window.releaseRaw=resolve)}return value}}""")
        download.click();p.wait_for_function('window.rawDigest===true');actor=OTHER;p.evaluate('window.releaseRaw()');expect(panel).not_to_be_visible()
        assert len(downloads)==1 and len(writes)==5 and not errors and not external,(errors,external)
        print(f'M13.5.5 HTTPS Chromium {width}: native binary preview exact, upload before media, durable receipt, corrupt download and post-body actor guard PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-docx-article-package-') as work:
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
