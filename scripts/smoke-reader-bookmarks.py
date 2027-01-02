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
TOC_PATH = '/catalog/samples/reader-toc'
TOC_IMAGE = base.API + '/publications/' + base.UID + '/images/' + SECOND_UID
TEXT = 'Учебный текст для проверки чтения. Здесь помещено несколько предложений, чтобы показать поведение длинной статьи. '
BODY = ''.join(f'<h2 id="section-{n}">Раздел {n}. Чтение и исследование</h2>' + ''.join(f'<p>{TEXT * 4} Абзац {n}.{i}.</p>' for i in range(1, 5)) + ('<img src="/reading-fixture.svg" alt="Стендовая иллюстрация">' if n == 1 else '') for n in range(1, 9))

# The exact legacy structure: an image-only H3 (whose zoom label is injected
# by the real component), then a numbered caption incorrectly marked H3.
TOC_BODY = BODY.replace(
    '<img src="/reading-fixture.svg" alt="Стендовая иллюстрация">',
    f'<h3 id="media-heading"><img src="{TOC_IMAGE}" alt="Стендовая иллюстрация"></h3>'
    '<h3 id="caption-heading"><em>Рис. 5. Подпись иллюстрации и источник.</em></h3>'
    '<figure><figcaption><h4 id="semantic-caption">Подпись внутри фигуры</h4></figcaption>'
    f'<img src="{TOC_IMAGE}" alt="Другая иллюстрация"></figure>'
    '<h3 id="genuine-caption-word">Рис. 5. История рисунка</h3>'
    '<h4 id="genuine-depth"><span aria-hidden="true">★ </span>Настоящий подраздел</h4>'
)


def run_toc(origin, released, screenshots, chromium):
    released.set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**({'executable_path': chromium} if chromium else {}))
        try:
            for width, motion in ((320, 'no-preference'), (390, 'no-preference'), (390, 'reduce'), (1280, 'no-preference')):
                mobile = width <= 950
                ctx = browser.new_context(viewport={'width': width, 'height': 850}, ignore_https_errors=True, has_touch=mobile, reduced_motion=motion)
                errors, external = [], []
                def request(route):
                    if not route.request.url.startswith(origin + '/'):
                        external.append(route.request.url); route.abort(); return
                    route.continue_()
                ctx.route('**/*', request)
                page = ctx.new_page(); page.on('pageerror', lambda e: errors.append(str(e)))
                try:
                    page.goto(origin + TOC_PATH, wait_until='domcontentloaded')
                    root = page.locator('.article-sheet__content'); expect(root).to_be_visible()
                    nav = page.locator('#article-contents-nav'); expect(nav).to_be_attached()
                    expect(root.locator('#media-heading img')).to_have_count(1)
                    expect(root.locator('#caption-heading')).to_have_text('Рис. 5. Подпись иллюстрации и источник.')
                    expect(root.locator('#semantic-caption')).to_have_text('Подпись внутри фигуры')
                    expect(nav.locator('a')).to_have_count(10)
                    expect(nav.locator('a[href="#media-heading"],a[href="#caption-heading"],a[href="#semantic-caption"]')).to_have_count(0)
                    expect(nav.locator('a[href="#genuine-caption-word"]')).to_have_text('Рис. 5. История рисунка')
                    expect(nav.locator('a[href="#genuine-depth"]')).to_have_text('Настоящий подраздел')
                    expect(nav.locator('a[href="#genuine-depth"]')).to_have_class('article-aside__subitem')
                    bookmark = page.get_by_role('button', name='Закладки', exact=False)
                    toggle = page.locator('.article-aside__toc-toggle')
                    if mobile:
                        expect(nav).to_have_attribute('inert','')
                        expect(nav).to_have_attribute('aria-hidden','true')
                        expect(nav).not_to_be_visible()
                        page.evaluate("""() => {
                          window.tocTransitions=[];
                          const nav=document.querySelector('#article-contents-nav');
                          for (const event of ['transitionrun','transitionend']) nav.addEventListener(event,e=>window.tocTransitions.push([event,e.propertyName]));
                        }""")
                        before_scroll = page.evaluate('scrollY')
                        toggle.tap(); expect(toggle).to_have_attribute('aria-expanded','true')
                        expect(nav).to_be_visible(); expect(nav).not_to_have_attribute('inert','')
                        if motion == 'reduce':
                            assert nav.evaluate("e=>getComputedStyle(e).transitionProperty==='none' && getComputedStyle(e).transitionDuration.split(',').every(x=>parseFloat(x)<=0.001)")
                        else:
                            page.wait_for_function("window.tocTransitions.some(x=>x[0]==='transitionrun'&&x[1]==='transform')")
                            page.wait_for_function("window.tocTransitions.some(x=>x[0]==='transitionend'&&x[1]==='transform')")
                        assert page.evaluate('scrollY') == before_scroll
                        expect(nav.locator('[aria-current="location"]')).to_be_focused()
                        assert page.evaluate("""() => {
                          const nav=document.querySelector('#article-contents-nav'), a=document.querySelector('.article-aside__toc-toggle'), b=document.querySelector('.reader-tools__toggle');
                          const nr=nav.getBoundingClientRect(),ar=a.getBoundingClientRect(),br=b.getBoundingClientRect();
                          return nr.bottom<=Math.min(ar.top,br.top)+1 && nr.left>=0 && nr.right<=innerWidth+1 && br.right<=ar.left && nr.top>=0 && nav.scrollHeight>nav.clientHeight && document.documentElement.scrollWidth<=innerWidth+1;
                        }""")
                        if screenshots:page.screenshot(path=str(screenshots / f'toc-{width}-{motion}-open.png'))
                        # Genuine touch swipe inside the independent long TOC.
                        box=nav.bounding_box();x=box['x']+box['width']/2;y=box['y']+box['height']-60
                        cdp=ctx.new_cdp_session(page)
                        cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':x,'y':y}]})
                        for n in range(1,7):
                            cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'x':x,'y':y-n*25}]})
                        cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
                        page.wait_for_function("document.querySelector('#article-contents-nav').scrollTop > 0")
                        assert page.evaluate('scrollY') == before_scroll
                        # Escape returns focus and immediately removes links from tab order.
                        page.keyboard.press('Escape'); expect(toggle).to_be_focused()
                        expect(nav).to_have_attribute('inert','');expect(nav).not_to_be_visible()
                        if motion != 'reduce':
                            assert nav.evaluate("e=>getComputedStyle(e).transform") != 'none'
                        if screenshots:page.screenshot(path=str(screenshots / f'toc-{width}-{motion}-closed.png'))
                        toggle.tap();expect(nav).to_be_visible();bookmark.tap()
                        expect(page.get_by_role('region',name='Закладки статьи')).to_be_visible()
                        expect(nav).not_to_be_visible();expect(nav).to_have_attribute('inert','')
                        toggle.tap();expect(page.get_by_role('region',name='Закладки статьи')).not_to_be_visible();expect(nav).to_be_visible()
                    else:
                        expect(toggle).not_to_be_visible();expect(nav).to_be_visible();expect(nav).not_to_have_attribute('inert','')
                        if screenshots:page.screenshot(path=str(screenshots / 'toc-desktop.png'))
                    nav.get_by_role('link',name='Настоящий подраздел').click()
                    expect(page).to_have_url(origin + TOC_PATH + '#genuine-depth');expect(root.locator('#genuine-depth')).to_be_focused()
                    if mobile:expect(nav).not_to_be_visible()
                    # Even a removed outline item remains an addressable authored anchor.
                    page.goto(origin + TOC_PATH + '#caption-heading',wait_until='domcontentloaded')
                    expect(root.locator('#caption-heading')).to_have_text('Рис. 5. Подпись иллюстрации и источник.')
                    expect(page).to_have_url(origin + TOC_PATH + '#caption-heading')
                    expect(root.locator('#caption-heading')).to_be_in_viewport()
                    expect(nav.locator('a[href="#section-1"]')).to_have_attribute('aria-current','location')
                    assert not errors and not external,(errors,external)
                    print(f'PASS TOC {width} {motion}: imported image/caption excluded, original anchors, real hierarchy, independent touch scroll, focus/escape, animation and non-overlap',flush=True)
                finally:ctx.close()
        finally:browser.close()


def run_bookmark_motion(origin, released, screenshots, chromium):
    released.set()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**({'executable_path': chromium} if chromium else {}))
        try:
            for width, motion in ((320, 'no-preference'), (390, 'no-preference'), (390, 'reduce'), (1280, 'no-preference'), (1280, 'reduce')):
                mobile = width <= 950
                ctx = browser.new_context(viewport={'width': width, 'height': 850}, ignore_https_errors=True, has_touch=mobile, reduced_motion=motion)
                errors, external = [], []
                def allow(route):
                    if route.request.url.startswith(origin + '/'):route.continue_()
                    else:external.append(route.request.url);route.abort()
                ctx.route('**/*', allow)
                page=ctx.new_page();page.on('pageerror',lambda e: errors.append(str(e)))
                try:
                    page.goto(origin+TOC_PATH,wait_until='domcontentloaded')
                    root=page.locator('.article-sheet__content');expect(root).to_be_visible()
                    toggle=page.get_by_role('button',name='Закладки',exact=False);expect(toggle).to_be_visible()
                    panel=page.locator('#article-bookmarks');wrap=page.locator('.reader-tools__panel-wrap')
                    # Fail on the old bare v-show implementation while reporting its actual computed style.
                    if not wrap.count():
                        toggle.click();expect(panel).to_be_visible()
                        old=panel.evaluate('e=>({display:getComputedStyle(e).display,transition:getComputedStyle(e).transitionDuration})')
                        raise AssertionError(f'Bookmark panel switched display immediately: {old}')
                    expect(panel).to_have_attribute('inert','')
                    expect(panel).to_have_attribute('aria-hidden','true')
                    expect(panel).not_to_be_visible()
                    if not mobile:
                        assert wrap.evaluate('e=>e.getBoundingClientRect().height')<=1
                    page.evaluate("""() => {
                      window.bookmarkMotion=[];
                      const wrap=document.querySelector('.reader-tools__panel-wrap');
                      for(const event of ['transitionrun','transitionend','transitioncancel'])
                        wrap.addEventListener(event,e=>{if(e.target===wrap)window.bookmarkMotion.push([event,e.propertyName]);});
                    }""")
                    property_name='transform' if mobile else 'grid-template-rows'
                    page.wait_for_function('Array.from(document.querySelectorAll(".article-sheet__content img")).every(i=>i.complete && i.naturalWidth>0)')
                    # Wait for the existing route entrance animation, which can temporarily
                    # establish a containing block for fixed controls. Measure the settled page.
                    page.wait_for_function('getComputedStyle(document.querySelector(".article-page__layout")).transform==="none"')
                    page.evaluate('window.scrollTo({top:0,behavior:"instant"})')
                    toggle.evaluate('e=>e.focus({preventScroll:true})')
                    expect(toggle).to_be_focused()
                    geometry=page.evaluate("""() => {
                      const b=document.querySelector('.article-sheet__content').getBoundingClientRect();
                      const t=document.querySelector('.reader-tools__toggle').getBoundingClientRect();
                      return {scroll:scrollY, article:[b.left,b.width],toggle:[t.left,t.top,t.right,t.bottom]};
                    }""")
                    page.keyboard.press('Enter')
                    expect(toggle).to_have_attribute('aria-expanded','true')
                    expect(panel).not_to_have_attribute('inert','')
                    expect(panel).not_to_have_attribute('aria-hidden','true')
                    expect(panel).to_be_visible()
                    if motion=='reduce':
                        assert wrap.evaluate("e=>getComputedStyle(e).transitionProperty==='none'")
                    else:
                        page.wait_for_function('p=>window.bookmarkMotion.some(x=>x[0]==="transitionrun"&&x[1]===p)',arg=property_name)
                        page.wait_for_function('p=>window.bookmarkMotion.some(x=>x[0]==="transitionend"&&x[1]===p)',arg=property_name)
                    assert wrap.evaluate('e=>Number(getComputedStyle(e).opacity)')==1
                    if mobile:
                        # Both existing toggles remain reachable and the panel never covers them.
                        assert page.evaluate("""() => {
                          const p=document.querySelector('#article-bookmarks').getBoundingClientRect(),
                          b=document.querySelector('.reader-tools__toggle').getBoundingClientRect(),
                          t=document.querySelector('.article-aside__toc-toggle').getBoundingClientRect();
                          return p.bottom<=Math.min(b.top,t.top)+1 && p.left>=0 && p.right<=innerWidth+1 && b.right<=t.left && document.documentElement.scrollWidth<=innerWidth+1;
                        }""")
                    else:
                        assert wrap.evaluate('e=>e.getBoundingClientRect().height')>40
                    assert page.evaluate('scrollY')==geometry['scroll'],(geometry,page.evaluate('scrollY'))
                    assert root.evaluate('e=>{let b=e.getBoundingClientRect();return [b.left,b.width]}')==geometry['article']
                    if screenshots:page.screenshot(path=str(screenshots/f'bookmarks-motion-{width}-{motion}-open.png'))
                    # Keyboard reaches first action; Escape restores toggle immediately, removes
                    # the outgoing panel from tab order while the visual close completes.
                    page.keyboard.press('Tab');expect(panel.get_by_role('button',name='Поставить закладку',exact=False)).to_be_focused()
                    page.evaluate('window.bookmarkMotion=[]')
                    page.keyboard.press('Escape');expect(toggle).to_be_focused();expect(toggle).to_have_attribute('aria-expanded','false')
                    expect(panel).to_have_attribute('inert','');expect(panel).to_have_attribute('aria-hidden','true')
                    if motion!='reduce':
                        page.wait_for_function('p=>window.bookmarkMotion.some(x=>x[0]==="transitionrun"&&x[1]===p)',arg=property_name)
                        page.wait_for_function('p=>window.bookmarkMotion.some(x=>x[0]==="transitionend"&&x[1]===p)',arg=property_name)
                    expect(panel).not_to_be_visible()
                    if not mobile:assert wrap.evaluate('e=>e.getBoundingClientRect().height')<=1
                    assert page.evaluate('scrollY')==geometry['scroll'],(geometry,page.evaluate('scrollY'))
                    # Rapid open-close-open while motion is in flight must settle open
                    # rather than replaying a stale transition callback or losing focus.
                    page.evaluate("""async() => {
                      let t=document.querySelector('.reader-tools__toggle');
                      t.click();await new Promise(r=>setTimeout(r,45));
                      t.click();await new Promise(r=>setTimeout(r,45));t.click();
                    }""")
                    expect(toggle).to_have_attribute('aria-expanded','true')
                    expect(panel).not_to_have_attribute('inert','')
                    page.wait_for_function('Number(getComputedStyle(document.querySelector(".reader-tools__panel-wrap")).opacity)===1')
                    expect(panel).to_be_visible()
                    # Outside content tap closes; no overlay/backdrop extra space and no
                    # bookmark mutation. Focus returns to the toggle on background tap.
                    panel.get_by_role('button',name='Поставить закладку',exact=False).focus()
                    heading=page.locator('.article-sheet__header h1')
                    if mobile:heading.tap()
                    else:heading.click()
                    expect(toggle).to_have_attribute('aria-expanded','false');expect(panel).not_to_be_visible()
                    expect(toggle).to_be_focused()
                    if mobile:
                        toggle.tap();expect(panel).to_be_visible()
                        toc=page.locator('.article-aside__toc-toggle');nav=page.locator('#article-contents-nav')
                        toc.tap();expect(toc).to_have_attribute('aria-expanded','true')
                        expect(panel).to_have_attribute('inert','');expect(panel).not_to_be_visible()
                        expect(nav).to_be_visible();expect(nav.locator('[aria-current="location"]')).to_be_focused()
                        toggle.tap();expect(panel).to_be_visible();expect(nav).not_to_be_visible()
                        expect(nav).to_have_attribute('inert','')
                        assert page.evaluate('document.elementFromPoint(document.querySelector(".reader-tools__toggle").getBoundingClientRect().left+8,document.querySelector(".reader-tools__toggle").getBoundingClientRect().top+8).closest(".reader-tools__toggle")!==null')
                        toggle.focus();page.keyboard.press('Escape');expect(panel).not_to_be_visible();expect(toggle).to_be_focused()
                    assert not [c for c in ctx.cookies() if c['name']==COOKIE]
                    assert not errors and not external,(errors,external)
                    print(f'PASS bookmarks motion {width} {motion}: open/close actual transition, rapid reversal, outside/Escape, focus, scroll, no mutation or TOC collision',flush=True)
                finally:ctx.close()
        finally:browser.close()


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
    parser.add_argument('--toc-only', action='store_true')
    parser.add_argument('--bookmark-motion-only', action='store_true')
    args = parser.parse_args()
    if args.screenshots: args.screenshots.mkdir(parents=True, exist_ok=True)
    origin = f'https://127.0.0.1:{args.port}'
    old_fixture = base.fixture
    def fixture(path, url):
        if path == base.API + '/bootstrap':
            payload = old_fixture(path,url); payload['latest_publications'] = [{**base.CARD, 'slug':'reader-long', 'title':'Длинная статья: синтетический пример чтения'}]; return payload
        if path in (base.API + '/publications/reader-long', base.API + '/publications/reader-other', base.API + '/publications/reader-toc'):
            other = path.endswith('reader-other')
            return {'site': base.SITE, 'item': {**base.CARD, 'id': SECOND_UID if other else base.UID, 'slug': 'reader-toc' if path.endswith('reader-toc') else ('reader-other' if other else 'reader-long'), 'title': 'Длинная статья: синтетический пример чтения', 'content': TOC_BODY if path.endswith('reader-toc') else BODY, 'collections': [] if other else [{**base.PROJECTS[0], 'previous':None, 'next':{'slug':'reader-other','title':'Другая стендовая статья','category_slug':'samples'}}]}}
        return old_fixture(path, url)
    base.fixture = fixture
    observed, released = [], Event()
    with TemporaryDirectory() as work:
        cert, key = str(Path(work)/'cert.pem'), str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        handler = base.make_handler(args.dist.resolve(strict=True), origin, observed)
        class Handler(handler):
            def do_GET(self):
                if urlsplit(self.path).path in ('/reading-fixture.svg', TOC_IMAGE):
                    released.wait(30)
                    body = b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="2500"><rect width="200" height="2500" fill="#d5e4d6"/></svg>'
                    self.send_response(200); self.send_header('Content-Type','image/svg+xml'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(body); return
                return super().do_GET()
        with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); tls.load_cert_chain(cert,key); server.socket = tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever); thread.start()
            try:
                if not args.toc_only and not args.bookmark_motion_only: run(origin, observed, released, args.screenshots, args.chromium)
                if not args.bookmark_motion_only:run_toc(origin, released, args.screenshots, args.chromium)
                if not args.toc_only:run_bookmark_motion(origin, released, args.screenshots, args.chromium)
            finally: released.set(); server.shutdown(); thread.join()

if __name__ == '__main__': main()
