"""Saved preview through the actual editor shell; synthetic, zero writes."""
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

spec = importlib.util.spec_from_file_location('fixture', Path(__file__).with_name('smoke-editor-catalog.py'))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
ENTRY, UID, ROOT = fixture.ENTRY, fixture.UID, fixture.ROOT
TITLE = 'Учебное исследование истории письменных свидетельств и древней традиции передачи текста'
BODY = '<p>Начало учебного материала. <sup><a href="#note-fixture">[1]</a></sup></p>' + ''.join(
    f'<h{2 if n % 3 == 1 else 3} id="section-{n}">Раздел {n}. Сопоставление древних письменных свидетельств</h{2 if n % 3 == 1 else 3}><p>Стендовый текст для проверки навигации и расположения абзацев.</p>' for n in range(1, 25)
) + '<figure><figcaption>Сводная таблица</figcaption><table data-logos-block="table"><thead><tr><th>Источник</th><th>Описание</th></tr></thead><tbody><tr><td>Рукопись</td><td>Сопоставление письменных свидетельств</td></tr></tbody></table></figure><p id="note-fixture">Примечание к учебному материалу.</p>'


def check(browser, origin, width, screenshots, before):
    errors, external, writes, reads = [], [], [], []
    draft = dict(publication_id=UID, title=TITLE, version=1, state_version=0, status='draft', published_version=None, category_id=ROOT, cover_asset_id=None, metadata=None, content=BODY)
    preview = dict(publication_id=UID, title=TITLE, version=1, html=BODY, metadata=dict(authors=[{'name':'Стендовый автор'}], abstract='Учебная аннотация материала.', keywords=['история', 'текст'], bibliography=[]))
    ctx = browser.new_context(viewport={'width': width, 'height': 968}, ignore_https_errors=True, reduced_motion='reduce')
    def handle(route):
        req = route.request; url = urlsplit(req.url); path = url.path
        if not req.url.startswith(origin + '/'):
            external.append(req.url); route.abort(); return
        if not path.startswith('/api/editor/'):
            route.continue_(); return
        def reply(data, status=200): route.fulfill(status=status, json=data, headers={'Cache-Control':'no-store'})
        if req.method != 'GET': writes.append((req.method, path)); reply({'detail':'Synthetic read only'}, 400); return
        if path == '/api/editor/me': reply({'uid':UID,'role':'admin','permissions':fixture.PERMISSIONS})
        elif path == '/api/editor/categories': reply({'items':fixture.CATEGORIES})
        elif path == '/api/editor/materials': reply({'items':[draft], 'next_before':None})
        elif path == '/api/editor/settings/entry': reply({'enabled':False,'path':ENTRY,'version':None})
        elif path.endswith('/workflow'): reply({'publication_id':UID,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path == '/api/editor/drafts/' + UID:
            if url.query == 'view=preview': reads.append(1); reply(preview)
            else: reply(draft)
        elif path == '/api/editor/media': reply({'items':[], 'next_before':None})
        else: reply({'detail':'Synthetic unavailable'},404)
    ctx.route('**/*', handle)
    page = ctx.new_page(); page.on('pageerror', lambda e:errors.append(str(e)))
    try:
        page.goto(origin+ENTRY+'/drafts/'+UID)
        toggle = page.get_by_role('button', name='Предпросмотр статьи', exact=True)
        expect(toggle).to_be_enabled(); toggle.click()
        panel = page.locator('#editor-panel-preview'); title=panel.locator('#preview-title'); toc=panel.locator('.preview-outline'); summary=toc.locator('summary'); content=panel.locator('.article-sheet__content')
        expect(title).to_have_text(TITLE); expect(summary).to_be_visible(); expect(content.locator('h2, h3')).to_have_count(24)
        expect(panel.get_by_text('Авторы: Стендовый автор')).to_be_visible(); expect(panel.get_by_text('Учебная аннотация материала.')).to_be_visible()
        expect(content.locator('table')).to_have_count(1); expect(content.locator('#note-fixture')).to_have_count(1)
        expect(toc).not_to_have_attribute('open',''); expect(content.locator('a[href="#note-fixture"]')).to_have_count(1)
        title.scroll_into_view_if_needed()
        if screenshots:
            screenshots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshots/f'preview-closed-{width}.png'))
        metrics=panel.evaluate('''p=>{const title=p.querySelector('#preview-title'),summary=p.querySelector('summary'),sheet=p.querySelector('article'),button=p.querySelector('button'),body=p.querySelector('.article-sheet__content'),outline=summary.parentElement;const r=e=>e.getBoundingClientRect();const s=e=>getComputedStyle(e);return {title:parseFloat(s(title).fontSize),summaryHeight:r(summary).height,titleInset:r(title).left-r(sheet).left,toolbarGap:r(sheet).top-r(button).bottom,bodyGap:r(body).top-r(outline).bottom,summaryTitleGap:r(summary).top-r(title).bottom,overflow:document.documentElement.scrollWidth>innerWidth+1,bodyInset:r(body).left-r(sheet).left}}''')
        print(f'width={width} metrics={metrics}', flush=True)
        summary.focus(); page.keyboard.press('Enter');expect(toc).to_have_attribute('open','')
        links=toc.get_by_role('button'); expect(links).to_have_count(24)
        if screenshots:page.screenshot(path=str(screenshots/f'preview-open-{width}.png'))
        summary.focus(); page.keyboard.press('Space'); expect(toc).not_to_have_attribute('open',''); expect(summary).to_be_focused()
        page.keyboard.press('Enter'); expect(toc).to_have_attribute('open','')
        last=links.last;last.focus();page.keyboard.press('Enter');expect(content.locator('#section-24')).to_be_focused()
        assert content.locator('#section-24').evaluate('(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight+1}')
        assert not errors and not external and not writes and reads==[1],(errors,external,writes,reads)
        panel.get_by_role('button',name='Вернуться к редактору').click(); expect(toggle).to_be_focused();expect(panel).to_have_count(0)
        if not before:
            assert metrics['title']>=22 and metrics['title']<=36,metrics
            assert metrics['summaryHeight']>=44 and metrics['titleInset']>=10 and metrics['bodyInset']>=10,metrics
            assert metrics['toolbarGap']>=16 and metrics['bodyGap']>=16 and metrics['summaryTitleGap']>=16 and not metrics['overflow'],metrics
        print(f'PASS {width}: preview read-only, long title, 24 headings, table, note, keyboard open/close + focus jump + return',flush=True)
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--chromium-executable');parser.add_argument('--before',action='store_true');args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-preview-layout-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),fixture.public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(**({'executable_path':args.chromium_executable} if args.chromium_executable else {}))
                    try:
                        for width in (320,390,1280):check(browser,origin,width,args.screenshots,args.before)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
