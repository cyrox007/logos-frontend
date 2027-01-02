"""M07 built editor smoke with synthetic owner-scoped HTTP fixtures."""
import argparse,importlib.util,ssl,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/researches'
def check(browser,origin,width):
    owner,other,rid,nid,useid,sid=str(uuid4()),str(uuid4()),str(uuid4()),str(uuid4()),str(uuid4()),str(uuid4());actor=owner;damage=width==390;errors=[];external=[];writes=[];claim=None;history=[]
    research={'id':rid,'title':'M07 fixture','initial_intent':'Замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP}
    note={'id':nid,'title':'Исходная заметка','version':2,'content':'Поздняя мысль','content_format':'text'}
    use={'id':useid,'research_id':rid,'source_id':sid,'source_snapshot':{'description':'Источник fixture'},'version':1,'verification':'pending','locator':{'type':'page','page':'12'},'mode':'quote'}
    use2={**use,'id':str(uuid4()),'locator':{'type':'page','page':'87'},'mode':'paraphrase'};use_history={1:dict(use)}
    path=API+'/'+rid+'/claims';ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def intercept(route):
        nonlocal actor,damage,claim
        req=route.request;route_path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not route_path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if route_path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if route_path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if route_path==API:reply({'items':[{**research,'label':research['title']}],'before':None});return
        if route_path==API+'/types':reply({'items':[],'next_before':None});return
        if route_path==API+'/'+rid:reply(research);return
        if route_path in (API+'/'+rid+'/links',API+'/'+rid+'/methodology'):reply({'research_id':rid,'version':0,'items':[],'last_change':None});return
        if route_path==API+'/'+rid+'/link-options':reply({'items':[],'before':None});return
        if route_path=='/api/editor/notes':reply({'items':[note],'before':None});return
        if route_path=='/api/editor/notes/'+nid+'/history/1':reply({**note,'version':1,'content':'Первоначальная мысль'});return
        if route_path==API+'/'+rid+'/sources':reply({'items':[use,use2],'before':None});return
        if route_path.startswith(API+'/'+rid+'/sources/'+useid+'/history/'):reply(use_history[int(route_path.rsplit('/',1)[1])]);return
        if route_path==path:
            if req.method=='GET':reply({'items':[claim] if claim else [],'before':None});return
            value=req.post_data_json;writes.append(value)
            if claim is None:
                claim={**value,'id':value['uid'],'research_id':rid,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};del claim['uid'];history.append(dict(claim))
                if damage:damage=False;reply({},201);return
                reply(claim,201);return
            assert writes[0]==value;reply(history[0]);return
        if claim and route_path==path+'/'+claim['id']:
            if req.method=='GET':reply(claim);return
            if research['status']=='archived':reply({},409);return
            value=req.post_data_json;assert value.pop('expected_version')==claim['version'];claim={**claim,**value,'version':claim['version']+1};history.append(dict(claim));reply(claim);return
        if claim and route_path==path+'/'+claim['id']+'/history':reply({'items':[{'version':r['version'],'created_at':r['created_at']} for r in reversed(history)],'before':None});return
        if claim and route_path==path+'/'+claim['id']+'/history/1':reply(history[0]);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));dialogs=[];p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=research');p.get_by_role('button',name='M07 fixture',exact=False).click();p.get_by_role('tab',name='Мысли',exact=True).click();panel=p.locator('.research-claims')
        panel.get_by_text('Рабочий план и проверки',exact=True).click();panel.get_by_role('button',name='Добавить мысль из заметки').click()
        panel.get_by_label('Исходная собственная заметка').select_option(nid);panel.get_by_label('Редакция исходной заметки').fill('1');panel.get_by_role('button',name='Показать исходную запись').click();expect(panel.locator('.claim-origin')).to_contain_text('Первоначальная мысль')
        panel.get_by_label('Вид мысли').select_option('hypothesis');panel.get_by_label('Краткое название (необязательно)').fill('Проверить гипотезу');panel.get_by_label('Состояние мысли').select_option('in_progress');panel.get_by_label('Проверка мысли').select_option('partial');panel.get_by_label('Ручной приоритет (0–100, необязательно)').fill('70');panel.get_by_label('Порядок в плане').fill('10');panel.get_by_label('Результат / ход проверки').fill('Частичный результат');panel.get_by_label('Выбрать свидетельство').select_option(useid);panel.get_by_role('button',name='Закрепить редакцию').click()
        p.get_by_role('button',name='К списку',exact=True).click();assert dialogs
        expect(panel.get_by_label('Результат / ход проверки')).to_have_value('Частичный результат')
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        panel.get_by_role('button',name='Сохранить мысль').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить запрос мысли')).to_be_visible();expect(panel.get_by_label('Результат / ход проверки')).to_have_value('Частичный результат');panel.get_by_role('button',name='Проверить и повторить запрос мысли').click();expect(panel.get_by_role('button',name='Проверить и повторить запрос мысли')).to_have_count(0);assert len(writes)==2 and writes[0]==writes[1]
        expect(panel.get_by_text('Мысль сохранена.',exact=True)).to_be_visible();assert claim['note_version']==1 and claim['verification']=='partial' and claim['evidence'][0]['use_version']==1 and 'Первоначальная мысль' not in str(claim)
        expect(panel.get_by_label('Выбрать свидетельство').locator('option',has_text='страница: 87')).to_have_count(1)
        use.update(version=2,verification='verified',locator={'type':'game','quest':'New'});use_history[2]=dict(use);panel.get_by_role('button',name='Закрыть мысль').click();panel.get_by_role('button',name='Проверить гипотезу · В работе').click();panel.get_by_role('button',name='Убрать свидетельство').click();panel.get_by_label('Выбрать свидетельство').select_option(useid);panel.get_by_role('button',name='Закрепить редакцию').click();panel.get_by_label('Состояние мысли').select_option('completed');panel.get_by_label('Проверка мысли').select_option('verified');panel.get_by_label('Результат / ход проверки').fill('Проверено вручную');panel.get_by_role('button',name='Сохранить мысль').click();expect(panel.get_by_role('button',name='Проверить гипотезу · Завершено')).to_be_visible();assert claim['version']==2 and claim['note_version']==1 and claim['evidence'][0]['use_version']==2
        panel.get_by_text('История мысли',exact=True).click();panel.get_by_role('button',name='Редакция 1',exact=True).click();expect(panel.locator('.claim-origin')).to_contain_text('Частичный результат');expect(panel.locator('.claim-origin')).to_contain_text('страница: 12');expect(panel.locator('.claim-origin')).not_to_contain_text('New')
        panel.get_by_label('Результат / ход проверки').fill('Новый локальный ввод');research['status']='archived';panel.get_by_role('button',name='Сохранить мысль').click();expect(panel.get_by_text('Исследование переведено в архив.',exact=False)).to_be_visible();expect(panel.get_by_label('Результат / ход проверки')).to_have_value('Новый локальный ввод');expect(panel.get_by_role('button',name='Проверить и повторить запрос мысли')).to_have_count(0);assert claim['version']==2
        research['status']='idea';panel.get_by_role('button',name='Проверить состояние исследования').click();expect(panel.get_by_label('Результат / ход проверки')).to_be_enabled();panel.get_by_role('button',name='Сохранить мысль').click();expect(panel.get_by_text('Мысль сохранена.',exact=True)).to_be_visible();assert claim['version']==3 and claim['outcome']=='Новый локальный ввод'
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');actor=other;panel.get_by_role('button',name='Обновить план').click();expect(panel).not_to_be_visible()
        assert not errors and not external,(errors,external);print(f'M07 HTTPS Chromium {width}: exact note revision, dirty/replay, partial→verified pinned evidence, history, stale actor PASS')
    finally:ctx.close()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-claims-') as work:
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
