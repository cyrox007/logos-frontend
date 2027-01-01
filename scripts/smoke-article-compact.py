"""Real built Chromium article header/action regression, synthetic content only."""
import argparse
from html import escape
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
TITLES={'short':'Краткое предисловие','long':'Длинное синтетическое название исторического материала для проверки чтения на небольшом экране'}
BODY='<h2 id="intro">Введение</h2><p>Первый учебный абзац для цитирования.</p><p>Второй абзац продолжает учебный текст.</p>'+('<p>Только стендовый текст для проверки длинной статьи. </p>'*70)
PDF=b'%PDF-1.4\n% synthetic transport fixture\n%%EOF\n'


def handler(dist,origin):
    previous=m.fixture
    def fixture(path,base):
        slug=path.rsplit('/',1)[-1]
        if path==m.API+'/publications/'+slug and slug in TITLES:
            return {'site':m.SITE,'item':{**m.CARD,'slug':slug,'title':TITLES[slug],'excerpt':'','published_version':7,'content':BODY,'published_at':'2027-01-01T12:00:00+00:00'}}
        return previous(path,base)
    m.fixture=fixture
    Base=m.make_handler(dist,origin,[],editor_entry='/fixture-editor')
    html=(dist/'index.html').read_text(encoding='utf-8')
    class Handler(Base):
        def do_GET(self):
            path=urlsplit(self.path).path
            slug=path.rsplit('/',1)[-1]
            if path.startswith('/catalog/samples/') and slug in TITLES:
                pdf=m.API+'/publications/'+slug+'/pdf?expected_version=7'
                body='<div class="site-shell public-prerender"><header class="site-header">Логос</header><main class="container"><article class="article-sheet"><header class="article-sheet__header"><h1>'+escape(TITLES[slug])+'</h1><p>Опубликовано: <time datetime="2027-01-01T12:00:00+00:00">2027-01-01</time></p><p class="article-export-actions"><a href="'+pdf+'">Скачать PDF</a></p></header><div class="article-sheet__reading"><div class="article-sheet__content">'+BODY+'</div></div></article></main></div>'
                doc=html.replace('</head>','<meta name="logos-editor-entry-path" content=""><link rel="canonical" href="'+origin+path+'"></head>',1).replace('<div id="app"></div>','<div id="app">'+body+'</div>',1)
                data=doc.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
            return super().do_GET()
    return Handler


def measure(page):
    return page.evaluate('''() => {let a=document.querySelector('.article-sheet__header'), b=document.querySelector('.article-export-actions'), c=document.querySelector('.article-sheet__content > h2');return {header:a.getBoundingClientRect().height,actions:b.getBoundingClientRect().height,firstHeading:c.getBoundingClientRect().top,readingGap:c.getBoundingClientRect().top-b.getBoundingClientRect().bottom,titleFont:parseFloat(getComputedStyle(a.querySelector('h1')).fontSize)}}''')


def run(origin,dist,screens,baseline=False):
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (320,390,1280):
            for slug,title in TITLES.items():
                context=browser.new_context(viewport={'width':width,'height':780},ignore_https_errors=True,reduced_motion='reduce',accept_downloads=True)
                blocked=[];errors=[];pdf_requests=[]
                def route(r):
                    if not r.request.url.startswith(origin+'/'):blocked.append(r.request.url);r.abort();return
                    if '/api/editor/' in r.request.url:blocked.append(r.request.url);r.abort();return
                    if '/pdf?' in r.request.url:
                        pdf_requests.append(r.request.url);r.fulfill(status=200,body=PDF,content_type='application/pdf');return
                    r.continue_()
                context.route('**/*',route)
                context.add_init_script('''window.__copies=[];window.__denyCopy=false;window.__printed=0;window.print=()=>window.__printed++;Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{if(window.__denyCopy)throw Error('fixture denied');window.__copies.push(t)}}})''')
                page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(origin+'/catalog/samples/'+slug);expect(page.locator('.public-prerender')).to_have_count(0)
                header=page.locator('.article-sheet__header');expect(header.locator('h1')).to_have_text(title);expect(header.locator('time')).to_have_attribute('datetime','2027-01-01T12:00:00+00:00')
                actions=page.locator('.article-export-actions');expect(actions).to_be_visible();page.evaluate('window.scrollTo(0,0)')
                data=measure(page);print(f'{"BASELINE" if baseline else "COMPACT"} width={width} title={slug} {data}',flush=True)
                if screens:screens.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(screens/f'{slug}-{width}.png'))
                if baseline:context.close();continue
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
                assert data['actions']<=74 and data['readingGap']<=40,data
                assert data['titleFont']<= (34 if width<650 else 56),data
                if slug=='short':assert data['firstHeading']<520,data
                buttons=actions.get_by_role('button');expect(buttons).to_have_count(4)
                bounds=buttons.evaluate_all('els=>els.map(e=>{let b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height]})')
                assert all(b[2]>=44 and b[3]>=44 for b in bounds) and len({round(b[1]) for b in bounds})==1,bounds
                date,minutes=header.evaluate("el=>['time','.article-reading-duration'].map(selector=>{let b=el.querySelector(selector).getBoundingClientRect();return {x:b.x,y:b.y,width:b.width,height:b.height}})");assert abs(date['y']-minutes['y'])<=1 and minutes['x']>=date['x']+date['width'],(date,minutes)
                pdf=actions.get_by_role('button',name='Скачать PDF',exact=True);expect(pdf.get_by_text('PDF',exact=True)).to_be_visible();printer=actions.get_by_role('button',name='Печать',exact=True)
                citation=actions.get_by_role('button',name='Копировать цитирование',exact=True);fragment=actions.get_by_role('button',name='Цитировать выделенный фрагмент',exact=True)
                pdf.focus();expect(pdf).to_be_focused();page.keyboard.press('Tab');expect(printer).to_be_focused();page.keyboard.press('Enter');assert page.evaluate('window.__printed')==1
                page.keyboard.press('Tab');expect(citation).to_be_focused();page.keyboard.press('Enter');expect(actions.get_by_role('status')).to_have_text('Цитирование скопировано.')
                copied=page.evaluate('window.__copies[0]');assert title in copied and '/catalog/samples/'+slug in copied
                page.keyboard.press('Tab');expect(fragment).to_be_focused();page.keyboard.press('Enter');expect(actions.get_by_role('status')).to_contain_text('Выделите фрагмент')
                chosen=page.evaluate('''() => {let p=document.querySelectorAll('.article-sheet__content > p');let r=document.createRange();r.setStart(p[0].firstChild,0);r.setEnd(p[1].firstChild,6);let s=getSelection();s.removeAllRanges();s.addRange(r);return s.toString().trim()}''')
                expect(actions.locator('.article-export-actions__fragment')).to_contain_text('Первый учебный абзац')
                fragment.click();expect(actions.get_by_role('status')).to_have_text('Цитирование скопировано.');assert page.evaluate('window.__copies.at(-1)')=='«'+chosen+'»\n\n'+copied
                actions.get_by_role('button',name='Сбросить выделенный фрагмент',exact=True).click();expect(actions.locator('.article-export-actions__fragment')).to_have_count(0)
                page.evaluate('window.__denyCopy=true');citation.click();field=actions.get_by_role('textbox',name='Скопируйте выделенный текст вручную');expect(field).to_be_focused();expect(field).to_have_value(copied)
                assert field.evaluate('el=>el.selectionStart===0 && el.selectionEnd===el.value.length')
                with page.expect_download() as downloaded:pdf.click()
                assert downloaded.value.suggested_filename==slug+'-v7.pdf';assert pdf_requests==[origin+m.API+'/publications/'+slug+'/pdf?expected_version=7']
                expect(actions.get_by_role('status')).to_have_text('PDF подготовлен.')
                page.emulate_media(media='print');expect(actions).to_have_css('display','none');expect(header.locator('h1')).to_be_visible();page.emulate_media(media='screen')
                assert not blocked and not errors,(blocked,errors);context.close()
            if not baseline:
                ctx=browser.new_context(viewport={'width':width,'height':780},ignore_https_errors=True,java_script_enabled=False);page=ctx.new_page();page.goto(origin+'/catalog/samples/short');expect(page.locator('.public-prerender .article-sheet__header h1')).to_have_text(TITLES['short']);expect(page.get_by_role('link',name='Скачать PDF')).to_have_attribute('href',m.API+'/publications/short/pdf?expected_version=7');expect(page.locator('.article-sheet__content h2')).to_be_visible();assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');ctx.close()
                print(f'PASS compact width={width}: both headings, inline dates, 4x44px targets, keyboard, copy/selection/manual fallback, PDF/print, no-JS link',flush=True)
        browser.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--dist',type=Path,required=True);p.add_argument('--port',type=int,default=19473);p.add_argument('--screenshots',type=Path);p.add_argument('--baseline',action='store_true');args=p.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-compact-article-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler(dist,origin)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:run(origin,dist,args.screenshots,args.baseline)
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
