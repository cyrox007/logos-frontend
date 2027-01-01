"""Optional real combined HTTPS/PostgreSQL first-save acceptance on a disposable stand.

The operator supplies one synthetic editor session cookie and explicitly enables
this test. Its only writes are two attempts for one uniquely identified synthetic
article. No production host, no real publication, no private content.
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
    posts, statuses, errors = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width':1151,'height':968},ignore_https_errors=True)
        try:
            ctx.add_cookies([{'name':'__Secure-logos-editor','value':token,'domain':'127.0.0.1','path':'/api/editor','secure':True,'httpOnly':True,'sameSite':'Strict'}])
            def handle(route):
                req = route.request
                if not req.url.startswith(origin + '/'):
                    route.abort();return
                if req.method == 'POST' and urlsplit(req.url).path == '/api/editor/drafts':
                    posts.append(req.post_data_json)
                    response = route.fetch()
                    statuses.append(response.status)
                    if len(posts) == 1:
                        # Commit at the actual server, then deliberately lose only the response.
                        route.abort();return
                    route.fulfill(response=response);return
                route.continue_()
            ctx.route('**/*',handle)
            page=ctx.new_page();page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(origin+entry)
            page.get_by_role('button',name='Новая статья',exact=True).click()
            expect(page.locator('#editor-body')).to_be_visible()
            assert not posts
            page.locator('#editor-title').fill('Синтетическая отмена')
            page.locator('#editor-body').fill('Не сохранять')
            page.once('dialog',lambda dialog:dialog.accept())
            page.get_by_role('link',name='К каталогу',exact=True).click()
            expect(page).to_have_url(origin+entry)
            assert not posts
            page.get_by_role('button',name='Новая статья',exact=True).click()
            page.locator('#editor-title').fill('Синтетическая комбинированная статья')
            page.locator('#editor-body').fill('Первый текст через реальный PostgreSQL')
            page.get_by_role('tab',name='Публикация',exact=True).click()
            page.locator('#create-slug').fill(slug)
            page.get_by_role('tab',name='Сведения и источники',exact=True).click()
            page.get_by_label('Аннотация',exact=True).fill('Синтетическая аннотация первого сохранения')
            assert not posts
            page.get_by_role('button',name='Сохранить черновик',exact=True).click()
            expect(page.get_by_text('Сохранение не подтверждено. Повторите сохранение:',exact=False)).to_be_visible(timeout=15000)
            assert statuses == [201] and len(posts)==1
            page.get_by_role('button',name='Повторить сохранение',exact=True).click()
            uid=posts[0]['uid']
            expect(page).to_have_url(origin+entry+'/drafts/'+uid,timeout=15000)
            assert statuses == [201,200] and len(posts)==2 and posts[0]==posts[1]
            expect_html(page,'<p>Первый текст через реальный PostgreSQL</p>')
            page.get_by_role('tab',name='Сведения и источники',exact=True).click()
            expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Синтетическая аннотация первого сохранения')
            response=page.request.get(origin+'/api/editor/drafts/'+uid,headers={'Origin': origin})
            assert response.status==200
            body=response.json()
            assert body['publication_id']==uid and body['version']==1 and body['state_version']==0 and body['status']=='draft' and body['published_version'] is None
            assert body['content']=='<p>Первый текст через реальный PostgreSQL</p>' and body['metadata']['abstract']=='Синтетическая аннотация первого сохранения'
            assert not errors,errors
            print('PASS combined HTTPS/PostgreSQL: no opening/cancel POST; first text+metadata commit; lost response; replay 200, same UID/payload, version1 and no publication; editor reopened with saved fields.')
        finally:
            ctx.close();browser.close()


if __name__=='__main__':main()
