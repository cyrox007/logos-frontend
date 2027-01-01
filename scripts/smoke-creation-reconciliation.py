"""First save reconciliation, built editor with synthetic loopback HTTPS API."""
import argparse
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright
from editor_test_html import fill_html, expect_html

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)
ENTRY = '/workspace-fixture'
ACTOR = smoke.UID
OTHER = '00000000-0000-4000-8000-000000000105'
PERMISSIONS = ['read', 'write', 'create', 'publish', 'category', 'media_read', 'media_write', 'users', 'audit', 'review']


def case(browser, origin, width, rejection, verification, actor_switch=False, role_switch=False):
    ctx = browser.new_context(viewport={'width': width, 'height': 968}, ignore_https_errors=True)
    state = {'actor': ACTOR, 'permissions': PERMISSIONS, 'verify': verification}
    posts, checks, rows, errors = [], [], {}, []
    def stored(payload):
        return dict(publication_id=payload['uid'], title=payload['title'], content=payload['content'],
                    version=1, state_version=0, status='draft', published_version=None,
                    category_id=payload.get('category_id'), cover_asset_id=None, metadata=dict(authors=[],bibliography=[],abstract=payload.get('metadata',{}).get('abstract',''),keywords=[]) if payload.get('metadata') else None)
    def handle(route):
        req = route.request
        path = urlsplit(req.url).path
        if not path.startswith('/api/editor/'):
            route.continue_()
            return
        def reply(data, status=200):
            route.fulfill(status=status, json=data, headers={'Cache-Control': 'no-store'})
        if path == '/api/editor/me':
            reply(dict(uid=state['actor'], role='admin', permissions=state['permissions']))
        elif path == '/api/editor/materials':
            reply(dict(items=[], next_before=None))
        elif path == '/api/editor/categories':
            reply(dict(items=[]))
        elif path == '/api/editor/drafts' and req.method == 'POST':
            payload = req.post_data_json
            posts.append(payload)
            if len(posts) == 1:
                if verification in ('match', 'conflict'):
                    rows[payload['uid']] = stored(payload)
                reply({}, 503)
            elif len(posts) == 2:
                reply({}, rejection)
            elif payload['uid'] in rows:
                reply({}, 409)
            else:
                rows[payload['uid']] = stored(payload)
                reply(rows[payload['uid']], 201)
        elif path.endswith('/initial-status'):
            checks.append(req.post_data_json)
            assert checks[-1] == posts[-1]
            status = state['verify']
            if actor_switch:
                state['actor'] = OTHER
            if role_switch:
                state['permissions'] = ['read']
            if status == 'match':
                reply(rows[checks[-1]['uid']])
            elif status == 404 or (status == 'late' and len(checks) == 1):
                reply({'code':'draft_creation_absent'}, 404)
                if status == 'late':
                    # The prior unknown request commits after the absence snapshot.
                    rows[posts[0]['uid']] = stored(posts[0])
            elif status == 'generic404':
                reply({'detail':'Not Found'}, 404)
            else:
                reply({}, status if isinstance(status, int) else 409)
        elif path.startswith('/api/editor/drafts/'):
            uid = path.split('/')[4]
            if path.endswith('/workflow'):
                reply(dict(publication_id=uid, draft_version=1, state_version=0, workflow_version=0,
                           required=False, status='none', history=[]))
            elif uid in rows:
                reply(rows[uid])
            else:
                reply({}, 404)
        else:
            reply(dict(items=[], next_before=None))
    ctx.route('**/*', handle)
    page = ctx.new_page()
    page.on('pageerror', lambda e: errors.append(str(e)))
    try:
        page.goto(origin+ENTRY)
        page.get_by_role('button', name='Новая статья', exact=True).click()
        title = page.locator('#editor-title')
        body = page.locator('#editor-body')
        title.fill('Исходный заголовок')
        fill_html(page,'<p>Исходный текст</p>')
        page.get_by_role('tab', name='Сведения и источники').click()
        page.get_by_label('Аннотация', exact=True).fill('Исходная аннотация')
        page.get_by_role('tab', name='Текст').click()
        page.get_by_role('button', name='Сохранить черновик', exact=True).click()
        expect(page.get_by_role('button', name='Повторить сохранение', exact=True)).to_be_enabled()
        with page.expect_response(lambda response: urlsplit(response.url).path == '/api/editor/drafts' and response.request.method == 'POST') as retry:
            page.get_by_role('button', name='Повторить сохранение', exact=True).click()
        assert retry.value.status == rejection and len(posts) == 2 and posts[0] == posts[1]
        if actor_switch:
            expect(page.get_by_text('Несохранённая статья принадлежит другой учётной записи.', exact=False)).to_be_visible(timeout=5000)
            assert len(posts) == 2 and len(checks) == 1
        elif role_switch:
            expect(page.get_by_text('Нет права создавать статьи в текущем сеансе.',exact=True)).to_be_visible(timeout=5000)
            assert len(posts) == 2 and len(checks) == 1
        elif verification in (404, 'late'):
            expect(body).to_be_editable(timeout=4000)
            expect(title).to_have_value('Исходный заголовок')
            expect_html(page,'<p>Исходный текст</p>')
            page.get_by_role('tab', name='Сведения и источники').click()
            expect(page.get_by_label('Аннотация', exact=True)).to_have_value('Исходная аннотация')
            page.get_by_label('Аннотация', exact=True).fill('Исправленная аннотация')
            page.get_by_role('tab', name='Текст').click()
            title.fill('Исправленный заголовок')
            fill_html(page,'<p>Исправленный текст</p>')
            page.get_by_role('tab', name='Публикация').click()
            page.locator('#create-slug').fill('novyy-adres')
            page.get_by_role('button', name='Сохранить черновик', exact=True).click()
            if verification == 'late':
                expect(page.get_by_role('button',name='Проверить сохранение',exact=True)).to_be_enabled()
                page.get_by_role('tab',name='Текст').click()
                expect_html(page,'<p>Исправленный текст</p>')
                expect(body).not_to_be_editable()
                assert len(checks)==2 and rows[posts[0]['uid']]['content']=='<p>Исходный текст</p>'
            else:
                expect(page).to_have_url(origin+ENTRY+'/drafts/'+posts[0]['uid'])
                page.get_by_role('tab',name='Сведения и источники').click()
                expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Исправленная аннотация')
            assert len(posts) == 3 and posts[2]['uid'] == posts[0]['uid'] and len(rows) == 1
        elif verification == 'match':
            expect(page).to_have_url(origin+ENTRY+'/drafts/'+posts[0]['uid'])
            expect_html(page,'<p>Исходный текст</p>')
            assert len(posts) == 2 and len(rows) == 1
        else:
            verify = page.get_by_role('button', name='Проверить сохранение', exact=True)
            expect(verify).to_be_enabled()
            expect(body).not_to_be_editable()
            expect_html(page,'<p>Исходный текст</p>')
            state['verify'] = verification
            verify.click()
            expect(verify).to_be_enabled()
            assert len(posts) == 2 and len(checks) == 2
            expect(body).not_to_be_editable()
        assert not errors, errors
    finally:
        ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, required=True)
    parser.add_argument('--port', type=int, default=19473)
    parser.add_argument('--red', type=int, choices=[409, 422])
    args = parser.parse_args()
    origin = f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-reconcile-') as work:
        cert, key = str(Path(work)/'cert.pem'), str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',key,'-out',cert], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port), smoke.make_handler(args.dist.resolve(strict=True), origin, [], editor_entry=ENTRY)) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert,key)
            server.socket = tls.wrap_socket(server.socket,server_side=True)
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    try:
                        if args.red:
                            case(browser,origin,1151,args.red,404)
                        else:
                            for width in (390,1151):
                                for rejection,verification in ((422,404),(409,404),(409,'match'),(409,'conflict'),(422,503),(409,403),(409,'generic404'),(409,'late')):
                                    case(browser,origin,width,rejection,verification)
                                case(browser,origin,width,409,'match',actor_switch=True)
                                case(browser,origin,width,409,404,role_switch=True)
                                print(f'PASS first-save reconciliation {width}: terminal rejection, verified absent/same UUID, exact owner match, differing/unknown/forbidden/account switch')
                    finally:
                        browser.close()
            finally:
                server.shutdown()
                thread.join()

if __name__ == '__main__':
    main()
