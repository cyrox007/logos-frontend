"""Actual built Logos catalog/create/edit, loopback HTTPS synthetic fixture only.

No production data or credentials. Optional --before collects comparison visuals
from the exact old built source without asserting the new UI on the old build.
"""
import argparse
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec); spec.loader.exec_module(public_smoke)
ENTRY='/workspace-fixture'; UID=public_smoke.UID
ROOT='00000000-0000-4000-8000-000000000101'; CHILD='00000000-0000-4000-8000-000000000102'; OTHER='00000000-0000-4000-8000-000000000103'; NEW='00000000-0000-4000-8000-000000000104'
CATEGORIES=[dict(public_smoke.CATEGORY,id=ROOT,title='Богословие',slug='theology',parent_id=None,is_visible=True,sort_order=0,category_version=1),dict(public_smoke.CATEGORY,id=CHILD,title='Пастырское богословие',slug='pastoral',parent_id=ROOT,is_visible=True,sort_order=0,category_version=1),dict(public_smoke.CATEGORY,id=OTHER,title='Закрытый раздел',slug='hidden',parent_id=None,is_visible=False,sort_order=0,category_version=1)]
PERMISSIONS=['read','write','create','publish','category','media_read','media_write','users','audit','review']


def check(browser,origin,width,shots,before):
    errors=[]; seen=[]; posts=[]; create_state={'mode':'reject'}
    drafts={UID:{'publication_id':UID,'title':'Стендовый материал','content':'<p>Стендовый текст</p>','version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None}}
    ctx=browser.new_context(viewport={'width':width,'height':968},ignore_https_errors=True)
    def handle(route):
        req=route.request; url=urlsplit(req.url); path=url.path; query=parse_qs(url.query)
        if not req.url.startswith(origin+'/'):route.abort();return
        if not path.startswith('/api/editor/'):
            if path==public_smoke.API+'/categories':
                route.fulfill(status=200,json={'site':public_smoke.SITE,'items':CATEGORIES[:2]},headers={'X-JSInt-Public-API':public_smoke.CONTRACT});return
            route.continue_();return
        seen.append((req.method,path,query))
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':UID,'role':'admin','permissions':PERMISSIONS})
        elif path=='/api/editor/categories':reply({'items':CATEGORIES})
        elif path=='/api/editor/materials':
            category=query.get('category_id',[None])[0];status=query.get('status',['all'])[0]
            rows=[dict(publication_id=d['publication_id'],title=d['title'],version=d['version'],updated_at=public_smoke.STAMP,status=d['status']) for d in drafts.values() if (not category or category==d['category_id']) and (status=='all' or status==d['status'])]
            reply({'items':rows,'next_before':None})
        elif path=='/api/editor/drafts' and req.method=='POST':
            payload=req.post_data_json;posts.append(payload)
            if create_state['mode']=='reject':reply({'detail':'Адрес занят'},409);return
            if create_state['mode']=='unknown':route.abort();return
            drafts[NEW]={'publication_id':NEW,'title':payload['title'],'content':'','version':0,'state_version':0,'status':'draft','published_version':None,'category_id':payload.get('category_id'),'cover_asset_id':None,'metadata':None};reply(drafts[NEW],201)
        elif path.startswith('/api/editor/drafts/'):
            uid=path.split('/')[4];draft=drafts.get(uid)
            if draft is None:reply({'detail':'Нет материала'},404)
            elif path.endswith('/workflow'):reply({'publication_id':uid,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
            elif req.method=='GET':reply(draft)
            elif req.method=='PUT':
                data=req.post_data_json;draft.update(title=data['title'],content=data['content'],version=draft['version']+1);reply(draft)
            else:reply({'detail':'Синтетическое ограничение'},404)
        elif path=='/api/editor/settings':reply({'version':1,'values':{'site_name':'Логос','wordmark':'Логос','seo_title':'Логос','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False}})
        elif path=='/api/editor/pages':reply({'items':[]})
        elif path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply({'items':[],'next_before':None,'next':None})
        else:reply({'detail':'Синтетическое ограничение'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    def shot(name):
        if shots:
            shots.mkdir(parents=True,exist_ok=True)
            expect(page.locator('.editor-shell')).to_have_css('opacity','1')
            page.screenshot(path=str(shots/f'{"before" if before else "after"}-{name}-{width}.png'))
    def fit(): assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    def tab(name):page.get_by_role('tab',name=name,exact=True).click()
    try:
        page.goto(origin+ENTRY)
        expect(page.get_by_role('link',name='Стендовый материал',exact=True)).to_be_visible()
        shot('catalog')
        if before:
            page.goto(origin+ENTRY+'/settings');expect(page.get_by_role('heading',name='Настройки сайта',exact=True)).to_be_visible();shot('settings');return
        expect(page.get_by_role('heading',name='Новый черновик')).to_have_count(0)
        header=page.locator('.draft-heading');assert header.evaluate('(el)=>el.offsetHeight')<=(160 if width<760 else 80)
        row=page.get_by_role('link',name='Стендовый материал',exact=True);assert (row.bounding_box()['y']+row.bounding_box()['height']<968 if width<760 else row.bounding_box()['y']<560),page.locator('.draft-heading,.material-results,.catalog-filters,.catalog-folders,.draft-list,.editor-shell__nav').evaluate_all('(nodes)=>nodes.map(n=>[n.className,n.getBoundingClientRect().y,n.getBoundingClientRect().height])')
        assert page.get_by_role('navigation',name='Разделы редакции').get_by_text('Рубрики',exact=True).count()==0
        assert page.get_by_role('navigation',name='Разделы редакции').get_by_text('Спецпроекты и курсы',exact=True).count()==0
        expect(page.get_by_role('link',name='Спецпроекты и курсы',exact=True)).to_be_visible()
        folders=page.get_by_role('list',name='Вложенные разделы');expect(folders.get_by_role('button',name='Богословие',exact=True)).to_be_visible();expect(folders.get_by_text('Скрытый раздел',exact=True)).to_be_visible()
        folders.get_by_role('button',name='Богословие',exact=True).click()
        expect(folders.get_by_role('button',name='Пастырское богословие',exact=True)).to_be_visible();assert any(q.get('category_id')==[ROOT] for m,p,q in seen if p=='/api/editor/materials')
        expect(page.get_by_role('button',name='На уровень выше')).to_be_visible()
        page.get_by_role('button',name='Черновики',exact=True).click();expect(page.get_by_role('button',name='Черновики',exact=True)).to_have_attribute('aria-pressed','true')
        page.get_by_role('button',name='Новая статья',exact=True).click();expect(page.get_by_role('heading',name='Новая статья',exact=True)).to_be_visible();expect(page.locator('#create-title')).to_be_focused();expect(page.locator('#create-category')).to_have_value(ROOT);expect(row).to_have_count(0)
        page.locator('#create-title').fill('Новая статья о Церкви');expect(page.locator('#create-slug')).to_have_value('novaya-statya-o-tserkvi');page.locator('#create-slug').fill('ruchnoy-adres');page.locator('#create-title').fill('Изменённый заголовок');expect(page.locator('#create-slug')).to_have_value('ruchnoy-adres')
        dialogs=[]
        page.once('dialog',lambda dialog:(dialogs.append(dialog.message),dialog.dismiss()))
        page.get_by_role('link',name='К каталогу',exact=True).click();assert dialogs;expect(page.locator('#create-title')).to_have_value('Изменённый заголовок')
        shot('create');fit()
        create=page.get_by_role('button',name='Создать черновик',exact=True);create.click();expect(page.get_by_text('Этот короткий адрес уже занят. Выберите другой.',exact=True)).to_be_visible();expect(page.locator('#create-slug')).to_have_value('ruchnoy-adres');assert len(posts)==1
        create_state['mode']='success';page.locator('#create-slug').fill('ruchnoy-adres-2');create.click();expect(page).to_have_url(origin+ENTRY+'/drafts/'+NEW+'?status=draft&category='+ROOT);assert len(posts)==2 and posts[-1]['category_id']==ROOT
        expect(page.locator('#editor-title')).to_have_value('Изменённый заголовок');shot('edit-text')
        body=page.locator('#editor-body');body.fill('<p>Новый текст</p>');tab('Сведения и источники');page.get_by_label('Аннотация',exact=True).fill('Локальная аннотация');tab('Текст');expect(body).to_have_value('<p>Новый текст</p>');page.get_by_role('tab',name='Текст',exact=True).focus();page.keyboard.press('ArrowRight');expect(page.get_by_role('tab',name='Публикация',exact=True)).to_be_focused();expect(page.get_by_role('tab',name='Публикация',exact=True)).to_have_attribute('aria-selected','true');shot('edit-publishing');tab('Сведения и источники');expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Локальная аннотация');shot('edit-metadata');fit()
        # Same route creation uncertain: no second write before explicit list refresh.
        page.once('dialog',lambda dialog:dialog.accept())
        page.goto(origin+ENTRY);expect(page.get_by_role('button',name='Новая статья',exact=True)).to_be_visible();page.get_by_role('button',name='Новая статья',exact=True).click();page.locator('#create-title').fill('Неясный результат');create_state['mode']='unknown';create.click();expect(page.get_by_text('Не удалось подтвердить создание.',exact=False)).to_be_visible();expect(create).to_be_disabled();assert len(posts)==3;page.get_by_role('button',name='Обновить список',exact=True).click();expect(page.get_by_text('Создание не подтверждено. Проверьте список черновиков перед повтором.',exact=True)).to_be_visible();assert len(posts)==3
        page.goto(origin+ENTRY+'/settings');expect(page.get_by_role('heading',name='Настройки сайта',exact=True)).to_be_visible();expect(page.get_by_role('heading',name='Оформление и контакты')).to_be_visible();assert page.locator('.publication-list__header').evaluate('(el)=>el.offsetHeight')<=80;assert page.locator('.publication-list__header h1').evaluate('(el)=>parseFloat(getComputedStyle(el).fontSize)')<=28;shot('settings');fit()
        assert not errors,errors
        print(f'PASS compact width={width}: unified catalog, role actions, filter/child folder, create/manual slug/409/uncertain, tabs+keyboard+state, compact settings')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--before',action='store_true');args=parser.parse_args()
    dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-compact-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in ((1124,1151) if args.before else (390,1124,1151,1440)):
                            check(browser,origin,width,args.screenshots,args.before)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
