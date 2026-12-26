"""Actual built editor, deterministic synthetic transport failures, R02/R03.

The fixture is loopback-only, with fake draft/cover IDs; real persistence,
ACL and publication snapshots are covered in the backend's PostgreSQL stand.
"""
import argparse
import base64
import importlib.util
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from http.server import ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
public_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_smoke)
UID = public_smoke.UID
OLD = '00000000-0000-4000-8000-000000000011'
NEW = '00000000-0000-4000-8000-000000000012'
COMPETING = '00000000-0000-4000-8000-000000000013'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGNkYPjPQApgIkn1qIZRDUNKAwA+MAEfWiW9ygAAAABJRU5ErkJggg==')
DRAFT = '/api/editor/drafts/' + UID


def check(origin, browser, width):
    draft = {'publication_id': UID, 'version': 4, 'state_version': 1,
             'published_version': 4, 'status': 'published', 'category_id': None,
             'title': 'Заголовок', 'content': '<p>Текст A</p>', 'cover_asset_id': OLD, 'metadata': None}
    writes = []
    mode = {'put': 'normal', 'metadata': 200}
    context = browser.new_context(viewport={'width': width, 'height': 900}, ignore_https_errors=True)
    errors = []
    def handle(route):
        req = route.request
        if not req.url.startswith(origin + '/'):
            route.abort(); return
        path = urlsplit(req.url).path
        if not path.startswith('/api/editor/'):
            route.continue_(); return
        def reply(data, status=200):
            route.fulfill(status=status, json=data, headers={'Cache-Control': 'no-store'})
        if path == DRAFT and req.method == 'GET':
            reply(draft)
        elif path == DRAFT and req.method == 'PUT':
            payload = req.post_data_json
            writes.append(payload)
            if payload['expected_version'] != draft['version']:
                reply({'detail':'Synthetic optimistic conflict','current_version':draft['version']},409)
                return
            if mode['put'] == 'reject':
                reply({'detail':'Доступно только загруженное закрытое изображение PNG, JPEG или WebP'},422)
                return
            if mode['put'] == 'drop':
                route.abort(); return
            draft.update(title=payload['title'], content=payload['content'], version=draft['version']+1)
            if 'cover_asset_id' in payload:
                draft['cover_asset_id'] = payload['cover_asset_id']
            if mode['put'] == 'commit_drop':
                route.abort(); return
            reply(draft)
        elif path == DRAFT+'/workflow':
            reply({'publication_id': UID, 'draft_version':draft['version'], 'state_version':1,
                   'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path == DRAFT+'/lifecycle':
            if mode['metadata']==413:
                reply({'detail':'Synthetic body too large'},413)
            else:
                payload=req.post_data_json
                draft.update(version=draft['version']+1,metadata={'authors':[],'bibliography':[],
                    'abstract':payload['metadata']['abstract'],'keywords':[]})
                reply(draft)
        elif path == '/api/editor/me':
            reply({'uid': UID,'role':'admin','permissions':['read','write','publish','category','media_read','media_write']})
        elif path == '/api/editor/media':
            reply({'items':[{'id':i,'name':label,'mime_type':'image/png','is_public':False,'size_bytes':len(PNG)}
                            for i,label in [(OLD,'Старая'),(NEW,'Новая'),(COMPETING,'Другая')]],'next_before':None})
        elif path.startswith('/api/editor/media/') and path.endswith('/preview'):
            route.fulfill(status=200,content_type='image/png',body=PNG)
        else:
            reply({'detail':'Unexpected synthetic endpoint'},404)
    context.route('**/*',handle)
    page=context.new_page()
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.goto(origin+'/editor/drafts/'+UID)
    body=page.locator('#editor-body')
    save=page.get_by_role('button',name='Сохранить черновик',exact=True)
    preview=page.get_by_role('button',name='Предпросмотр статьи',exact=True)
    expect(body).to_have_value('<p>Текст A</p>')
    page.get_by_role('button',name='Открыть медиатеку',exact=True).click()
    def choose(asset):
        page.locator('[data-media-id="'+asset+'"]').click()
        button=page.get_by_role('button',name='Выбрать обложкой материала',exact=True)
        expect(button).to_be_enabled()
        button.click()
    def uncertain():
        expect(page.get_by_text('Сохранение не подтверждено',exact=True)).to_be_visible()
        expect(preview).to_be_disabled()
        assert page.evaluate("() => !window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
        expect(page.get_by_role('button',name='Отменить изменение обложки',exact=True)).to_have_count(0)
    def version(n):
        expect(page.get_by_text(f'На сайте версия 4 · черновик версии {n}',exact=True)).to_be_visible()
        assert draft['version']==n
    try:
        mode['put']='drop'; choose(NEW); uncertain()
        mode['put']='normal';save.click();version(5)
        assert draft['cover_asset_id']==NEW and writes[-1]['cover_asset_id']==NEW
        mode['put']='drop';page.get_by_role('button',name='Убрать обложку',exact=True).click();uncertain()
        body.fill('<p>Новый местный текст</p>')
        mode['put']='normal';save.click();version(6)
        assert draft['cover_asset_id'] is None and draft['content']=='<p>Новый местный текст</p>'
        mode['put']='commit_drop';choose(NEW);uncertain()
        count=len(writes)
        mode['put']='normal';save.click();version(7)
        assert len(writes)==count
        mode['put']='commit_drop';page.get_by_role('button',name='Убрать обложку',exact=True).click();uncertain()
        body.fill('<p>Правка после ответа</p>');mode['put']='normal';save.click();version(9)
        assert draft['cover_asset_id'] is None and draft['content']=='<p>Правка после ответа</p>'
        mode['put']='drop';choose(NEW);uncertain()
        draft.update(version=10,cover_asset_id=COMPETING);mode['put']='normal'
        count=len(writes);save.click()
        expect(page.get_by_text('Сохранение не согласовано с сервером',exact=True)).to_be_visible()
        expect(preview).to_be_disabled();assert len(writes)==count
        assert draft['cover_asset_id']==COMPETING
        page.once('dialog',lambda d:d.accept());page.get_by_role('button',name='Отбросить мои правки',exact=True).click()
        expect(preview).to_be_enabled()
        page.get_by_label('Аннотация',exact=True).fill('Несохранённая аннотация')
        meta=page.get_by_role('button',name='Сохранить метаданные рабочей версии',exact=True)
        mode['metadata']=413
        page.once('dialog',lambda d:d.accept());meta.click()
        expect(page.get_by_text('Метаданные не сохранены: превышен лимит 256 КиБ в UTF-8. Сократите объём. Введённые данные остались в форме.',exact=True)).to_be_visible()
        expect(meta).to_be_enabled();expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Несохранённая аннотация')
        assert draft['version']==10
        mode['metadata']=200
        page.once('dialog',lambda d:d.accept());meta.click();version(11)
        assert draft['metadata']['abstract']=='Несохранённая аннотация'
        assert not errors,errors
        print(f'PASS width={width}: replacement, removal + text, committed response lost, later text, competing cover, known 413')
        cancel=page.get_by_role('button',name='Отменить изменение обложки',exact=True)
        mode['put']='reject'; choose(NEW)
        expect(page.get_by_text('Изменение обложки отклонено сервером',exact=True)).to_be_visible()
        expect(cancel).to_be_enabled()
        expect(save).to_be_disabled()
        expect(preview).to_be_disabled()
        body.fill('<p>Текст после отказа</p>')
        assert page.evaluate("() => !window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
        count=len(writes)
        cancel.click()
        expect(body).to_have_value('<p>Текст после отказа</p>')
        expect(save).to_be_enabled()
        mode['put']='normal';save.click();version(12)
        assert len(writes)==count+1 and 'cover_asset_id' not in writes[-1]
        assert draft['cover_asset_id']==COMPETING and draft['content']=='<p>Текст после отказа</p>'

        # Explicit replacement after rejection; preserve new text and don't send
        # a request until Save. The old rejected ID is never sent again.
        mode['put']='reject';choose(NEW)
        expect(cancel).to_be_enabled()
        body.fill('<p>Текст перед заменой</p>')
        count=len(writes)
        mode['put']='normal';choose(OLD)
        expect(cancel).to_have_count(0);expect(save).to_be_enabled()
        assert len(writes)==count
        save.click();version(13)
        assert writes[-1]['cover_asset_id']==OLD and draft['content']=='<p>Текст перед заменой</p>'

        # Explicit removal after rejection and then a concurrent revision:
        # stale optimistic version still receives 409 and leaves text intact.
        mode['put']='reject';choose(NEW)
        expect(cancel).to_be_enabled()
        body.fill('<p>Правка перед снятием</p>')
        page.get_by_role('button',name='Убрать обложку',exact=True).click()
        expect(cancel).to_have_count(0);expect(save).to_be_enabled()
        draft.update(version=14,cover_asset_id=COMPETING)
        mode['put']='normal';save.click()
        expect(page.get_by_text('Сохранение не согласовано с сервером',exact=True)).to_be_visible()
        expect(cancel).to_have_count(0);expect(preview).to_be_disabled()
        expect(body).to_have_value('<p>Правка перед снятием</p>')
        assert writes[-1]['cover_asset_id'] is None and writes[-1]['expected_version']==13
        assert draft['version']==14 and draft['cover_asset_id']==COMPETING
        print(f'PASS R04 width={width}: known 422 cancel+text, replacement+text, removal+409 preserves edits')
    finally:
        context.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=Path('dist'))
    parser.add_argument('--port',type=int,default=19473)
    args=parser.parse_args()
    dist=args.dist.resolve(strict=True)
    assert (dist/'index.html').is_file() and 1024<=args.port<=65534
    origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-draft-race-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],
            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[])) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (390,1280):check(origin,browser,width)
                    finally:browser.close()
            finally:
                server.shutdown();thread.join()

if __name__=='__main__':main()
