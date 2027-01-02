"""M11 built editor/public browser: existing collection upgrade and scoped functional guest resume."""
import argparse,importlib.util,ssl,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
def check(browser,origin,width):
    owner,cid,*pubs=[str(uuid4()) for _ in range(5)];titles=['Глава А','Глава Б','Закрытая глава'];slug='cycle-fixture'
    collection={'id':cid,'version':1,'slug':slug,'title':'Цикл fixture','description':'Описание','kind':'course','sort_order':1,'is_visible':True,'sections':[{'title':'Арка А','publication_ids':[pubs[0]]},{'title':'Арка Б','publication_ids':[pubs[1]]},{'title':'Закрытая арка','publication_ids':[pubs[2]]}]}
    visible=set(pubs[:2]);errors=[];external=[];writes=[];ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store',**({'X-JSInt-Public-API':'jsint-public-v1'} if path.startswith('/api/public/') else {})})
        if path=='/api/editor/me':reply({'uid':owner,'role':'admin','permissions':['read','write','category','publish']});return
        if path=='/api/editor/registry/collections':assert req.headers.get('x-logos-research-actor')==owner;reply({'items':[collection],'next_before':None});return
        if path=='/api/editor/registry/collections/'+cid:
            assert req.headers.get('x-logos-research-actor')==owner;value=req.post_data_json;writes.append(value)
            assert value['section_schema']==2 and value['expected_version']==collection['version']
            collection.update({k:v for k,v in value.items() if k not in ('section_schema','expected_version')},version=collection['version']+1);reply(collection);return
        if path=='/api/editor/materials':reply({'items':[{'publication_id':uid,'title':titles[i],'status':'published' if i<2 else 'draft'} for i,uid in enumerate(pubs)],'next_before':None});return
        if path=='/api/public/v1/sites/logos/collections/'+slug:
            live=[]
            for row in collection['sections']:
                targets=[{'id':i,'title':titles[pubs.index(i)],'slug':'chapter-'+str(pubs.index(i)),'category_slug':'materials'} for i in row['publication_ids'] if i in visible]
                if targets:live.append({'id':row['id'],'parent_id':row['parent_id'],'title':row['title'],'depth':1 if row['parent_id'] else 0,'spoiler_warning':row['spoiler_warning'],'items':targets})
            reply({'item':{'slug':slug,'title':collection['title'],'description':collection['description'],'kind':'course','sections':live,'pdf_revision':'a'*64,'pdf_volumes':[{'number':1,'chapter_count':len(visible)}]}});return
        if path.startswith('/api/public/'):route.continue_();return
        if path.startswith('/api/'):reply({},404);return
        route.continue_()
    ctx.route('**/*',handle);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+'/editor/collections');selector=p.locator('#collection-selector');expect(selector).to_contain_text('Цикл fixture');selector.select_option(cid);p.get_by_role('tab',name='Содержание').click()
        p.get_by_role('button',name='Включить подразделы и предупреждения').click();parent=p.get_by_label('Родительский раздел 2');root_id=parent.locator('option',has_text='Арка А').get_attribute('value');parent.select_option(root_id)
        sections=p.locator('.collection-section');sections.nth(1).get_by_label('Предупреждать о спойлерах',exact=False).check();p.get_by_role('button',name='Сохранить подборку').click()
        expect(p.get_by_text('Подборка сохранена. Материалы не перепубликовывались.')).to_be_visible();assert collection['sections'][1]['parent_id']==root_id
        ids=[s['id'] for s in collection['sections']];sections.nth(0).get_by_label('Название раздела').fill('Арка А переименована')
        if width==360:
            p.evaluate("()=>{const f=window.fetch;window.fetch=async(...args)=>{if(!window.failedMe&&String(args[0])==='/api/editor/me'){window.failedMe=true;return new Response('{}',{status:503,headers:{'Content-Type':'application/json'}})}return f(...args)}}")
            p.get_by_role('button',name='Сохранить подборку').click();expect(p.get_by_text('Несохранённые поля скрыты до повторной проверки.',exact=False)).to_be_visible();expect(sections).to_have_count(0);p.get_by_role('button',name='Проверить доступ к подборкам').click();expect(sections.nth(0).get_by_label('Название раздела')).to_have_value('Арка А переименована')
        p.get_by_role('button',name='Сохранить подборку').click()
        expect(p.get_by_text('Подборка сохранена. Материалы не перепубликовывались.')).to_be_visible();assert collection['version']==3 and [s['id'] for s in collection['sections']]==ids
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        p.goto(origin+'/projects/'+slug);expect(p.get_by_role('heading',name='Цикл fixture')).to_be_visible();expect(p.get_by_role('navigation',name='Оглавление цикла')).to_be_visible()
        expect(p.get_by_text('Закрытая арка',exact=True)).to_have_count(0);expect(p.get_by_text(titles[2],exact=True)).to_have_count(0);expect(p.get_by_role('link',name='Том 1 — глав: 2')).to_be_visible()
        expect(p.get_by_role('link',name=titles[1],exact=True)).not_to_be_visible();p.get_by_text('Предупреждение о спойлерах — показать раздел',exact=True).click();expect(p.get_by_role('link',name=titles[1],exact=True)).to_be_visible()
        p.get_by_role('button',name='Запомнить главу '+titles[1]).click();expect(p.get_by_text('Глава сохранена на этом устройстве.')).to_be_visible()
        cookie=next(c for c in ctx.cookies() if c['name']=='__Secure-logos-cycle-bookmarks');assert cookie['path']=='/projects' and cookie['secure'] and pubs[1] in cookie['value']
        p.reload();expect(p.get_by_role('link',name='Продолжить чтение (предупреждение о спойлерах)',exact=True)).to_be_visible()
        visible.remove(pubs[1]);p.reload();expect(p.get_by_text('Сохранённая глава недоступна.')).to_be_visible();expect(p.get_by_role('link',name=titles[1],exact=True)).to_have_count(0)
        assert not any(c['name']=='__Secure-logos-cycle-bookmarks' and pubs[1] in c['value'] for c in ctx.cookies())
        assert not errors and not external,(errors,external)
        print(f'M11 HTTPS Chromium {width}: stable hierarchy upgrade/rename, public descendants, spoiler and scoped guest rescue PASS')
    finally:ctx.close()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-cycles-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[])) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
