"""Actual built public reader: conservative Scripture quote typography, synthetic fixture."""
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

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
NOTE='logos-section-note-'+'a'*32
BODY=(
 '<h2 id="intro">«Название раздела» (Мф. 1:1)</h2>'
 '<p id="plain">Автор формулирует мысль: «Учебный пример текста для оформления» (Мф. 23:23). Затем обычный текст, не часть цитаты.</p>'
 '<p id="blocklead">Отдельная крупная цитата:</p><blockquote><p>Учебная цитата в отдельном абзаце.</p><p>Продолжение цитаты.</p></blockquote>'
 '<p id="mixed">«Начало <strong>жирного</strong> и <em>выделенного</em> текста» (2 Кор. 5:1–3). «Ещё один» (Ин. 1:1).</p>'
 '<p id="nested">«Внешняя «внутренняя» фраза» (Иез. 2:1).</p>'
 '<p id="title">«Название книги», «термин», «библиографический источник» (Фам. 3:4).</p>'
 '<p id="ordinary">«Ссылка на источник» <a data-logos-citation="true" href="https://example.test/fixture?x=1&amp;y=2" rel="noopener noreferrer">Источник</a>.</p>'
 '<p id="linked">«Фраза с <a href="#intro">внутренней ссылкой</a>» (Мф. 1:1).</p>'
 '<p id="code">«Фраза с <code>кодом</code>» (Мф. 1:1).</p>'
 '<p id="broken">«Перенос<br>строки» (Мф. 1:1).</p>'
 '<p id="note-call">«Текст со сноской»<sup><a href="#'+NOTE+'">[*]</a></sup>.</p>'
 '<p id="'+NOTE+'">Описание сноски: «не менять» (Мф. 2:3).</p>'
 '<figure><figcaption>«Название подписи» (Мф. 1:1)</figcaption></figure>'
 '<blockquote data-logos-block="callout"><strong>Выноска</strong><p>Служебное оформление сохраняется.</p></blockquote>'
 '<p id="last">Последний абзац для проверки позиции чтения.</p>'
)
EXPECTED={'plain':'«Учебный пример текста для оформления»','mixed':'«Начало жирного и выделенного текста»«Ещё один»','nested':'«Внешняя «внутренняя» фраза»'}
EXCLUDED=['#intro','#title','#ordinary','#linked','#code','#broken','#note-call','figcaption','blockquote','.article-footnotes']
PATH='/catalog/samples/sample'


def handler(dist,origin):
    previous=m.fixture
    def fixture(path,base):
        if path==m.API+'/publications/sample':return {'site':m.SITE,'item':{**m.CARD,'excerpt':'','content':BODY,'published_version':1}}
        return previous(path,base)
    m.fixture=fixture
    Base=m.make_handler(dist,origin,[],editor_entry='/fixture-editor')
    html=(dist/'index.html').read_text(encoding='utf-8')
    class Handler(Base):
        def do_GET(self):
            if urlsplit(self.path).path==PATH:
                body='<div class="site-shell public-prerender"><header class="site-header">Логос</header><main class="container"><article class="article-sheet"><header class="article-sheet__header"><h1>Стендовый материал</h1></header><div class="article-sheet__reading"><div class="article-sheet__content">'+BODY+'</div></div></article></main></div>'
                doc=html.replace('</head>','<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="'+origin+PATH+'"></head>',1).replace('<div id="app"></div>','<div id="app">'+body+'</div>',1)
                data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            super().do_GET()
    return Handler


def screenshot(page,screens,width):
    if screens:
        screens.mkdir(parents=True,exist_ok=True)
        page.evaluate("window.scrollTo(0,document.querySelector('#plain').getBoundingClientRect().top + scrollY - 110)")
        page.screenshot(path=str(screens/f'quotes-{width}.png'))


def run(origin,screens,baseline):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (320,390,1280):
            ctx=browser.new_context(viewport={'width':width,'height':800},ignore_https_errors=True,reduced_motion='reduce')
            blocked=[];errors=[]
            def route(r):
                if not r.request.url.startswith(origin+'/') or '/api/editor/' in r.request.url:blocked.append(r.request.url);r.abort();return
                r.continue_()
            ctx.route('**/*',route);ctx.add_init_script("window.__copies=[];Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>window.__copies.push(t)}})")
            page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(origin+PATH);expect(page.locator('.public-prerender')).to_have_count(0)
            root=page.locator('.article-sheet__content');expect(root.locator('#plain')).to_be_visible()
            if baseline:
                expect(root.locator('.article-scripture-quote')).to_have_count(0);screenshot(page,screens,width);ctx.close();continue
            for section,expected in EXPECTED.items():
                quote=root.locator('#'+section+' .article-scripture-quote');expect(quote.first).to_have_css('font-style','italic');assert ''.join(quote.all_text_contents())==expected
                expect(quote.first).to_have_css('color','rgb(49, 95, 76)')
            for section in EXCLUDED:expect(root.locator(section).locator('.article-scripture-quote')).to_have_count(0)
            assert root.locator('#mixed strong').text_content()=='жирного';assert root.locator('#mixed em').text_content()=='выделенного'
            # Exact published text, anchors and existing semantic formatting: the
            # only new nodes are spans, not links/IDs/paragraphs. Notes are checked below.
            differences=root.evaluate('''(el,html)=>{let t=document.createElement('template');t.innerHTML=html;return ['intro','plain','blocklead','mixed','nested','title','ordinary','linked','code','broken','last'].filter(id=>el.querySelector('#'+id).textContent!==t.content.querySelector('#'+id).textContent)}''',BODY)
            assert differences==[],differences
            expect(root.locator('#ordinary a')).to_have_attribute('href','https://example.test/fixture?x=1&y=2');expect(root.locator('#ordinary a')).to_have_attribute('data-logos-citation','true');expect(root.locator('#linked a')).to_have_attribute('href','#intro')
            expect(root.locator('blockquote:not([data-logos-block=callout])')).to_have_css('border-left-width','2px');expect(root.locator('blockquote:not([data-logos-block=callout])')).to_have_css('background-color','rgb(248, 250, 245)');expect(root.locator('blockquote[data-logos-block=callout]')).to_have_css('border-left-width','3px')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');screenshot(page,screens,width)
            # Actual selection across two inline nodes and the plain source text;
            # quote formatting must not alter the copied characters or citation.
            text=page.evaluate('''()=>{let p=document.querySelector('#mixed'),r=document.createRange();r.selectNodeContents(p);let s=getSelection();s.removeAllRanges();s.addRange(r);return s.toString()}''')
            assert text=='«Начало жирного и выделенного текста» (2 Кор. 5:1–3). «Ещё один» (Ин. 1:1).',text
            action=page.get_by_role('button',name='Цитировать выделенный фрагмент',exact=True);expect(action).to_be_enabled();action.click();expect(page.get_by_role('status').filter(has_text='Цитирование скопировано.')).to_be_visible();copy=page.evaluate('window.__copies.at(-1)');assert copy.startswith('«'+text+'»\n\n') and PATH in copy,copy
            marker=root.get_by_role('link',name='Сноска 1',exact=True);expect(marker).to_have_attribute('href','#'+NOTE);marker.click();aside=root.locator('.article-footnotes__inline');expect(aside).to_be_visible();assert 'Описание сноски: «не менять» (Мф. 2:3).' in aside.text_content();aside.get_by_role('link',name='К списку сносок').click();expect(root.locator('#'+NOTE)).to_be_focused();root.get_by_role('link',name='Вернуться к ссылке 1 на сноску 1').click();expect(marker).to_be_focused()
            assert not blocked and not errors,(blocked,errors);ctx.close()
            # Shared CSS styles explicit blockquote in the server HTML without JS;
            # plain guillemet text is intact, only the mounted reader decorates it.
            ctx=browser.new_context(viewport={'width':width,'height':800},ignore_https_errors=True,java_script_enabled=False);p=ctx.new_page();p.goto(origin+PATH);r=p.locator('.public-prerender .article-sheet__content');expect(r.locator('#plain')).to_contain_text(EXPECTED['plain']);expect(r.locator('.article-scripture-quote')).to_have_count(0);expect(r.locator('blockquote:not([data-logos-block=callout])')).to_have_css('border-left-width','2px');expect(r.locator('#note-call a')).to_have_attribute('href','#'+NOTE);assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');ctx.close()
            print(f'PASS reading quotes width={width}: plain/mixed/nested, titles/links/notes unchanged, exact selection+clipboard, native no-JS blockquote',flush=True)
        browser.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);p.add_argument('--screenshots',type=Path);p.add_argument('--baseline',action='store_true');args=p.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-reading-quotes-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler(dist,origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:run(origin,args.screenshots,args.baseline)
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
