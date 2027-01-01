"""Actual built public reader inset contract using synthetic content only."""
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
gspec=importlib.util.spec_from_file_location('gallery_smoke',Path(__file__).with_name('smoke-image-viewer.py'))
g=importlib.util.module_from_spec(gspec);gspec.loader.exec_module(g)
PATH='/catalog/samples/sample'
PHOTO=g.IMAGES[0]
NOTE='logos-section-note-'+'a'*32
BODY=(
 '<h2 id="intro">Введение</h2><p id="sample-text">Автор предлагает рассмотреть учебный пример. В этой части приводятся обычные абзацы, чтобы проверить комфортную ширину чтения на небольшом мобильном экране. '
 'В библиотеке должны сохраняться исходный текст, размеры шрифта, межстрочные интервалы, ссылки и смысловые разделы. ' 'Второе предложение продолжается на той же странице.</p>'
 '<p id="quote">Авторская фраза: «Синтетический пример оформления цитаты» (Мф. 23:23).<sup><a href="#'+NOTE+'">[*]</a></sup></p>'
 '<p id="long-word">'+('Длинноесловобезразделителей'*8)+'</p>'
 '<figure><img src="'+PHOTO+'" alt="Синтетическая иллюстрация"><figcaption>Стендовая подпись</figcaption></figure>'
 '<h2 id="table-section">Таблица</h2><table data-logos-block="table"><thead><tr>'+''.join('<th>Глава '+str(i)+'</th>' for i in range(1,7))+'</tr></thead><tbody><tr>'+''.join('<td>Учебная ячейка '+str(i)+'</td>' for i in range(1,7))+'</tr></tbody></table>'
 '<p id="'+NOTE+'">Учебное примечание для проверки исходного якоря.</p><p>Конец статьи.</p>'
)


def handler(dist,origin):
    previous=m.fixture
    def fixture(path,base):
        if path==m.API+'/publications/sample':return {'site':m.SITE,'item':{**m.CARD,'excerpt':'','title':'Чтение без лишних полей','content':BODY,'published_version':1}}
        return previous(path,base)
    m.fixture=fixture
    Base=m.make_handler(dist,origin,[],editor_entry='/fixture-editor')
    html=(dist/'index.html').read_text(encoding='utf-8')
    class Handler(Base):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path==PHOTO:
                self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(g.LAND)));self.end_headers();self.wfile.write(g.LAND);return
            if path==PATH:
                body='<div class="site-shell public-prerender"><header class="site-header"><div class="container site-header__inner">Логос</div></header><main class="container"><nav class="breadcrumbs"><a href="/">Главная</a></nav><article class="article-sheet"><header class="article-sheet__header"><h1>Чтение без лишних полей</h1><p>Опубликовано: <time datetime="2026-01-01">2026-01-01</time></p><p class="article-export-actions"><a href="'+m.API+'/publications/sample/pdf?expected_version=1">Скачать PDF</a></p></header><div class="article-sheet__reading"><div class="article-sheet__content">'+BODY+'</div></div></article></main></div>'
                doc=html.replace('</head>','<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="'+origin+PATH+'"></head>',1).replace('<div id="app"></div>','<div id="app">'+body+'</div>',1)
                data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            super().do_GET()
    return Handler


def measure(page):
    return page.evaluate('''() => {let d=document.querySelector('.article-sheet__content'),r=d.getBoundingClientRect(),s=document.querySelector('.article-sheet').getBoundingClientRect(),p=d.querySelector('#sample-text'),h=document.querySelector('.article-sheet__header h1'),hbox=h.getBoundingClientRect(),header=document.querySelector('.site-header__inner').getBoundingClientRect();return {left:r.left,right:innerWidth-r.right,width:r.width,sheetLeft:s.left,sheetWidth:s.width,headerLeft:hbox.left,siteHeaderLeft:header.left,scrollWidth:document.documentElement.scrollWidth,viewport:innerWidth,font:getComputedStyle(p).fontSize,line:getComputedStyle(p).lineHeight,headingFont:getComputedStyle(h).fontSize}}''')


def validate_geometry(data,width):
    assert data['scrollWidth']<=width+1,data
    if width<=650:
        assert 14<=data['left']<=16 and 14<=data['right']<=16 and abs(data['width']-(width-30))<=2,data
        assert abs(data['headerLeft']-data['left'])<=1 and abs(data['siteHeaderLeft']-18)<=1,data
        assert data['font']=='17px' and data['line']=='31.62px' and data['headingFont']==('28px' if width==320 else '31.2px'),data
    else:
        assert abs(data['left']-99)<=1 and abs(data['width']-720)<=1 and abs(data['right']-461)<=1,data
        assert abs(data['headerLeft']-99)<=1 and abs(data['siteHeaderLeft']-60)<=1,data
        assert data['font']=='18px' and data['line']=='33.48px' and data['headingFont']=='51.2px',data


def screenshot(page,screens,width):
    if screens:
        screens.mkdir(parents=True,exist_ok=True)
        page.evaluate("window.scrollTo(0,document.querySelector('#sample-text').getBoundingClientRect().top + scrollY - 110)")
        page.screenshot(path=str(screens/f'body-{width}.png'))


def run(origin,screens,baseline):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (320,390,1280):
            for js in (False,True):
                ctx=browser.new_context(viewport={'width':width,'height':820},ignore_https_errors=True,reduced_motion='reduce',java_script_enabled=js)
                blocked=[];errors=[]
                def route(r):
                    if not r.request.url.startswith(origin+'/') or '/api/editor/' in r.request.url:blocked.append(r.request.url);r.abort();return
                    r.continue_()
                ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.goto(origin+PATH,wait_until='domcontentloaded')
                if js:expect(page.locator('.public-prerender')).to_have_count(0)
                else:expect(page.locator('.public-prerender')).to_be_visible()
                body=page.locator('.article-sheet__content');expect(body.locator('#sample-text')).to_be_visible()
                # Wait for the actual image; layout is stable before comparing insets.
                page.wait_for_function("document.querySelector('.article-sheet__content img')?.naturalWidth > 0")
                data=measure(page);print(f'{"BASELINE" if baseline else "INSET"} width={width} JS={int(js)} {data}',flush=True)
                if js:screenshot(page,screens,width)
                if baseline:ctx.close();continue
                validate_geometry(data,width)
                # Text and media are inside the actual content rectangle, not
                # merely hidden by the outer sheet's overflow rule.
                assert body.evaluate('''el=>{const b=el.getBoundingClientRect(),p=el.querySelector('#long-word'),r=document.createRange();r.selectNodeContents(p);return [...r.getClientRects()].every(x=>x.left>=b.left-1&&x.right<=b.right+1)}''')
                img=body.locator('img');assert img.evaluate('''i=>{const r=i.getBoundingClientRect(),b=i.closest('.article-sheet__content').getBoundingClientRect();return r.left>=b.left-1&&r.right<=b.right+1&&Math.abs(r.width/r.height-i.naturalWidth/i.naturalHeight)<0.02}''')
                if not js:
                    expect(body.locator('#quote a')).to_have_attribute('href','#'+NOTE);expect(page.get_by_role('link',name='Скачать PDF')).to_have_attribute('href',m.API+'/publications/sample/pdf?expected_version=1')
                    expect(body.locator('#intro')).to_have_count(1);expect(body.locator('#table-section')).to_have_count(1)
                else:
                    expect(body.locator('#quote .article-scripture-quote')).to_have_text('«Синтетический пример оформления цитаты»')
                    marker=body.get_by_role('link',name='Сноска 1',exact=True);marker.click();aside=body.locator('.article-footnotes__inline');expect(aside).to_be_visible();page.keyboard.press('Escape');expect(aside).not_to_be_visible();expect(marker).to_be_focused()
                    wrapper=body.get_by_role('region',name='Широкая таблица 1. Горизонтальная прокрутка');expect(wrapper).to_be_visible()
                    assert wrapper.evaluate('''el=>{let b=el.getBoundingClientRect(),r=el.closest('.article-sheet__content').getBoundingClientRect();return b.left>=r.left-1&&b.right<=r.right+1}''')
                    if width<650:
                        assert wrapper.evaluate('el=>el.scrollWidth>el.clientWidth');wrapper.evaluate('el=>el.scrollLeft=el.scrollWidth');assert wrapper.evaluate('el=>el.scrollLeft>0')
                    action=page.locator('.article-export-actions').get_by_role('button');expect(action).to_have_count(4);assert action.evaluate_all('els=>els.every(e=>{let r=e.getBoundingClientRect();return r.width>=44&&r.height>=44&&r.left>=0&&r.right<=innerWidth})')
                    zoom=body.get_by_role('button',name='Увеличить изображение 1');zoom.click();dialog=page.get_by_role('dialog',name='Просмотр иллюстраций');expect(dialog).to_be_visible();expect(dialog.get_by_role('img')).to_have_css('object-fit','contain');expect(dialog.get_by_role('img')).to_have_attribute('src',PHOTO);dialog.get_by_role('button',name='Закрыть',exact=True).click();expect(dialog).not_to_be_visible();expect(zoom).to_be_focused()
                    if width<650:
                        toc=page.get_by_role('button',name='Оглавление');bookmarks=page.get_by_role('button',name='Закладки');a,b=toc.bounding_box(),bookmarks.bounding_box();assert a['x']>=b['x']+b['width'] and a['x']+a['width']<=width and b['x']>=0
                        toc.click();nav=page.get_by_role('navigation',name='Оглавление статьи');expect(nav).to_be_visible();expect(nav.get_by_role('link',name='Таблица',exact=True)).to_have_attribute('href','#table-section');page.keyboard.press('Escape');expect(nav).not_to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                assert not blocked and not errors,(blocked,errors);ctx.close()
            if not baseline:print(f'PASS reading inset width={width}: noJS+mounted, exact text geometry/media/table, quotes/footnote, gallery/actions/TOC',flush=True)
        browser.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);p.add_argument('--screenshots',type=Path);p.add_argument('--baseline',action='store_true');args=p.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-reading-inset-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler(dist,origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:run(origin,args.screenshots,args.baseline)
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
