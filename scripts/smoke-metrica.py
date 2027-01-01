"""Built public/editor browser proof, synthetic HTTPS and intercepted Metrica only."""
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
smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
TAG='https://mc.yandex.ru/metrika/tag.js'
CHOICE='logos.analytics-choice.v1'
COUNTER='123456789'
ENTRY='/workspace-fixture'
DEFAULTS={'site_name':'Логос','wordmark':'Логос','tagline':'','footer_description':'','footer_title':'','footer_credit':'','home_description':'','seo_title':'Логос','seo_description':'','contact_email':'','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False,'metrica_counter_id':None}


def fixture(browser,origin,width,counter,fail=False,hold=False):
    ctx=browser.new_context(viewport={'width':width,'height':968},ignore_https_errors=True)
    state={'counter':counter,'version':1,'values':dict(DEFAULTS),'writes':[]}
    tags=[];outside=[];errors=[];editor_api=[]
    ctx.add_init_script('window.__metricaCalls=[]')
    def route_handler(route):
        req=route.request;path=urlsplit(req.url).path
        if req.url==TAG:
            tags.append(dict(req.headers))
            if fail:
                route.abort()
            elif hold:
                state['held_tag']=route
            else:
                route.fulfill(status=200,content_type='application/javascript',
                              body='window.ym=(...args)=>window.__metricaCalls.push(args);')
            return
        if not req.url.startswith(origin+'/'):
            outside.append(req.url);route.abort();return
        if path==smoke.API+'/settings':
            result=smoke.fixture(path,origin)
            result['settings']['metrica_counter_id']=state['counter']
            route.fulfill(status=200,json=result,headers={'X-JSInt-Public-API':smoke.CONTRACT,'Cache-Control':'no-store'})
            return
        if path.startswith('/api/editor/'):
            editor_api.append(path)
            def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
            if path=='/api/editor/me':
                reply({'uid':smoke.UID,'role':'admin','permissions':['read','write','publish','category','users','media_write']})
            elif path=='/api/editor/settings':
                if req.method=='PUT':
                    payload=req.post_data_json;state['writes'].append(payload)
                    assert payload['expected_version']==state['version']
                    state['version']+=1;state['values']=payload['values'];state['counter']=state['values']['metrica_counter_id']
                    if state.get('hold_write'):
                        state['held_write']=(route,{'version':state['version'],'values':state['values'],'logo':None})
                        return
                reply({'version':state['version'],'values':state['values'],'logo':None})
            elif path=='/api/editor/settings/entry':
                reply({'enabled':False,'path':ENTRY,'version':None})
            elif path=='/api/editor/pages':
                reply({'items':[]})
            else:
                reply({'items':[],'next_before':None})
            return
        route.continue_()
    ctx.route('**/*',route_handler)
    ctx.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))))
    return ctx,state,tags,outside,errors,editor_api


def hits(page):
    return page.evaluate("window.__metricaCalls.filter(x=>x[1]==='hit')")
def wait_hits(page,count):
    page.wait_for_function("(count)=>window.__metricaCalls.filter(x=>x[1]==='hit').length===count",arg=count)
def no_external(tags,outside,errors):
    assert not tags and not outside and not errors,(tags,outside,errors)
def banner(page):
    return page.get_by_role('complementary',name='Настройки аналитики')
def choose(page,choice):
    banner(page).get_by_role('button',name=choice,exact=True).click()


def public_cases(browser,origin,width):
    # No counter, no notice and no third-party fetch, even if a stale decision exists.
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,None)
    try:
        page=ctx.new_page();page.goto(origin)
        expect(page.locator('.site-header')).to_be_visible()
        page.evaluate("(key)=>localStorage.setItem(key,JSON.stringify({counter:'123456789',choice:'accept'}))",CHOICE)
        page.reload();expect(page.locator('.site-header')).to_be_visible()
        expect(banner(page)).to_have_count(0)
        no_external(tags,outside,errors);assert not editor_api
    finally:ctx.close()
    # Opt-in and cross-tab withdrawal; SPA navigation and visibility on mobile.
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,COUNTER)
    try:
        page=ctx.new_page();page.goto(origin)
        notice=banner(page);expect(notice).to_be_visible()
        expect(notice.get_by_role('button',name='Разрешить')).to_be_enabled()
        no_external(tags,outside,errors)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        choose(page,'Отклонить')
        expect(notice.get_by_role('button',name='Настройки аналитики')).to_be_visible()
        page.reload();expect(notice.get_by_role('button',name='Настройки аналитики')).to_be_visible()
        no_external(tags,outside,errors)
        notice.get_by_role('button',name='Настройки аналитики').click()
        choose(page,'Разрешить')
        wait_hits(page,1)
        assert len(tags)==1 and 'referer' not in tags[0] and 'cookie' not in tags[0],tags
        calls=page.evaluate('window.__metricaCalls')
        assert calls[0][0:2]==[int(COUNTER),'init']
        expected={'defer':True,'webvisor':False,'clickmap':False,'trackLinks':False,'trackHash':False,'accurateTrackBounce':False,'ecommerce':False,'childIframe':False,'sendTitle':False}
        assert calls[0][2]==expected,calls
        assert hits(page)==[[int(COUNTER),'hit',origin+'/',{'referer':'','title':''}]]
        page.locator('.footer__links').get_by_role('link',name='Каталог знаний',exact=True).click()
        expect(page).to_have_url(origin+'/catalog');wait_hits(page,2)
        assert hits(page)[-1][2]==origin+'/catalog'
        assert len(page.evaluate("window.__metricaCalls.filter(x=>x[1]==='init')"))==1
        page.get_by_role('link',name=smoke.CATEGORY['title'],exact=False).first.click()
        expect(page).to_have_url(origin+'/catalog/samples');wait_hits(page,3)
        assert hits(page)[-1][2]==origin+'/catalog/samples'
        # Filter text is deliberately sensitive fixture input; cannot be sent.
        page.get_by_role('searchbox',name='Поиск по материалам').fill('fixture-secret-query')
        page.wait_for_url('**/*q=fixture-secret-query*')
        page.wait_for_function("window.__metricaCalls.some(x=>x[1]==='destruct')")
        assert len(hits(page))==3 and 'fixture-secret-query' not in str(page.evaluate('window.__metricaCalls'))
        # Clear the sensitive filter: the same public path can resume, but
        # this must not duplicate its original counted page.
        page.get_by_role('button',name='Очистить поиск',exact=True).click()
        expect(page).to_have_url(origin+'/catalog/samples')
        page.wait_for_function("window.__metricaCalls.filter(x=>x[1]==='init').length===2")
        assert len(hits(page))==3
        # Another tab retains explicit consent without duplicate initial hit.
        second=ctx.new_page();second.goto(origin)
        wait_hits(second,1)
        expect(second.get_by_role('button',name='Настройки аналитики')).to_be_visible()
        second.get_by_role('button',name='Настройки аналитики').click()
        choose(second,'Отклонить')
        second.wait_for_function("window.__metricaCalls.some(x=>x[1]==='destruct')")
        page.wait_for_function("window.__metricaCalls.filter(x=>x[1]==='destruct').length===2")
        page.locator('.site-header__brand').click()
        expect(page).to_have_url(origin+'/');assert len(hits(page))==3
        second.locator('.footer__links').get_by_role('link',name='Каталог знаний',exact=True).click();expect(second).to_have_url(origin+'/catalog')
        assert len(hits(second))==1 and len(tags)==2
        assert not outside and not errors and not editor_api,(outside,errors,editor_api)
    finally:ctx.close()
    # CDN failure cannot block navigation or queue analytics calls.
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,COUNTER,fail=True)
    try:
        page=ctx.new_page();page.goto(origin);expect(banner(page)).to_be_visible()
        with page.expect_request(TAG):choose(page,'Разрешить')
        page.locator('.footer__links').get_by_role('link',name='Каталог знаний',exact=True).click();expect(page).to_have_url(origin+'/catalog')
        expect(page.get_by_role('heading',name='Каталог знаний')).to_be_visible()
        assert len(tags)==1 and not hits(page) and not outside and not errors and not editor_api
    finally:ctx.close()
    # Consent withdrawn while the external script response is still in flight.
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,COUNTER,hold=True)
    try:
        page=ctx.new_page();page.goto(origin);expect(banner(page)).to_be_visible()
        with page.expect_request(TAG):choose(page,'Разрешить')
        expect(page.get_by_role('button',name='Настройки аналитики')).to_be_visible()
        page.get_by_role('button',name='Настройки аналитики').click()
        choose(page,'Отклонить')
        state['held_tag'].fulfill(status=200,content_type='application/javascript',body='window.ym=(...args)=>window.__metricaCalls.push(args);window.__tagLoaded=true;')
        page.wait_for_function('window.__tagLoaded===true')
        assert page.evaluate('window.__metricaCalls')==[] and len(tags)==1
        assert not outside and not errors and not editor_api
    finally:ctx.close()
    # Stored approval becomes read-only at withdrawal; old accept cannot return
    # on reload, and persistent failure must remain visible and actionable.
    for deny_remove,deny_session in ((False,False),(True,False),(True,True)):
        ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,COUNTER)
        try:
            page=ctx.new_page();page.goto(origin);expect(banner(page)).to_be_visible()
            choose(page,'Разрешить');wait_hits(page,1)
            fault_script="""(() => {
                const write = Storage.prototype.setItem, remove = Storage.prototype.removeItem;
                window.__storageFault = sessionStorage.getItem('fixture-restore-storage') !== 'yes';
                function blocked(store) {
                    return window.__storageFault && (store === localStorage || DENY_SESSION);
                }
                Storage.prototype.setItem=function(...args) {
                    if (blocked(this)) throw new DOMException('Denied','QuotaExceededError');
                    return write.apply(this,args);
                };
                Storage.prototype.removeItem=function(...args) {
                    if (DENY_REMOVE && blocked(this)) throw new DOMException('Denied','SecurityError');
                    return remove.apply(this,args);
                };
            })()""".replace('DENY_REMOVE',str(deny_remove).lower()).replace('DENY_SESSION',str(deny_session).lower())
            page.evaluate(fault_script);ctx.add_init_script(fault_script)
            page.get_by_role('button',name='Настройки аналитики').click();choose(page,'Отклонить')
            expect(banner(page).get_by_role('alert')).to_contain_text('Браузер не позволил сохранить выбор')
            page.wait_for_function("window.__metricaCalls.some(x=>x[1]==='destruct')")
            assert page.evaluate('(key)=>localStorage.getItem(key)',CHOICE) == (None if not deny_remove else '{"counter":"123456789","choice":"accept"}')
            page.locator('.footer__links').get_by_role('link',name='Каталог знаний',exact=True).click()
            expect(page).to_have_url(origin+'/catalog');assert len(hits(page))==1 and len(tags)==1
            # Even a storage event after permissions recover in this document
            # cannot resurrect a refusal which could not be written anywhere.
            page.evaluate("window.__storageFault=false;window.dispatchEvent(new StorageEvent('storage',{key:'logos.analytics-choice.v1'}))")
            expect(banner(page).get_by_role('alert')).to_be_visible()
            assert len(hits(page))==1 and len(tags)==1
            page.evaluate('window.__storageFault=true')
            page.reload();expect(banner(page).get_by_role('button',name='Разрешить')).to_be_visible()
            if not deny_session:
                expect(banner(page).get_by_role('alert')).to_be_visible()
                # Reload with actual restored localStorage access; the session
                # marker is still authoritative, even for an old accept record.
                page.evaluate("sessionStorage.setItem('fixture-restore-storage','yes')")
                page.reload()
                expect(banner(page).get_by_role('alert')).to_be_visible()
                assert not page.evaluate('window.__storageFault')
            page.wait_for_timeout(150)
            assert not hits(page) and len(tags)==1 and not outside and not errors and not editor_api
            if not deny_session:
                choose(page,'Разрешить');wait_hits(page,1)
                assert len(tags)==2
        finally:ctx.close()
    print(f'PASS Metrica withdrawal {width}: read OK/write denied, remove denied, both stores denied; no reload hit, tab refusal survives restored access')
    # Stored consent still cannot authorize a query, hash, private/unknown or invalid canonical URL.
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,width,COUNTER)
    ctx.add_init_script("localStorage.setItem('logos.analytics-choice.v1', JSON.stringify({counter:'123456789',choice:'accept'}))")
    try:
        for path in ('/catalog?q=fixture-secret-query','/#qr=fixture-private','/hidden-entry','/catalog/samples/missing-draft'):
            page=ctx.new_page()
            with page.expect_response(lambda response:urlsplit(response.url).path==smoke.API+'/settings'):
                page.goto(origin+path)
            expect(page.locator('.site-header')).to_be_visible()
            if path.startswith('/catalog') or path.startswith('/#'):
                expect(page.get_by_role('button',name='Настройки аналитики')).to_be_visible()
            else:
                expect(page.get_by_role('heading',name='Страница не найдена',exact=False)).to_be_visible()
            assert not hits(page)
            page.close()
        no_external(tags,outside,errors);assert not editor_api
    finally:ctx.close()
    print(f'PASS Metrica public {width}: off/opt-in/decline/cross-tab revoke, init once + clean SPA hits, no private/query/hash, no Referer or first-party cookie on mocked script fetch, pending revoke, CDN failure and unknown paths')


def editor_case(browser,origin):
    ctx,state,tags,outside,errors,editor_api=fixture(browser,origin,1151,COUNTER)
    try:
        page=ctx.new_page();page.goto(origin+ENTRY+'/settings')
        expect(page.get_by_role('heading',name='Настройки сайта',exact=True)).to_be_visible()
        page.get_by_role('tab',name='Главная и SEO',exact=True).click()
        field=page.get_by_label('Номер счётчика Яндекс Метрики (необязательно)',exact=True)
        expect(field).to_be_visible();expect(field).to_have_value('')
        # All settings stay in one existing form: hidden-tab validation must
        # take us back to the invalid SEO/analytics input without a PUT.
        field.fill('0123')
        page.get_by_role('tab',name='Оформление',exact=True).click()
        page.get_by_role('button',name='Сохранить настройки',exact=True).click()
        expect(page.get_by_role('tab',name='Главная и SEO',exact=True)).to_have_attribute('aria-selected','true')
        expect(field).to_be_focused()
        assert not state['writes']
        field.fill(COUNTER)
        page.get_by_role('tab',name='Оформление',exact=True).click()
        expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_be_visible()
        page.get_by_role('tab',name='Главная и SEO',exact=True).click()
        expect(field).to_have_value(COUNTER)
        state['hold_write']=True
        page.get_by_role('button',name='Сохранить настройки',exact=True).click()
        expect(page.get_by_role('button',name='Сохранить настройки',exact=True)).to_be_disabled()
        for _ in range(50):
            if state.get('held_write'):break
            page.wait_for_timeout(20)
        assert state.get('held_write')
        assert state['writes'][-1]['values']['metrica_counter_id']==COUNTER
        # Change the number before the earlier request resolves; no stale overwrite.
        field.fill('123456780')
        held,response=state.pop('held_write')
        held.fulfill(status=200,json=response,headers={'Cache-Control':'no-store'})
        expect(page.get_by_text('Сохранено.',exact=True)).to_be_visible()
        expect(field).to_have_value('123456780')
        expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_be_visible()
        state['hold_write']=False
        page.get_by_role('button',name='Сохранить настройки',exact=True).click()
        expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_have_count(0)
        assert state['writes'][-1]['values']['metrica_counter_id']=='123456780'
        assert state['writes'][-1]['expected_version']==2
        field.fill('')
        page.get_by_role('button',name='Сохранить настройки',exact=True).click()
        expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_have_count(0)
        assert state['writes'][-1]['values']['metrica_counter_id'] is None
        assert state['writes'][-1]['expected_version']==3
        expect(banner(page)).to_have_count(0);no_external(tags,outside,errors)
        # Editor build contains no public loader, even if served at a public route.
        state['counter']=COUNTER
        page.goto(origin+'/');expect(page.locator('.site-header')).to_be_visible()
        page.wait_for_timeout(300)
        expect(banner(page)).to_have_count(0);no_external(tags,outside,errors)
        print('PASS Metrica editor: verified SEO tab, hidden-field validation, preserved newer edit/CAS, nullable field, no loader even on public route of editor build')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--editor',choices=('0','1'),required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args()
    dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    source_has_tag=any(TAG.encode() in p.read_bytes() for p in (dist/'js').glob('*.js'))
    assert source_has_tag == (args.editor=='0'),'Official tag loader must be absent in editor build'
    with TemporaryDirectory(prefix='logos-metrica-smoke-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        if args.editor=='1':editor_case(browser,origin)
                        else:
                            for width in (390,1280):public_cases(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
