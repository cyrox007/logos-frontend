"""Real built header with default and long authoritative menu on loopback HTTPS.

Synthetic API navigation projection; backend tests cover true visibility and aliases.
No external origins, real site data or authentication are used.
"""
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

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
public_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_smoke)

DEFAULT = [{'label': label, 'path': path} for label, path in [
    ('Главная', '/'), ('Каталог знаний', '/catalog'), ('Словарь', '/dictionary'),
    ('Источники', '/sources'), ('О проекте', '/#principles'),
]]
CUSTOM = [*DEFAULT, {'label': 'Информация', 'path': '/info/fixture'},
          {'label': 'Спецпроект', 'path': '/projects/culture'}, {'label': 'Курс', 'path': '/projects/parish'}]
ROOTS = [{'label': f'Рубрика стенда {i:02} — большое название для меню',
          'path': f'/catalog/rubric-fixture-{i:02}'} for i in range(12)]
MENU = CUSTOM + ROOTS


def geometry(nav):
    return nav.evaluate('''n => ({width:n.clientWidth,scrollWidth:n.scrollWidth,height:n.clientHeight,
        scrollHeight:n.scrollHeight,top:n.getBoundingClientRect().top,bottom:n.getBoundingClientRect().bottom,
        right:n.getBoundingClientRect().right})''')


def assert_menu(nav, expected):
    expect(nav.locator('a')).to_have_count(len(expected))
    assert nav.locator('a').evaluate_all('rows => rows.map(a => ({label:a.textContent.trim(),path:a.getAttribute("href")}))') == expected


def check(browser, origin, state, width, screenshots):
    mobile = width <= 650
    ctx = browser.new_context(viewport={'width': width, 'height': 800}, ignore_https_errors=True,
                              has_touch=mobile, reduced_motion='reduce')
    external, errors = [], []
    def allow(route):
        if route.request.url.startswith(origin + '/'):
            route.continue_()
        else:
            external.append(route.request.url); route.abort()
    ctx.route('**/*', allow)
    page = ctx.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    def header_bounds():
        return page.locator('.site-header').evaluate('''header => {
            const brand=header.querySelector('.site-header__brand').getBoundingClientRect();
            const menu=header.querySelector('.site-header__menu').getBoundingClientRect();
            return {document:document.documentElement.scrollWidth, viewport:innerWidth,
                brandLeft:brand.left, brandRight:brand.right, menuLeft:menu.left,
                menuRight:menu.right, menuHeight:menu.height};
        }''')
    def assert_header():
        dims = header_bounds()
        assert dims['document'] <= width + 1 and dims['viewport'] == width, dims
        assert dims['brandLeft'] >= 0 and dims['brandRight'] <= width + 1, dims
        if mobile:
            assert dims['menuRight'] <= width + 1 and dims['menuLeft'] >= dims['brandRight'] - 1, dims
            assert dims['menuHeight'] >= 44, dims
    def open_menu():
        if mobile:
            button = page.get_by_role('button', name='Открыть меню')
            assert_header()
            button.focus(); button.press('Enter')
            expect(page.get_by_role('button', name='Закрыть меню')).to_have_attribute('aria-expanded', 'true')
            assert_header()
            page.get_by_role('button', name='Закрыть меню').press('Enter')
            expect(button).to_have_attribute('aria-expanded', 'false')
            button.tap()
            expect(page.get_by_role('button', name='Закрыть меню')).to_have_attribute('aria-expanded', 'true')
            assert_header()
            return page.get_by_role('navigation', name='Мобильная навигация')
        return page.get_by_role('navigation', name='Основная навигация')
    def load(expected):
        with page.expect_response(lambda response: response.url == origin + public_smoke.API + '/settings' and response.status == 200):
            page.goto(origin + '/materials')
        assert_header()
        nav = open_menu()
        assert_menu(nav, expected)
        expect(nav).to_be_visible()
        return nav
    try:
        state['menu'] = None
        default_nav = load(DEFAULT)
        assert_header()
        assert geometry(default_nav)['scrollWidth'] <= geometry(default_nav)['width'] + 1
        state['menu'] = MENU
        nav = load(MENU)
        dim = geometry(nav)
        assert dim['scrollWidth'] <= dim['width'] + 1, dim
        assert dim['right'] <= width + 1 and dim['bottom'] <= 801, dim
        assert_header()
        assert dim['scrollHeight'] > dim['height'], dim  # Genuine overflowing menu, not a short fixture.
        first, last = nav.locator('a').first, nav.locator('a').last
        first.focus()
        for _ in range(len(MENU)-1):
            page.keyboard.press('Tab')
        expect(last).to_be_focused()
        assert last.evaluate('''a => {const r=a.getBoundingClientRect(), n=a.closest('nav').getBoundingClientRect();
            return r.top >= n.top-1 && r.bottom <= n.bottom+1 && r.right <= innerWidth+1}'''), dim
        assert last.evaluate('a => getComputedStyle(a).outlineStyle') != 'none'
        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshots / f'long-menu-{width}.png'))
        # Keyboard activation and touch activation both go through the real Vue router.
        if mobile:
            last.tap()
        else:
            last.press('Enter')
        expect(page).to_have_url(origin + ROOTS[-1]['path'])
        expect(page.get_by_role('heading', name=ROOTS[-1]['label'], exact=True)).to_be_visible()
        if mobile:
            expect(page.get_by_role('button', name='Открыть меню')).to_have_attribute('aria-expanded', 'false')
        # The reported overflow also occurs on the article route, independent of
        # the catalogue grid or the dynamically projected menu.
        page.goto(origin + '/catalog/samples/sample', wait_until='domcontentloaded')
        expect(page.locator('.article-sheet__content')).to_be_visible()
        assert_header()
        if screenshots:
            page.screenshot(path=str(screenshots / f'article-header-{width}.png'))
        article_nav = open_menu()
        assert_menu(article_nav, MENU)
        assert_header()
        assert not errors, errors
        assert not external, external
        print(f'PASS width={width}: default + {len(MENU)} custom/root links, bounded scroll, keyboard focus, {"touch" if mobile else "Enter"} route; {dim}')
    finally:
        ctx.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=Path('dist'))
    parser.add_argument('--port', type=int, default=19473)
    parser.add_argument('--screenshots', type=Path)
    args = parser.parse_args()
    dist = args.dist.resolve(strict=True)
    assert (dist / 'index.html').is_file() and 1024 <= args.port <= 65534
    origin = f'https://127.0.0.1:{args.port}'
    state = {'menu': None}
    base_fixture = public_smoke.fixture
    def fixture(path, base_origin):
        if path == public_smoke.API + '/settings':
            return {'settings': {**base_fixture(path, base_origin)['settings'], 'menu': state['menu']}}
        for i, row in enumerate(ROOTS):
            if path == public_smoke.API + '/categories/' + row['path'].rsplit('/', 1)[-1]:
                return {'site': public_smoke.SITE, 'item': {**public_smoke.CATEGORY,
                        'id': f'00000000-0000-4000-8000-{i+100:012d}', 'title': row['label'],
                        'slug': row['path'].rsplit('/', 1)[-1]}}
        return base_fixture(path, base_origin)
    public_smoke.fixture = fixture
    with TemporaryDirectory(prefix='logos-public-menu-') as work:
        cert, key = str(Path(work) / 'cert.pem'), str(Path(work) / 'key.pem')
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-subj', '/CN=127.0.0.1', '-addext', 'subjectAltName=IP:127.0.0.1',
                        '-keyout', key, '-out', cert], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        handler = public_smoke.make_handler(dist, origin, [])
        with ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(cert, key)
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            thread = Thread(target=server.serve_forever); thread.start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch()
                    try:
                        for width in (320, 390, 768, 1280, 1440):
                            check(browser, origin, state, width, args.screenshots)
                    finally:
                        browser.close()
            finally:
                server.shutdown(); thread.join()


if __name__ == '__main__':
    main()
