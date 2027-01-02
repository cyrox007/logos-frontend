"""Actual built editor on local HTTPS; synthetic API, no live publication."""
import argparse
import importlib.util
import ssl
import subprocess
from copy import deepcopy
from pathlib import Path
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect

spec=importlib.util.spec_from_file_location('catalog_smoke',Path(__file__).with_name('smoke-editor-catalog.py'))
fx=importlib.util.module_from_spec(spec);spec.loader.exec_module(fx)
ENTRY,UID,ROOT=fx.ENTRY,fx.UID,fx.ROOT
CONTENT='<p>'+' '.join(['слово']*601)+'</p>'


def check(browser,origin,width,shots):
    draft=dict(publication_id=UID,title='Сохранённый первоисточник',content=CONTENT,version=1,state_version=0,status='draft',published_version=None,category_id=ROOT,cover_asset_id=None,metadata=None)
    workflow=dict(publication_id=UID,draft_version=1,state_version=0,workflow_version=1 if width>600 else 0,required=False,status='submitted' if width>600 else 'none',submitted_by=UID,reviewed_version=1,approved_by=None,readability_reviewed=False,history=[])
    writes=[];errors=[];external=[]
    def report():return dict(publication_id=UID,version=draft['version'],state_version=draft['state_version'],policy='v1',prose_words=601,visuals=0,max_visual_gap=601,requires_review=True,issues=[dict(code='visual_gap',level='review',target='r1',heading='',start_word=1,end_word=601,words=601)])
    ctx=browser.new_context(viewport={'width':width,'height':920},ignore_https_errors=True)
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.url);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':UID,'role':'admin','permissions':fx.PERMISSIONS})
        elif path=='/api/editor/materials':reply({'items':[dict(publication_id=UID,title=draft['title'],version=draft['version'],updated_at=fx.public_smoke.STAMP,status=draft['status'])],'next_before':None})
        elif path=='/api/editor/categories':reply({'items':fx.CATEGORIES})
        elif path=='/api/editor/settings/entry':reply({'enabled':False,'path':ENTRY,'version':None})
        elif path.endswith('/readability'):reply(report())
        elif path.endswith('/workflow'):
            if req.method=='POST':
                body=req.post_data_json;writes.append(('workflow',deepcopy(body)))
                if body['operation']=='approve':
                    assert body['expected_version']==draft['version'] and body['readability_reason']=='Не переписываем источник';workflow.update(status='approved',workflow_version=3,readability_reviewed=True,approved_by=UID)
                elif body['operation']=='schedule':
                    assert workflow['readability_reviewed'] and body['expected_workflow_version']==3;workflow.update(status='scheduled',workflow_version=4,scheduled_at=body['scheduled_at'])
            reply(workflow)
        elif path.endswith('/publish'):
            body=req.post_data_json;writes.append(('publish',deepcopy(body)))
            if body.get('readability_reason')!='Не переписываем источник':reply({'detail':'Нужна проверка','code':'readability_review_required','readability':report()},422);return
            draft.update(status='published',published_version=draft['version'],state_version=draft['state_version']+1);workflow.update(state_version=draft['state_version'],status='published');reply(draft)
        elif path=='/api/editor/drafts/'+UID:
            if urlsplit(req.url).query=='view=preview':reply({**draft,'html':CONTENT.replace('<p>','<p data-logos-readability="r1">',1),'readability':report()});return
            if req.method=='PUT':
                data=req.post_data_json;assert data['expected_version']==draft['version'];draft.update(title=data['title'],content=data['content'],version=draft['version']+1);workflow.update(draft_version=draft['version'],reviewed_version=draft['version'],workflow_version=0,status='none',readability_reviewed=False)
            reply(draft)
        elif path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply({'items':[],'next_before':None,'next':None})
        else:reply({'detail':'Synthetic unavailable'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda dialog:dialog.accept())
    try:
        page.goto(origin+ENTRY+'/drafts/'+UID);expect(page.locator('#editor-body')).to_be_visible()
        page.get_by_role('tab',name='Публикация').click();panel=page.get_by_role('region',name='Читабельность')
        expect(panel.get_by_text('Требуется явная редакционная проверка',exact=False)).to_be_visible()
        expect(page.get_by_role('button',name='Опубликовать',exact=True)).to_be_disabled()
        panel.get_by_role('button',name='К фрагменту').click()
        expect(page.locator('[data-logos-readability="r1"]')).to_be_focused();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        page.get_by_role('tab',name='Публикация').click();reason=page.get_by_label('Основание редакционного исключения *',exact=True)
        reason.fill('Не переписываем источник')
        if width<=600:
            # Dirty edit invalidates the reason, then autosave creates an exact
            # new version; no exception is carried forward by the client.
            page.get_by_role('tab',name='Текст').click();page.locator('#editor-title').fill('Новая редакция первоисточника')
            page.get_by_role('button',name='Сохранить черновик',exact=True).click()
            expect(page.get_by_role('button',name='Предпросмотр статьи',exact=True)).to_be_enabled()
            page.get_by_role('tab',name='Публикация').click();expect(reason).to_have_value('');expect(page.get_by_role('button',name='Опубликовать',exact=True)).to_be_disabled()
            reason.fill('Не переписываем источник');page.get_by_role('button',name='Опубликовать',exact=True).click()
            expect(page.get_by_role('button',name='Опубликовать',exact=True)).to_be_disabled()
            assert writes==[('publish',{'expected_version':2,'expected_state_version':0,'readability_reason':'Не переписываем источник'})],writes
        else:
            page.get_by_role('button',name='Утвердить редакцию').click();expect(panel.get_by_text('Основание проверки текущей утверждённой редакции',exact=False)).to_be_visible()
            page.locator('#workflow-time').fill('2099-01-02T10:00');page.get_by_role('button',name='Запланировать публикацию').click()
            expect(page.get_by_text('Запланировано · рабочая редакция',exact=False)).to_be_visible()
            assert [w[1]['operation'] for w in writes]==['approve','schedule'] and 'readability_reason' not in writes[1][1]
        assert not errors and not external,(errors,external)
        if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/f'readability-{width}.png'),full_page=True)
        print(f'PASS readability editor {width}: exact stored report, click/focus, version-bound reason, publication/workflow, no overflow/external request')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--chromium-executable');args=parser.parse_args();origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-readability-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),fx.public_smoke.make_handler(args.dist.resolve(strict=True),origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(**({'executable_path':args.chromium_executable} if args.chromium_executable else {}))
                    try:
                        for width in (390,1151):check(browser,origin,width,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
