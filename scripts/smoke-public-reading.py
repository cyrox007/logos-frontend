"""Public category paragraphs and authored figures in built SSR/SPA reading views.

Only synthetic text/diagrams. The default fixture is used in CI; --origin
runs the same assertions on a disposable actual backend/PG HTTPS stand.
"""
import argparse
from html import escape
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
CATEGORY_PATH='/catalog/samples'
from parallel_lane_fixture import TOPOLOGY, full_scale_parallel
ARTICLE_PATH=CATEGORY_PATH+'/sample'
DESCRIPTION='Первый абзац. '+('Синтетическое предложение. '*24)+'\n\nВторой абзац <script>NO_EXECUTE</script>.\n\nТретий абзац. Последнее слово.'
SEO='Отдельное краткое поисковое описание'
DIAGRAMS=(
    '<figure><figcaption>Схема стенда</figcaption><ol data-logos-block="flow">'
    '<li><strong>Начало</strong></li><li><b>↓</b><strong>Следующий этап</strong></li>'
    '<li><b>↓</b><strong>Завершение</strong></li></ol></figure>'
    '<ol data-logos-block="flow"><li><strong>Обычный первый</strong></li>'
    '<li><strong>Обычный второй</strong></li></ol>'
    '<figure><figcaption>Сравнение стенда</figcaption><table data-logos-block="table">'
    '<thead><tr><th>Линия А</th><th>Линия Б</th></tr></thead><tbody>'
    '<tr><td>А1 ↓ А2</td><td>Б1 ↓ Б2</td></tr><tr><td>'+('Длинноеслово'*8)+'</td><td>Вторая ячейка</td></tr>'
    '</tbody></table></figure>'
    '<figure><figcaption>Широкая таблица</figcaption><table data-logos-block="table">'
    '<thead><tr><th>1</th><th>2</th><th>3</th><th>4</th><th>5</th></tr></thead>'
    '<tbody><tr><td>А</td><td>Б</td><td>В</td><td>Г</td><td>Д</td></tr></tbody></table></figure>'
    '<figure><figcaption>Две независимые ветви</figcaption><p><strong>Общий узел</strong></p>'
    '<ol data-logos-block="flow-lanes" role="list"><li><strong>Север</strong><ol data-logos-block="flow-lane" role="list">'
    '<li><b>↓</b> <strong>Альфа</strong><p>Описание слева</p></li><li>Бета</li></ol></li>'
    '<li><strong>Юг</strong><ol data-logos-block="flow-lane" role="list"><li><b>↓</b> Гамма</li></ol></li></ol></figure>'
    '<figure><figcaption>Три независимые группы</figcaption><ol data-logos-block="flow-lanes" role="list">'
    '<li><strong>Первая</strong><ol data-logos-block="flow-lane" role="list"><li>Шаг 1</li><li><b>↓</b> Шаг 2</li></ol></li>'
    '<li><strong>Вторая</strong><ol data-logos-block="flow-lane" role="list"><li>Шаг 3</li><li>Шаг 4</li></ol></li>'
    '<li><strong>Третья</strong><ol data-logos-block="flow-lane" role="list"><li>Шаг 5</li><li><b>↓</b> Шаг 6</li></ol></li></ol></figure>'

)+full_scale_parallel(role=True)


def fixture_handler(dist,origin):
    base_fixture=public_smoke.fixture
    def fixture(path,base_origin):
        response=base_fixture(path,base_origin)
        if path==public_smoke.API+'/categories/samples':
            return {**response,'item':{**response['item'],'description':DESCRIPTION,'seo_description':SEO}}
        if path==public_smoke.API+'/publications/sample':
            return {**response,'item':{**response['item'],'content':DIAGRAMS}}
        return response
    public_smoke.fixture=fixture
    base=public_smoke.make_handler(dist,origin,[],editor_entry='/workspace-reading-fixture')
    html=(dist/'index.html').read_text(encoding='utf-8')
    class Handler(base):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path in (CATEGORY_PATH,ARTICLE_PATH):
                doc=html.replace('</head>',f'<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="{origin+path}"><meta name="description" content="{SEO}"></head>',1)
                doc=re.sub(r'<noscript>.*?</noscript>','',doc,flags=re.S)
                if path==CATEGORY_PATH:
                    body='<main class="container"><h1>Стендовая рубрика</h1><p class="category-description">'+escape(DESCRIPTION)+'</p><a href="'+ARTICLE_PATH+'">Стендовый материал</a></main>'
                else:
                    body='<main class="container"><article class="article-sheet"><h1>Стендовый материал</h1><div class="article-sheet__reading"><div class="article-sheet__content">'+DIAGRAMS+'</div></div></article></main>'
                body='<div class="site-shell public-prerender"><header class="site-header"><nav class="site-header__nav"><a href="/">Главная</a></nav></header>'+body+'<footer class="footer">Логос</footer></div>'
                doc=doc.replace('<div id="app"></div>','<div id="app">'+body+'</div>')
                data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            return super().do_GET()
    return Handler


def check_category(page,width,hydrated):
    if hydrated:expect(page.locator('.public-prerender')).to_have_count(0)
    else:expect(page.locator('.public-prerender')).to_be_visible()
    desc=page.locator('.category-description')
    expect(desc).to_be_visible(timeout=15000)
    assert desc.text_content()==DESCRIPTION
    expect(desc).to_have_css('white-space','pre-line')
    assert '\n\nВторой абзац' in desc.inner_text()
    assert '\n\nТретий абзац' in desc.inner_text()
    assert not desc.locator('script').count()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')


def check_diagrams(page,width,hydrated):
    if hydrated:expect(page.locator('.public-prerender')).to_have_count(0)
    else:expect(page.locator('.public-prerender')).to_be_visible()
    content=page.locator('.article-sheet__content')
    expect(content).to_be_visible(timeout=15000)
    authored=content.locator('figure').filter(has_text='Схема стенда')
    expect(authored.locator('figcaption')).to_have_text('Схема стенда')
    nodes=authored.locator('ol[data-logos-block="flow"] > li')
    expect(nodes).to_have_count(3)
    for i in (1,2):
        node=nodes.nth(i); marker=node.locator(':scope > b')
        expect(marker).to_have_text('↓')
        assert node.evaluate('el=>getComputedStyle(el,"::before").content')=='none'
        assert marker.evaluate('el=>getComputedStyle(el).position')=='absolute'
        assert marker.evaluate('''el=>{const r=el.getBoundingClientRect(),n=el.parentElement.getBoundingClientRect(),p=el.parentElement.previousElementSibling.getBoundingClientRect();return r.top>=p.bottom-2 && r.bottom<=n.top+2}''')
    ordinary=content.locator(':scope > ol[data-logos-block="flow"] > li').last
    assert '↓' in ordinary.evaluate('el=>getComputedStyle(el,"::before").content')
    compare=content.locator('figure').filter(has_text='Сравнение стенда')
    expect(compare.locator('figcaption')).to_have_text('Сравнение стенда')
    table=compare.locator('table[data-logos-block="table"]')
    expect(table.locator('thead th')).to_have_count(2)
    expect(table.locator('tbody tr')).to_have_count(2)
    assert table.evaluate('el=>getComputedStyle(el).display')=='table'
    assert table.evaluate('el=>getComputedStyle(el).tableLayout')=='fixed'
    assert table.evaluate('el=>el.getBoundingClientRect().width <= el.parentElement.clientWidth+1')
    assert table.evaluate('''el=>Array.from(el.querySelectorAll('td,th')).every(c=>c.scrollWidth<=c.clientWidth+1)''')
    expect(table.locator('tbody tr').first).to_have_text('А1 ↓ А2Б1 ↓ Б2')
    assert authored.locator('figcaption').evaluate('el=>parseFloat(getComputedStyle(el).fontWeight)')>=600
    if hydrated:
        region=content.locator('figure').filter(has_text='Широкая таблица').get_by_role('region',name='Широкая таблица 1. Горизонтальная прокрутка')
        expect(region).to_be_visible()
        region.focus();expect(region).to_be_focused()
        if width<=390:
            assert region.evaluate('el=>el.scrollWidth>el.clientWidth')
            region.press('ArrowRight')
            region.evaluate('el=>el.scrollTo(el.scrollWidth,0)')
            assert region.evaluate('el=>el.scrollLeft>0')
    for caption,count,arrows in [('Две независимые ветви',2,2),('Три независимые группы',3,2)] + [(f'Синтетическая схема {n}',len(lanes),sum(len(a) for _,a in lanes)) for n,_,lanes in TOPOLOGY]:
        figure=content.locator('figure').filter(has_text=caption)
        outer=figure.locator('ol[data-logos-block="flow-lanes"]')
        expect(outer).to_have_attribute('role','list')
        expect(outer.locator(':scope > li')).to_have_count(count)
        expect(outer.locator('ol[data-logos-block="flow-lane"]')).to_have_count(count)
        expect(outer.locator('ol[data-logos-block="flow-lane"] > li > b')).to_have_count(arrows)
        assert outer.evaluate('el=>getComputedStyle(el).display')=='grid'
        rects=outer.locator(':scope > li').evaluate_all('nodes=>nodes.map(e=>({x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y}))')
        if count==3 and width<=600:
            assert all(abs(r['x']-rects[0]['x'])<1 for r in rects) and rects[0]['y']<rects[1]['y']<rects[2]['y']
        else:
            assert all(abs(r['y']-rects[0]['y'])<1 for r in rects) and all(a['x']<b['x'] for a,b in zip(rects,rects[1:]))
        assert outer.locator('ol[data-logos-block="flow-lane"] > li').evaluate_all("nodes=>nodes.every(e=>e.innerText.trim() && e.scrollWidth<=e.clientWidth+1 && getComputedStyle(e,'::before').content==='none')")
        assert outer.locator('ol[data-logos-block="flow-lane"] > li > b').evaluate_all("nodes=>nodes.every(e=>e.textContent==='↓' && getComputedStyle(e).position==='absolute')")
    # Full-scale synthetic fixture: three figures, 36 nodes/cells incl. shared
    # top, 21 literal arrows, exact per-lane counts, no injected edges.
    cells=arrows=0
    for number,shared,lanes in TOPOLOGY:
        figure=content.locator('figure').filter(has_text=f'Синтетическая схема {number}')
        expect(figure.locator(':scope > p')).to_have_count(int(shared))
        outer=figure.locator('ol[data-logos-block="flow-lanes"]')
        for lane,(steps,expected_arrows) in enumerate(lanes):
            inner=outer.locator('ol[data-logos-block="flow-lane"]').nth(lane)
            expect(inner.locator(':scope > li')).to_have_count(steps)
            expect(inner.locator(':scope > li > b')).to_have_count(len(expected_arrows))
            assert inner.locator(':scope > li').evaluate_all("nodes=>nodes.map((e,i)=>e.querySelector(':scope > b')?i+1:null).filter(Boolean)")==list(expected_arrows)
            cells+=steps;arrows+=len(expected_arrows)
        cells+=int(shared)
    assert (cells,arrows)==(36,21)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')


def context(browser,origin,width,js=True,gate=None,initial=()):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True,
                            java_script_enabled=js,reduced_motion='reduce')
    outside=[];editor=[]
    def route_guard(route):
        url=route.request.url;path=urlsplit(url).path
        if not url.startswith(origin+'/'):outside.append(url);route.abort();return
        if path.startswith('/api/editor/'):editor.append(path);route.abort();return
        if gate is not None and gate['hold'] and path.startswith('/js/app.') and path in initial:
            gate['held'].append(route);return
        route.continue_()
    ctx.route('**/*',route_guard)
    return ctx,outside,editor


def initial_scripts(dist):
    return set(re.findall(r'<script[^>]+src="([^"]+)"',(dist/'index.html').read_text(encoding='utf-8')))


def check(browser,origin,dist,width,screens=None):
    ctx,outside,editor=context(browser,origin,width,False)
    page=ctx.new_page()
    try:
        page.goto(origin+CATEGORY_PATH);check_category(page,width,False)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+CATEGORY_PATH)
        page.goto(origin+ARTICLE_PATH);check_diagrams(page,width,False)
        expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+ARTICLE_PATH)
        if screens:
            page.screenshot(path=str(screens/f'figures-no-js-{width}.png'))
            for label,n in [('Две независимые ветви',2),('Три независимые группы',3)]+[(f'Синтетическая схема {n}',n+10) for n,_,_ in TOPOLOGY]:
                page.locator('.article-sheet__content figure').filter(has_text=label).screenshot(path=str(screens/f'parallel-{n}-nojs-{width}.png'))
        assert not outside and not editor
    finally:ctx.close()
    # Actual SPA category and article after mounting, no duplicate shell.
    ctx,outside,editor=context(browser,origin,width)
    page=ctx.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    try:
        page.goto(origin+CATEGORY_PATH,wait_until='domcontentloaded');check_category(page,width,True)
        page.goto(origin+ARTICLE_PATH,wait_until='domcontentloaded');check_diagrams(page,width,True)
        expect(page.locator('.site-header')).to_have_count(1);expect(page.locator('.footer')).to_have_count(1)
        if screens:
            page.screenshot(path=str(screens/f'figures-hydrated-{width}.png'))
            for label,n in [('Две независимые ветви',2),('Три независимые группы',3)]+[(f'Синтетическая схема {n}',n+10) for n,_,_ in TOPOLOGY]:
                page.locator('.article-sheet__content figure').filter(has_text=label).screenshot(path=str(screens/f'parallel-{n}-mounted-{width}.png'))
        assert not outside and not editor and not errors,(outside,editor,errors)
    finally:ctx.close()
    # CategoryPage is eagerly bundled, so hold/fail the real entry script.
    # SSR stays readable before Vue; a normal browser reload recovers an
    # entry-script failure. The separate initial-route smoke covers lazy
    # chunk failure and the in-app Retry mechanism on actual lazy routes.
    for fail in (False,True):
        gate={'hold':True,'held':[]}
        ctx,outside,editor=context(browser,origin,width,True,gate,initial_scripts(dist));page=ctx.new_page()
        try:
            page.goto(origin+CATEGORY_PATH,wait_until='commit')
            for _ in range(150):
                if gate['held']:break
                page.wait_for_timeout(50)
            assert gate['held'],'No actual entry script captured'
            check_category(page,width,False)
            expect(page.locator('link[rel=canonical]')).to_have_attribute('href',origin+CATEGORY_PATH)
            gate['hold']=False
            for held in gate['held']:
                if fail:held.fulfill(status=503,content_type='text/plain',body='Fixture lazy route unavailable')
                else:held.continue_()
            if fail:
                page.wait_for_load_state('domcontentloaded')
                check_category(page,width,False)
                page.reload(wait_until='domcontentloaded')
            check_category(page,width,True)
            expect(page.locator('.site-header')).to_have_count(1);expect(page.locator('.footer')).to_have_count(1)
            assert not outside and not editor
        finally:ctx.close()
    print(f'PASS reading width={width}: complete 3 paragraphs, SSR no-JS/entry-delay/entry-503/reload/SPA, caption + literal/ordinary flow arrows, two lanes, wide table scroll',flush=True)


def run(origin,dist,screens):
    if screens:screens.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        try:
            for width in (320,390,1151,1280):check(browser,origin,dist,width,screens)
        finally:browser.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473)
    parser.add_argument('--origin');parser.add_argument('--screenshots',type=Path);args=parser.parse_args()
    dist=args.dist.resolve(strict=True);assert (dist/'index.html').is_file()
    if args.origin:
        p=urlsplit(args.origin);assert p.scheme=='https' and p.hostname=='127.0.0.1' and not p.path and not p.query and not p.fragment
        run(args.origin,dist,args.screenshots);return
    origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-reading-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),fixture_handler(dist,origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:run(origin,dist,args.screenshots)
            finally:server.shutdown();thread.join()


if __name__=='__main__':main()
