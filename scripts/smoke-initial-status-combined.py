"""Optional actual combined HTTPS/PostgreSQL first-create recovery (R03).
Only disposable loopback fixture; seed a control publication with slug stable-fixture.
"""
import os
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect
from editor_test_html import expect_html


def main():
    origin = os.environ['LOGOS_EDITOR_TEST_HTTPS']
    parsed = urlsplit(origin)
    if (parsed.scheme != 'https' or parsed.hostname != '127.0.0.1' or not parsed.port
            or origin != f'https://127.0.0.1:{parsed.port}' or not os.environ.get('LOGOS_EDITOR_TEST_DSN')):
        raise SystemExit('Explicit disposable loopback HTTPS/PostgreSQL test required')
    token = os.environ['LOGOS_COMBINED_TEST_TOKEN']
    entry = os.environ.get('LOGOS_COMBINED_EDITOR_PATH', '/editor')
    if not entry.startswith('/') or entry.count('/') != 1:
        raise SystemExit('Expected one local editor path segment')
    slug = 'combined-fixture-' + uuid4().hex
    posts, states, checks, errors = [], [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width':1151,'height':968},ignore_https_errors=True)
        try:
            ctx.add_cookies([{'name':'__Secure-logos-editor','value':token,'domain':'127.0.0.1','path':'/api/editor','secure':True,'httpOnly':True,'sameSite':'Strict'}])
            def handle(route):
                req = route.request
                if not req.url.startswith(origin + '/'):
                    route.abort();return
                path = urlsplit(req.url).path
                if req.method == 'POST' and path == '/api/editor/drafts':
                    posts.append(req.post_data_json)
                    if len(posts) == 1:
                        # Simulate unavailable gateway BEFORE dispatch; result unknown to UI.
                        states.append(503)
                        route.fulfill(status=503,json={'detail':'Стендовая недоступность'});return
                    response = route.fetch()
                    states.append(response.status)
                    route.fulfill(response=response);return
                if req.method == 'POST' and path.endswith('/initial-status'):
                    payload = req.post_data_json
                    response = route.fetch()
                    checks.append((payload,response.status,response.json().get('code')))
                    route.fulfill(response=response);return
                route.continue_()
            ctx.route('**/*',handle)
            page=ctx.new_page()
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(origin+entry)
            page.get_by_role('button',name='Новая статья',exact=True).click()
            page.locator('#editor-title').fill('Синтетическая проверка восстановления')
            page.locator('#editor-body').fill('Исходный текст сохраняется')
            page.get_by_role('tab',name='Публикация').click()
            page.locator('#create-slug').fill('stable-fixture')
            page.get_by_role('tab',name='Сведения и источники').click()
            page.get_by_label('Аннотация',exact=True).fill('Исходная аннотация')
            page.get_by_role('tab',name='Текст').click()
            assert not posts
            page.get_by_role('button',name='Сохранить черновик',exact=True).click()
            expect(page.get_by_role('button',name='Повторить сохранение',exact=True)).to_be_enabled(timeout=15000)
            page.get_by_role('button',name='Повторить сохранение',exact=True).click()
            expect(page.locator('#editor-body')).to_be_editable(timeout=15000)
            assert states == [503,409] and posts[0]==posts[1] and checks==[(posts[0],404,'draft_creation_absent')]
            expect_html(page,'<p>Исходный текст сохраняется</p>')
            page.get_by_role('tab',name='Сведения и источники').click()
            expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Исходная аннотация')
            page.get_by_role('tab',name='Публикация').click()
            page.locator('#create-slug').fill(slug)
            page.get_by_role('button',name='Сохранить черновик',exact=True).click()
            uid=posts[0]['uid']
            expect(page).to_have_url(origin+entry+'/drafts/'+uid,timeout=15000)
            assert states == [503,409,201] and len(posts)==3 and posts[2]['uid']==uid
            response=page.request.get(origin+'/api/editor/drafts/'+uid,headers={'Origin': origin})
            assert response.status==200
            saved=response.json()
            assert saved['publication_id']==uid and saved['version']==1 and saved['state_version']==0 and saved['status']=='draft' and saved['published_version'] is None
            assert saved['content']=='<p>Исходный текст сохраняется</p>' and saved['metadata']['abstract']=='Исходная аннотация'
            assert not errors,errors
            print('PASS R03 combined HTTPS/PostgreSQL: pre-dispatch 503, real occupied slug409, owner-scoped authoritative404, preserved body/metadata and corrected same UID, real201 and v1 readback.')
        finally:
            ctx.close();browser.close()

if __name__=='__main__':main()
