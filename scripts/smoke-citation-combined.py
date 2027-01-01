"""Optional actual HTTPS/PostgreSQL editor citation roundtrip. Synthetic fixtures only."""
import os
import re
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect
from editor_test_html import expect_html

ORIGINAL = (
    '<p id="call-one">Тезис <a data-logos-citation="true" href="https://example.test/body?x=1&amp;y=2">Источник</a>'
    '<sup><a href="#note-one">[1]</a></sup></p>'
    '<ol><li id="note-one"><a href="https://example.test/first" data-logos-citation="true">Первый источник</a> '
    '<a href="https://example.test/second" data-logos-citation="true">Второй источник</a> '
    '<a href="#call-one">Назад</a></li></ol>'
)
EDITED = ORIGINAL.replace('Тезис ', 'Уточнение: Тезис ', 1)


def main():
    origin = os.environ['LOGOS_EDITOR_TEST_HTTPS']
    parsed = urlsplit(origin)
    dsn = urlsplit(os.environ['LOGOS_EDITOR_TEST_DSN'])
    if (parsed.scheme != 'https' or parsed.hostname != '127.0.0.1' or not parsed.port
            or origin != f'https://127.0.0.1:{parsed.port}' or dsn.hostname != '127.0.0.1'
            or not dsn.path.endswith('_test')):
        raise SystemExit('Explicit disposable loopback HTTPS/PostgreSQL test required')
    token = os.environ['LOGOS_COMBINED_TEST_TOKEN']
    entry = os.environ.get('LOGOS_COMBINED_EDITOR_PATH', '/editor')
    slug = 'combined-fixture-' + uuid4().hex
    external, errors, writes = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={'width': 1151, 'height': 968}, ignore_https_errors=True)
        try:
            ctx.add_cookies([{'name': '__Secure-logos-editor', 'value': token, 'domain': '127.0.0.1',
                              'path': '/api/editor', 'secure': True, 'httpOnly': True, 'sameSite': 'Strict'}])
            def handle(route):
                req = route.request
                if not req.url.startswith(origin + '/'):
                    external.append('external-request'); route.abort(); return
                if req.method in ('POST', 'PUT') and urlsplit(req.url).path.startswith('/api/editor/drafts'):
                    writes.append(req.post_data_json)
                route.continue_()
            ctx.route('**/*', handle)
            page = ctx.new_page(); page.on('pageerror', lambda error: errors.append(type(error).__name__))
            page.goto(origin + entry)
            page.get_by_role('button', name='Новая статья', exact=True).click()
            page.locator('#editor-title').fill('Синтетическая проверка цитат')
            page.get_by_role('button', name='HTML-исходник', exact=True).click()
            page.locator('#editor-body-source').fill(ORIGINAL)
            page.get_by_role('button', name='HTML-исходник', exact=True).click()
            body = page.locator('#editor-body')
            expect(body).to_have_attribute('contenteditable', 'true')
            expect(body.locator('a[data-logos-citation=true]')).to_have_count(3)
            page.get_by_role('tab', name='Публикация').click()
            page.locator('#create-slug').fill(slug)
            page.get_by_role('tab', name='Текст').click()
            page.get_by_role('button', name='Сохранить черновик', exact=True).click()
            uid = writes[0]['uid'] if writes else None
            if not uid:
                expect(page).to_have_url(re.compile(r'/drafts/[0-9a-f-]+$'), timeout=15000)
                uid = writes[0]['uid']
            expect(page).to_have_url(origin + entry + '/drafts/' + uid, timeout=15000)
            endpoint = origin + '/api/editor/drafts/' + uid
            def get_saved(version, content):
                response = page.request.get(endpoint, headers={'Origin': origin}); assert response.status == 200
                value = response.json()
                assert value['publication_id'] == uid and value['version'] == version
                assert value['content'] == content and value['published_version'] is None
                assert value['status'] == 'draft'
                preview = page.request.get(endpoint + '?view=preview', headers={'Origin': origin})
                assert preview.status == 200
                html = preview.json()['html']
                assert html.count('data-logos-citation="true"') == 3
                assert html.count('rel="noopener noreferrer"') == 3
                assert 'href="#logos-section-note-one"' in html and 'href="#logos-section-call-one"' in html
                assert 'https://example.test/body?x=1&amp;y=2' in html
            get_saved(1, ORIGINAL)
            expect_html(page, ORIGINAL)
            body.locator('#call-one').evaluate('''el=>{el.closest('[contenteditable=true]').focus(); const r=document.createRange(); r.setStart(el.firstChild,0);r.setEnd(el.firstChild,0);const s=getSelection();s.removeAllRanges();s.addRange(r)}''')
            page.keyboard.insert_text('Уточнение: ')
            expect_html(page, EDITED)
            page.get_by_role('button', name='Сохранить черновик', exact=True).click()
            expect(page.locator('.draft-save-toast')).to_contain_text('версия 2')
            get_saved(2, EDITED)
            page.reload(); expect(body).to_have_attribute('contenteditable', 'true'); expect_html(page, EDITED)
            assert len(writes) == 2 and writes[0]['content'] == ORIGINAL and writes[1]['content'] == EDITED
            assert not external and not errors
            print('PASS actual HTTPS/PostgreSQL citation create/edit/reload: v1→v2, exact raw 3 marked URLs, safe server preview 3 canonical rel, internal note/return, no external browser request or publication')
        finally:
            ctx.close(); browser.close()


if __name__ == '__main__':
    main()
