"""M12 browser fixture: strict private rendering, bounded pagination and delayed actor."""
import argparse,importlib.util,ssl,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/researches';SEARCH='/api/editor/research-search'

def check(browser,origin,width):
    owner,other,rid=str(uuid4()),str(uuid4()),str(uuid4());actor=owner;fail=False;queries=[];errors=[];external=[]
    research={'id':rid,'title':'Стенд мастерской','initial_intent':'Синтетический замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP}
    first={'kind':'research','id':rid,'research_id':rid,'label':'Скрытая собственная фикстура','state':'idea','version':1,'snippet':'<img src=x onerror=alert(1)> — только текст'}
    second={**first,'id':str(uuid4()),'kind':'note','research_id':None,'label':'Следующая страница','state':'active'}
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def intercept(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path==API:reply({'items':[{**research,'label':research['title']}],'before':None});return
        if path==API+'/types':reply({'items':[],'next_before':None});return
        if path==API+'/'+rid:reply(research);return
        if path==SEARCH:
            assert req.method=='POST' and not urlsplit(req.url).query;body=req.post_data_json;queries.append(body)
            if fail:reply({},503);return
            reply({'items':[second] if body['offset']==20 else [first],'next_offset':20 if body['offset']==0 else None,'limited':False});return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));dialogs=[];p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=research');panel=p.locator('.private-search');panel.get_by_text('Поиск по мастерской',exact=True).click();panel.get_by_label('Слова для поиска').fill('Личный запрос');panel.get_by_label('Материалы',exact=True).select_option('all');panel.get_by_role('button',name='Найти').click();results=panel.get_by_role('list',name='Результаты личного поиска')
        expect(results).to_contain_text(first['label']);expect(results).to_contain_text('<img src=x onerror=alert(1)>');expect(results.locator('img')).to_have_count(0);assert not dialogs;assert queries[-1]=={'query':'Личный запрос','kind':'all','scope':'active','sort':'relevance','offset':0};assert 'Личный' not in p.url
        panel.get_by_role('button',name='Следующая страница').click();expect(results).to_contain_text(second['label']);expect(results).not_to_contain_text(first['label']);assert queries[-1]['offset']==20
        panel.get_by_role('button',name='Предыдущая страница').click();expect(results).to_contain_text(first['label']);fail=True;panel.get_by_label('Состояние',exact=True).select_option('archived');expect(results).to_have_count(0);panel.get_by_role('button',name='Найти').click();expect(panel.get_by_role('alert')).to_be_visible();expect(results).to_have_count(0);assert queries[-1]['scope']=='archived'
        fail=False;panel.get_by_role('button',name='Найти').click();expect(results).to_contain_text(first['label']);p.evaluate("()=>window.dispatchEvent(new Event('blur'))");expect(results).to_have_count(0);expect(panel.get_by_label('Слова для поиска')).to_have_value('')
        panel.get_by_label('Слова для поиска').fill('Личный запрос');p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(String(args[0])==='/api/editor/research-search'){const j=r.json.bind(r);r.json=async()=>{const value=await j();window.searchBody=true;await new Promise(resolve=>window.releaseSearch=resolve);return value}}return r}}""");panel.get_by_role('button',name='Найти').click();p.wait_for_function('window.searchBody===true');expect(results).to_have_count(0);actor=other;p.evaluate('window.releaseSearch()');expect(panel).not_to_be_visible();assert first['label'] not in p.locator('body').inner_text();assert not errors and not external,(errors,external)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        print(f'M12 HTTPS Chromium {width}: POST private query, text-only snippets, explicit pagination/filter, 503 clears, blur and delayed actor isolation PASS',flush=True)
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-private-search-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
