"""Production frontend editor on local HTTPS; mocked API. Real ACL covered by backend tests."""
import argparse
import importlib.util
import ssl
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos'
API='/api/editor/researches'


def check(browser,origin,width):
    owner=str(uuid4());other=str(uuid4());actor=owner;row=None;revisions=[];requests=[];stale_writes=[];errors=[];external=[];lost=width==390;damaged=width==360;stale=width==390
    permissions=['read','write','create']
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def intercept(route):
        nonlocal row,lost,damaged,stale
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':permissions});return
        if path=='/api/editor/materials':reply({'items':[],'next_before':None});return
        if path=='/api/editor/categories':reply({'items':[],'next_before':None});return
        if not path.startswith(API):reply({},404);return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:
            if req.method=='PUT' and row is not None and path==API+'/'+row['id']:stale_writes.append(req.post_data_json)
            reply({'code':'research_actor_mismatch'},409);return
        if path==API+'/types':reply({'items':[],'next_before':None});return
        if path==API and req.method=='GET':reply({'items':[{**row,'label':row['title'] or row['initial_intent'][:120]}] if row else [],'before':None});return
        if path==API and req.method=='POST':
            value=req.post_data_json;requests.append(value)
            if row is None:
                row={**value,'id':value['uid'],'version':1,'previous_status':None,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};revisions.append(dict(row,operation='create'))
                if lost:lost=False;route.abort();return
                if damaged:damaged=False;reply({},201);return
            else:assert requests[0]==value
            reply(row,200 if len(requests)>1 else 201);return
        if path==API+'/'+row['id'] and req.method=='GET':reply(row);return
        if path==API+'/'+row['id']+'/links' and req.method=='GET':reply({'research_id':row['id'],'version':0,'items':[],'last_change':None});return
        if path==API+'/'+row['id']+'/link-options' and req.method=='GET':reply({'items':[],'before':None});return
        if path==API+'/'+row['id']+'/methodology' and req.method=='GET':reply({'research_id':row['id'],'version':0,'items':[],'last_change':None});return
        if path==API+'/'+row['id'] and req.method=='PUT':
            value=req.post_data_json
            if value['expected_version']!=row['version']:reply({'detail':'Conflict'},409);return
            previous=dict(row);op=value['operation']
            if op=='revise':assert 'initial_intent' not in value['fields'];row.update(value['fields'])
            elif op=='archive':row.update(previous_status=row['status'],status='archived')
            elif op=='restore':row.update(status=row['previous_status'],previous_status=None)
            else:raise AssertionError(op)
            row['version']+=1;revisions.append(dict(row,operation=op))
            if stale and op=='revise':stale=False;reply(previous);return
            reply(row);return
        if path==API+'/'+row['id']+'/history':reply({'items':[{'version':r['version'],'operation':r['operation'],'created_at':r['created_at']} for r in reversed(revisions)],'before':None});return
        if path.startswith(API+'/'+row['id']+'/history/'):
            version=int(path.rsplit('/',1)[1]);reply(revisions[version-1]);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+ENTRY);p.get_by_role('button',name='Исследования',exact=True).click();expect(p.get_by_role('heading',name='Исследования',exact=True)).to_be_visible();p.get_by_role('button',name='Новое исследование').click()
        expect(p.get_by_role('button',name='Сохранить',exact=True)).to_be_disabled();
        if width!=360:p.get_by_label('Название (необязательно)',exact=True).fill('Личное исследование');
        p.get_by_label('Первоначальный замысел').fill('Исходная мысль');p.get_by_label('Обзор',exact=True).fill('<script>private only</script>');p.get_by_label('Ручной приоритет (0–100)').fill('71');p.get_by_label('Состояние',exact=True).select_option('researching');p.get_by_role('button',name='Сохранить',exact=True).click()
        if width in (360,390):
            expect(p.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible();expect(p.get_by_label('Первоначальный замысел')).to_have_value('Исходная мысль');expect(p.get_by_text('Исследование сохранено.',exact=True)).to_have_count(0);p.get_by_role('button',name='Проверить и повторить запрос').click();assert len(requests)==2 and requests[0]==requests[1]
        expect(p.get_by_text('Исследование сохранено.',exact=True)).to_be_visible();expect(p.get_by_label('Первоначальный замысел')).to_have_attribute('readonly','');expect(p.get_by_label('Обзор',exact=True)).to_have_value('<script>private only</script>')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if width==360:p.get_by_label('Название (необязательно)',exact=True).fill('Личное исследование')
        p.get_by_label('Следующий шаг').fill('Новая правка');p.get_by_role('button',name='Сохранить',exact=True).click();
        if width==390:
            expect(p.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible();expect(p.get_by_text('Версия 1',exact=True)).to_be_visible();expect(p.get_by_label('Следующий шаг')).to_have_value('Новая правка');expect(p.get_by_text('Исследование сохранено.',exact=True)).to_have_count(0);p.get_by_role('button',name='Проверить и повторить запрос').click()
        expect(p.get_by_text('Версия 2',exact=True)).to_be_visible();p.get_by_role('tab',name='История',exact=True).click();p.get_by_text('История версий',exact=True).click();p.get_by_role('button',name='Версия 1 · Создание').click();expect(p.locator('.research__snapshot')).to_contain_text('Исходная мысль');assert p.locator('.research__snapshot script').count()==0
        p.get_by_role('tab',name='Замысел',exact=True).click();p.get_by_role('button',name='В архив',exact=True).click();expect(p.get_by_role('button',name='Восстановить',exact=True)).to_be_visible();assert not p.locator('#workspace-pane-history details').evaluate('(el)=>el.open');p.get_by_role('button',name='Восстановить',exact=True).click();expect(p.get_by_text('Версия 4',exact=True)).to_be_visible();p.get_by_role('button',name='К списку',exact=True).click();expect(p.get_by_role('button',name='Личное исследование',exact=False)).to_be_visible()
        p.reload();expect(p.get_by_role('button',name='Личное исследование',exact=False)).to_be_visible();p.get_by_role('button',name='Личное исследование',exact=False).click();expect(p.get_by_label('Следующий шаг')).to_have_value('Новая правка')
        # New methodology panel performs an additional actor verification on mount;
        # wait for its completed state before exercising the stale-form write.
        p.get_by_role('tab',name='Методология',exact=True).click();expect(p.locator('.research-methodology').get_by_text('Редакции ещё не закреплены.',exact=True)).to_be_visible()
        p.get_by_role('tab',name='Материалы и заметки',exact=True).click();expect(p.get_by_text('Связей пока нет.',exact=True)).to_be_visible()
        p.get_by_role('tab',name='Замысел',exact=True).click();expect(p.get_by_label('Следующий шаг')).to_be_visible()
        actor=other;p.get_by_label('Следующий шаг').fill('Старая форма');p.get_by_role('button',name='Сохранить',exact=True).click();expect(p.get_by_role('heading',name='Исследования',exact=True)).not_to_be_visible();assert p.get_by_text('Старая форма',exact=True).count()==0;assert row['next_action']=='Новая правка';assert len(stale_writes)==1 and stale_writes[0]['fields']['next_action']=='Старая форма'
        assert not errors and not external,(errors,external)
        print(f'M02 HTTPS Chromium {width}: private form, replay, history, archive/restore, reload, stale actor PASS')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args()
    dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-research-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (360,390,1280):check(browser,origin,width)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
