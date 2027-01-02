"""Real built editor shell in a loopback HTTPS synthetic five-role API.

Tests presentation/navigation only; server ACL and writes are covered by Logos backend.
No external origins or credentials. Uses a configured non-default editor entry.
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
from editor_test_html import fill_html, expect_html

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
public_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_smoke)
ENTRY = '/staff-logos'
UID = public_smoke.UID
ALL = ['read', 'write', 'create', 'publish', 'category', 'media_read', 'media_write']
ROLES = {
    'admin': (ALL + ['users','audit','review'], ['Статьи и разделы','Исследования','Заметки','Методология','Источники','Медиатека','Пользователи','Настройки сайта','Журнал']),
    'chief': (ALL + ['review'], ['Статьи и разделы','Исследования','Заметки','Методология','Источники','Медиатека']),
    'editor': (ALL, ['Статьи и разделы','Исследования','Заметки','Методология','Источники','Медиатека']),
    'author': (['read','write','create'], ['Статьи и разделы','Исследования','Заметки','Методология','Источники']),
    'corrector': (['read','write','media_read'], ['Статьи и разделы','Исследования','Заметки','Методология','Источники','Медиатека']),
}


def check(browser, origin, role, width, screenshots):
    permissions, labels = ROLES[role]
    draft = {'publication_id': UID, 'version': 1, 'state_version': 0, 'published_version': None,
             'status': 'draft', 'category_id': None, 'title': 'Стендовый черновик', 'content': '<p>Текст</p>',
             'cover_asset_id': None, 'metadata': None}
    session = {'active': True}
    seen = []
    errors = []
    ctx = browser.new_context(viewport={'width': width, 'height': 900}, ignore_https_errors=True)
    def handle(route):
        req = route.request
        if not req.url.startswith(origin + '/'):
            route.abort(); return
        path = urlsplit(req.url).path
        if not path.startswith('/api/editor/'):
            route.continue_(); return
        seen.append((req.method, path))
        def reply(data, status=200):
            route.fulfill(status=status, json=data, headers={'Cache-Control': 'no-store'})
        if not session['active']:
            reply({'detail': 'Нет сессии'}, 401); return
        if path == '/api/editor/session' and req.method == 'DELETE':
            session['active'] = False; route.fulfill(status=204); return
        if req.method != 'GET':
            reply({'detail': 'Запись вне объёма'}, 409); return
        if path == '/api/editor/me':
            reply({'uid': UID,'role':role,'permissions':permissions}); return
        if path == '/api/editor/materials':
            query=parse_qs(urlsplit(req.url).query);direct=query.get('scope')==['direct'];category=query.get('category_id',[None])[0]
            rows=[{'publication_id':UID,'title':draft['title'],'version':1,'updated_at':public_smoke.STAMP,'status':'draft',**({'category_id':draft['category_id']} if direct else {})}] if not direct or draft['category_id']==category else []
            if role=='author' and not direct:rows.append({'publication_id':'00000000-0000-4000-8000-000000000221','title':'Свой архивный черновик в скрытой рубрике','version':1,'updated_at':public_smoke.STAMP,'status':'draft'})
            reply({'items':rows,'next_before':None}); return
        if path == '/api/editor/drafts/' + UID:
            reply(draft); return
        if path.endswith('/workflow'):
            reply({'publication_id':UID,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]}); return
        required = {'/api/editor/categories':'category','/api/editor/registry/collections':'category',
                    '/api/editor/media':'media_read','/api/editor/users':'users','/api/editor/audit':'audit',
                    '/api/editor/settings':'users','/api/editor/pages':'users'}.get(path)
        if required and required not in permissions:
            reply({'detail':'Нет прав'},403); return
        if path == '/api/editor/settings':
            reply({'version':1,'values':{'site_name':'Логос','wordmark':'Логос','seo_title':'Логос','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False}}); return
        if required:
            reply({'items':[],'next_before':None,'next':None}); return
        reply({'detail':'Нет маршрута'},404)
    ctx.route('**/*',handle)
    page = ctx.new_page()
    page.on('pageerror',lambda error:errors.append(str(error)))
    def nav(): return page.get_by_role('navigation',name='Разделы редакции')
    def fit(): assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    try:
        page.goto(origin+ENTRY)
        expect(nav()).to_be_visible()
        expect(page.locator('.editor-shell')).to_have_css('opacity','1')
        assert nav().locator('li').all_inner_texts() == labels
        assert page.locator('.site-header,.site-footer').count() == 0
        assert page.locator('a a').count() == 0
        for control in nav().locator('a,button').all():
            assert control.evaluate('(element) => element.offsetHeight') >= 44
        fit()
        if width >= 981 and page.evaluate('document.documentElement.scrollHeight > innerHeight + 10'):
            page.evaluate('window.scrollTo({top:document.documentElement.scrollHeight,behavior:"instant"})')
            page.wait_for_function('scrollY > 0')
            assert 63 <= nav().bounding_box()['y'] <= 65
            page.evaluate('window.scrollTo({top:0,behavior:"instant"})')
            page.wait_for_function('scrollY === 0')
        if screenshots:
            screenshots.mkdir(parents=True,exist_ok=True)
            if role in ('admin','editor'):
                page.screenshot(path=str(screenshots/f'{role}-{width}.png'),full_page=True)
        if role == 'admin':
            page.keyboard.press('Tab')
            expect(page.get_by_role('link',name='Перейти к содержимому')).to_be_focused()
            page.keyboard.press('Enter')
            expect(page.locator('#editor-content')).to_be_focused()
            nav().get_by_role('button',name='Пользователи',exact=True).click()
            expect(page.get_by_role('heading',name='Пользователи редакции')).to_be_visible()
            expect(nav().get_by_role('button',name='Пользователи',exact=True)).to_have_attribute('aria-pressed','true')
            nav().get_by_role('link',name='Настройки сайта',exact=True).click()
            expect(page).to_have_url(origin+ENTRY+'/settings')
            expect(nav().get_by_role('link',name='Настройки сайта',exact=True)).to_have_attribute('aria-current','page')
            fit()
            nav().get_by_role('link',name='Журнал',exact=True).click()
            expect(page.get_by_role('heading',name='Журнал управления доступом')).to_be_visible()
            expect(page).to_have_url(origin+ENTRY+'?section=audit')
            nav().get_by_role('button',name='Статьи и разделы',exact=True).click()
            page.get_by_role('link',name=draft['title'],exact=True).click()
            expect_html(page,draft['content'])
            expect(nav().get_by_role('link',name='Статьи и разделы',exact=True)).to_have_attribute('aria-current','page')
            fill_html(page,'<p>Локальная правка</p>')
            dialog = []
            def dismiss(d): dialog.append(d.message); d.dismiss()
            page.once('dialog',dismiss)
            nav().get_by_role('link',name='Статьи и разделы',exact=True).click()
            assert dialog and 'несохранённые' in dialog[0].lower(),dialog
            expect(page).to_have_url(origin+ENTRY+'/drafts/'+UID)
            expect_html(page,'<p>Локальная правка</p>')
            fit()
        elif role == 'author':
            page.goto(origin+ENTRY+'?section=users')
            expect(nav().get_by_role('button',name='Статьи и разделы',exact=True)).to_have_attribute('aria-pressed','true')
            assert not any(path in ('/api/editor/users','/api/editor/audit') for _,path in seen)
            expect(page.get_by_role('heading',name='Новый черновик')).to_have_count(0)
            hidden=page.get_by_role('link',name='Свой архивный черновик в скрытой рубрике',exact=True);expect(hidden).to_have_count(0)
            if width<=980:page.get_by_label('Раздел',exact=True).select_option('all-articles')
            else:page.get_by_role('button',name='Все статьи',exact=True).click()
            expect(hidden).to_be_visible();expect(page.get_by_role('heading',name='Все статьи',exact=True)).to_be_visible();expect(page.locator('.catalog-card--folder')).to_have_count(0);expect(page.get_by_text('Чужая закрытая статья',exact=True)).to_have_count(0);expect(page.get_by_text('Скрытая рубрика другой записи',exact=True)).to_have_count(0)
            page.get_by_role('navigation',name='Путь в каталоге').get_by_role('button',name='Корень каталога',exact=True).click();expect(hidden).to_have_count(0)
            page.get_by_role('button',name='Новая статья',exact=True).click()
            expect(page.get_by_role('heading',name='Новая статья')).to_be_visible();expect(page.locator('#editor-body')).to_be_visible()
            page.goto(origin+ENTRY+'/settings')
            expect(page.get_by_text('Нет прав',exact=True)).to_be_visible()
            expect(nav()).to_have_count(0)
            expect(page.get_by_role('heading',name='Оформление и контакты')).to_have_count(0)
        elif role == 'corrector':
            expect(page.get_by_role('button',name='Новая статья',exact=True)).to_have_count(0)
        if role == 'editor':
            page.get_by_role('link',name='Новый раздел',exact=True).click()
            expect(page).to_have_url(origin+ENTRY+'/categories?create=1')
            expect(nav().get_by_role('link',name='Статьи и разделы',exact=True)).to_have_attribute('aria-current','page')
            fit()
            nav().get_by_role('link',name='Статьи и разделы',exact=True).click()
            page.get_by_role('link',name='Новый раздел',exact=True).click();page.get_by_role('tab',name='Настройки',exact=True).click()
            page.get_by_role('link',name='Спецпроекты и курсы',exact=True).click()
            expect(page).to_have_url(origin+ENTRY+'/collections')
            expect(nav().get_by_role('link',name='Статьи и разделы',exact=True)).to_have_attribute('aria-current','page')
            fit()
            page.get_by_role('link',name='Сеанс редакции',exact=True).click()
            expect(nav()).to_be_visible()
            page.get_by_role('button',name='Выйти',exact=True).click()
            expect(page.get_by_role('heading',name='Вход в редакцию')).to_be_visible()
            expect(nav()).to_have_count(0)
            assert ('DELETE','/api/editor/session') in seen
        assert not errors,errors
        print(f'PASS role={role} width={width}: actual shell, permission navigation, configured entry, responsive and existing guards')
    finally:
        ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=Path('dist'))
    parser.add_argument('--port',type=int,default=19473)
    parser.add_argument('--screenshots',type=Path)
    args=parser.parse_args()
    dist=args.dist.resolve(strict=True)
    assert (dist/'index.html').is_file() and 1024<=args.port<=65534
    origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-shell-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for role in ROLES:
                            for width in ((320,390,1280,1440) if role in ('admin','editor') else (390,1280)):
                                check(browser,origin,role,width,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
