"""Exercise the real public SPA on a disposable HTTPS synthetic article fixture."""
import argparse
import importlib.util
import ssl
import subprocess
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('smoke_build', Path(__file__).with_name('smoke-build.py'))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
COOKIE = '__Secure-logos-bookmarks'
SECOND_UID = '00000000-0000-4000-8000-000000000099'
PATH = '/catalog/samples/reader-long'
SECOND = '/catalog/samples/reader-other'
TEXT = 'Учебный текст для проверки чтения. Здесь помещено несколько предложений, чтобы показать поведение длинной статьи. '
BODY = ''.join(f'<h2 id="section-{n}">Раздел {n}. Чтение и исследование</h2>' + ''.join(f'<p>{TEXT * 4} Абзац {n}.{i}.</p>' for i in range(1, 5)) + ('<img src="/reading-fixture.svg" alt="Стендовая иллюстрация">' if n == 1 else '') for n in range(1, 9))


def run(origin, observed, released, screenshots, chromium):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**({'executable_path': chromium} if chromium else {}))
        try:
            for width in (320, 390, 1280):
                ctx = browser.new_context(viewport={'width': width, 'height': 850}, ignore_https_errors=True, reduced_motion='reduce')
                errors, external, api_cookies, mutations = [], [], [], []
                def request(route):
                    req = route.request
                    if not req.url.startswith(origin + '/'):
                        external.append(req.url); route.abort(); return
                    if req.method != 'GET': mutations.append(req.method)
                    if '/api/' in req.url: api_cookies.append(req.all_headers().get('cookie', ''))
                    route.continue_()
                ctx.route('**/*', request)
                page = ctx.new_page()
                page.on('pageerror', lambda e: errors.append(str(e)))
                root = page.locator('.article-sheet__content')
                progress = page.get_by_role('progressbar', name='Прогресс чтения статьи')
                toggle = page.get_by_role('button', name='Закладки', exact=False)
                def cookies(): return [c for c in ctx.cookies() if c['name'] == COOKIE]
                def pos(): return int(progress.get_attribute('aria-valuenow'))
                def goto(path):
                    page.goto(origin + path, wait_until='domcontentloaded'); expect(root).to_be_visible(); expect(progress).to_be_attached()
                def scroll(fraction):
                    page.evaluate('f => { const r=document.querySelector(".article-sheet__content").getBoundingClientRect(); window.scrollTo(0,scrollY+r.top+(r.height-innerHeight)*f-100); }', fraction)
                def panel(): return page.get_by_role('region', name='Закладки статьи')
                def open_panel():
                    if not panel().is_visible(): toggle.click()
                    expect(panel()).to_be_visible()
                try:
                    released.clear()
                    goto(PATH)
                    expect(progress).to_have_attribute('aria-valuenow', '0')
                    assert not cookies(), cookies()
                    scroll(.55); page.wait_for_function('Number(document.querySelector(".reader-progress").getAttribute("aria-valuenow")) > 35')
                    before = pos()
                    # Release a real delayed image; ResizeObserver updates without further scrolling input.
                    released.set(); page.wait_for_function('document.querySelector(".article-sheet__content img").naturalHeight > 0')
                    page.wait_for_function('before => Number(document.querySelector(".reader-progress").getAttribute("aria-valuenow")) !== before', arg=before)
                    page.keyboard.press('PageDown'); page.wait_for_timeout(300)
                    mid = pos(); assert 0 < mid < 100, mid
                    open_panel(); panel().get_by_role('button', name='Поставить закладку', exact=False).click()
                    expect(panel().get_by_text('Закладка 1', exact=False)).to_be_visible()
                    saved = cookies(); assert len(saved) == 1 and saved[0]['secure'] and saved[0]['sameSite'] == 'Lax' and saved[0]['path'] == '/catalog', saved
                    assert len(saved[0]['value']) < 1000 and 'Раздел' not in saved[0]['value'] and 'Учебный' not in saved[0]['value'], saved
                    # Duplicate save at unchanged location is rejected without another bookmark.
                    panel().get_by_role('button', name='Поставить закладку', exact=False).click()
                    expect(panel().get_by_text('Здесь уже есть закладка.')).to_be_visible()
                    assert panel().evaluate('e => e.getBoundingClientRect().right <= innerWidth && e.getBoundingClientRect().left >= 0 && e.scrollWidth <= e.clientWidth + 1')
                    if screenshots: page.screenshot(path=str(screenshots / f'reader-{width}-bookmarks.png'))
                    page.keyboard.press('Escape'); expect(panel()).not_to_be_visible()
                    scroll(.9); page.wait_for_function('Number(document.querySelector(".reader-progress").getAttribute("aria-valuenow")) > 75')
                    open_panel(); panel().get_by_role('button', name='Поставить закладку', exact=False).click()
                    expect(panel().get_by_text('Закладка 2', exact=False)).to_be_visible()
                    # Reload does not auto-scroll or write cookie; explicit jump restores location.
                    page.goto(origin + '/', wait_until='domcontentloaded'); link = page.get_by_role('link', name='Длинная статья: синтетический пример чтения', exact=False).first; expect(link).to_be_visible(); page.evaluate('window.readerTestMarker = 1'); link.click(); expect(page).to_have_url(origin + PATH); expect(root).to_be_visible(); assert page.evaluate('window.readerTestMarker') is None; open_panel(); panel().get_by_role('button', name='Закладка 1', exact=False).click(); expect(panel()).not_to_be_visible()
                    page.wait_for_function('Number(document.querySelector(".reader-progress").getAttribute("aria-valuenow")) > 20')
                    assert abs(pos() - mid) <= 5, (mid, pos())
                    anchored_text = page.evaluate('document.activeElement.textContent')
                    if screenshots: page.screenshot(path=str(screenshots / f'reader-{width}-progress.png'))
                    # Resize reflows text and the same bookmark anchors to its block.
                    page.set_viewport_size({'width': 390 if width == 1280 else 1280, 'height': 720})
                    page.wait_for_timeout(100); open_panel(); panel().get_by_role('button', name='Закладка 1', exact=False).click()
                    assert page.evaluate('document.activeElement.matches(".article-sheet__content p, .article-sheet__content h2, .article-sheet__content")')
                    assert page.evaluate('document.activeElement.textContent') == anchored_text
                    page.set_viewport_size({'width': width, 'height': 850})
                    # Existing TOC still works and correctly updates progress.
                    page.evaluate('window.readerTestMarker = 2')
                    if width < 950: page.get_by_role('button', name='Оглавление', exact=True).click()
                    page.get_by_role('navigation', name='Оглавление статьи').get_by_role('link', name='Раздел 7.', exact=False).click()
                    expect(page).to_have_url(origin + PATH + '#section-7'); assert page.evaluate('window.readerTestMarker') == 2
                    page.wait_for_function('Number(document.querySelector(".reader-progress").getAttribute("aria-valuenow")) > 60')
                    page.evaluate('window.scrollTo(0,document.documentElement.scrollHeight)'); expect(progress).to_have_attribute('aria-valuenow','100')
                    assert page.evaluate('Array.from(document.querySelectorAll(".article-page, .reader-tools, .reader-tools__panel, .article-aside__toc, .reader-progress")).every(e => e.getBoundingClientRect().right <= innerWidth + 1 && e.getBoundingClientRect().left >= -1)')
                    if width > 320: assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    # Different UUID isolated; malformed data ignored without passive rewrite.
                    page.get_by_role('link', name='Следующая: Другая стендовая статья').click(); expect(page).to_have_url(origin + SECOND); expect(root).to_be_visible(); assert page.evaluate('window.readerTestMarker') == 2; open_panel(); expect(panel().get_by_text('Пока нет закладок в этой статье.')).to_be_visible()
                    panel().get_by_role('button', name='Поставить закладку', exact=False).click(); expect(panel().get_by_text('Закладка 1', exact=False)).to_be_visible()
                    goto('/lecture/samples/reader-long'); expect(page).to_have_url(origin + PATH); open_panel(); panel().get_by_role('button', name='Удалить закладку 2').click(); expect(panel().get_by_text('Закладка 2', exact=False)).not_to_be_visible()
                    panel().get_by_role('button', name='Очистить закладки на устройстве').click(); panel().get_by_role('button', name='Отмена').click(); expect(panel().get_by_text('Закладка 1', exact=False)).to_be_visible()
                    panel().get_by_role('button', name='Очистить закладки на устройстве').click(); panel().get_by_role('button', name='Удалить все', exact=True).click(); assert not cookies()
                    ctx.add_cookies([{'name': COOKIE, 'value': 'broken', 'domain': '127.0.0.1', 'path': '/catalog', 'secure': True, 'sameSite': 'Lax'}])
                    goto(PATH); open_panel(); expect(panel().get_by_text('Пока нет закладок в этой статье.')).to_be_visible(); assert cookies()[0]['value'] == 'broken'
                    assert not any(COOKIE in cookie for cookie in api_cookies), api_cookies
                    # A full bounded cookie cannot silently evict previously chosen places.
                    full = '1~' + '~'.join(f'{base.UID}.abcd0000.0.{i * 100}' for i in range(12))
                    ctx.add_cookies([{'name': COOKIE, 'value': full, 'domain': '127.0.0.1', 'path': '/catalog', 'secure': True, 'sameSite': 'Lax'}])
                    panel().press('Escape'); open_panel(); panel().get_by_role('button', name='Поставить закладку', exact=False).click()
                    expect(panel().get_by_text('Лимит: 12 закладок на устройстве.', exact=False)).to_be_visible(); assert cookies()[0]['value'] == full
                    assert page.evaluate('document.querySelector(".reader-tools__toggle").getBoundingClientRect().right <= (document.querySelector(".article-aside__toc-toggle").getBoundingClientRect().left || innerWidth)')
                    assert not mutations and not external and not errors, (mutations, external, errors)
                    assert not any(path.startswith('/api/editor/') for _, path in observed), observed
                    print(f'PASS reader {width}: dynamic progress/image/resize/TOC, home/legacy entry and SPA transitions, same-origin scoped cookie, duplicate/jump/reload/delete/clear/foreign/malformed/limit', flush=True)
                finally:
                    released.set(); ctx.close()
        finally: browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=Path('dist'))
    parser.add_argument('--port', type=int, default=19473)
    parser.add_argument('--screenshots', type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    if args.screenshots: args.screenshots.mkdir(parents=True, exist_ok=True)
    origin = f'https://127.0.0.1:{args.port}'
    old_fixture = base.fixture
    def fixture(path, url):
        if path == base.API + '/bootstrap':
            payload = old_fixture(path,url); payload['latest_publications'] = [{**base.CARD, 'slug':'reader-long', 'title':'Длинная статья: синтетический пример чтения'}]; return payload
        if path in (base.API + '/publications/reader-long', base.API + '/publications/reader-other'):
            other = path.endswith('reader-other')
            return {'site': base.SITE, 'item': {**base.CARD, 'id': SECOND_UID if other else base.UID, 'slug': 'reader-other' if other else 'reader-long', 'title': 'Длинная статья: синтетический пример чтения', 'content': BODY, 'collections': [] if other else [{**base.PROJECTS[0], 'previous':None, 'next':{'slug':'reader-other','title':'Другая стендовая статья','category_slug':'samples'}}]}}
        return old_fixture(path, url)
    base.fixture = fixture
    observed, released = [], Event()
    with TemporaryDirectory() as work:
        cert, key = str(Path(work)/'cert.pem'), str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        handler = base.make_handler(args.dist.resolve(strict=True), origin, observed)
        class Handler(handler):
            def do_GET(self):
                if urlsplit(self.path).path == '/reading-fixture.svg':
                    released.wait(30)
                    body = b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="2500"><rect width="200" height="2500" fill="#d5e4d6"/></svg>'
                    self.send_response(200); self.send_header('Content-Type','image/svg+xml'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body); return
                return super().do_GET()
        with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(cert,key); server.socket = tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever); thread.start()
            try: run(origin, observed, released, args.screenshots, args.chromium)
            finally: released.set(); server.shutdown(); thread.join()

if __name__ == '__main__': main()
