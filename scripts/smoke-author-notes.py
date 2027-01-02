"""M03 real built browser against isolated HTTPS fixture; PG tests are separate."""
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
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/notes'


def check(browser,origin,width):
    owner,other=str(uuid4()),str(uuid4());actor=owner;row=None;history=[];creates=[];updates=[];errors=[];external=[];media=[];lost=width==360;late=width==390;p=None;reload_check=False;switch_after=False;locked=[]
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def attempt_locked(operation):
        locked.append(operation)
        title=p.get_by_label('Название (необязательно)');kind=p.get_by_label('Тип происхождения');detail=p.get_by_label('Источник и обстоятельства (необязательно)');date=p.get_by_label('Дата и время наблюдения (необязательно)')
        for field in (title,kind,detail,date):expect(field).to_be_disabled()
        for field,value,event in ((title,'НЕ ПРИНИМАТЬ','input'),(kind,'quotation','change'),(detail,'НЕ ПРИНИМАТЬ','input'),(date,'2027-01-03T11:00:00','input')):
            field.evaluate('(el,args)=>{el.value=args[0];el.dispatchEvent(new Event(args[1],{bubbles:true}))}',[value,event])
        if width!=1280:
            field=p.get_by_label('Текст заметки');expect(field).to_be_disabled();field.evaluate("el=>{el.value='НЕ ПРИНИМАТЬ';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        elif p.locator('#editor-body-source').is_visible():
            field=p.locator('#editor-body-source');expect(field).to_have_attribute('readonly','');field.evaluate("el=>{el.value='<p>НЕ ПРИНИМАТЬ</p>';el.dispatchEvent(new Event('input',{bubbles:true}))}")
        else:expect(p.locator('#editor-body')).to_have_attribute('contenteditable','false')
    def intercept(route):
        nonlocal row,lost,late,reload_check,switch_after,actor
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if path.startswith('/api/editor/media/'):media.append(path)
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        if not path.startswith(API):reply({},404);return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path==API and req.method=='GET':reply({'items':[row] if row else [],'before':None});return
        if path==API and req.method=='POST':
            value=req.post_data_json;creates.append(value)
            if row is None:
                row={**value,'id':value['uid'],'status':'active','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};history.append(dict(row,operation='create'))
                if lost:lost=False;reply({},201);return
            else:assert creates[0]==value
            reply(row,200 if len(creates)>1 else 201);return
        if path==API+'/'+row['id'] and req.method=='GET':
            if reload_check:reload_check=False;attempt_locked('reload')
            reply(row);return
        if path==API+'/'+row['id'] and req.method=='PUT':
            value=req.post_data_json;updates.append(value)
            if value['expected_version']!=row['version']:reply({'detail':'Conflict'},409);return
            prior=dict(row);op=value['operation']
            if op=='revise':row.update(value['fields'])
            elif op=='archive':row.update(previous_status='active',status='archived')
            elif op=='trash':row.update(previous_status=row['status'],status='trashed')
            elif op=='restore':row.update(status=row['previous_status'],previous_status='active' if row['previous_status']=='archived' else None)
            else:raise AssertionError(op)
            row['version']+=1;history.append(dict(row,operation=op))
            if late and op=='revise':late=False;p.get_by_label('Текст заметки').fill('Поздняя ручная правка');reply(prior);return
            if op in ('archive','trash','restore'):
                attempt_locked(op)
                if switch_after:switch_after=False;actor=other
            reply(row);return
        if path==API+'/'+row['id']+'/history':reply({'items':[{'version':r['version'],'operation':r['operation'],'created_at':r['created_at']} for r in reversed(history)],'before':None});return
        if path.startswith(API+'/'+row['id']+'/history/'):reply(history[int(path.rsplit('/',1)[1])-1]);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+ENTRY);p.get_by_role('button',name='Заметки',exact=True).click();expect(p.get_by_role('heading',name='Заметки',exact=True)).to_be_visible();rich=width==1280;p.get_by_role('button',name='Заметка с форматированием' if rich else 'Быстрая заметка').click()
        if rich:
            p.get_by_role('button',name='HTML-исходник',exact=True).click();p.locator('#editor-body-source').fill(f'<p>Нельзя <img data-logos-editor-image="{uuid4()}" alt="x"></p>');expect(p.get_by_text('Исправьте HTML. Изображения',exact=False)).to_be_visible();expect(p.get_by_role('button',name='Сохранить исходную запись')).to_be_disabled();p.locator('#editor-body-source').fill('<p>Первоначальная <strong>мысль</strong></p>');p.get_by_role('button',name='HTML-исходник',exact=True).click();expect(p.locator('#editor-body strong')).to_have_text('мысль')
            p.locator('#editor-body').evaluate('''(el,html)=>{el.focus();const r=document.createRange();r.selectNodeContents(el);r.collapse(false);getSelection().removeAllRanges();getSelection().addRange(r);const dt=new DataTransfer();dt.setData('text/html',html);el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))}''',f'<img data-logos-editor-image="{uuid4()}" alt="x"><img src="https://invalid.test/x"><strong> Вставка </strong>');expect(p.locator('#editor-body')).to_contain_text('Вставка');expect(p.locator('#editor-body img')).to_have_count(0)
        else:p.get_by_label('Текст заметки').fill('Первоначальная мысль')
        p.get_by_text('Происхождение записи',exact=True).click();p.get_by_label('Тип происхождения').select_option('dictation');p.get_by_label('Источник и обстоятельства (необязательно)').fill('Исходная диктовка');p.get_by_role('button',name='Сохранить исходную запись').click()
        if width==360:
            expect(p.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible();expect(p.get_by_label('Текст заметки')).to_have_value('Первоначальная мысль');expect(p.get_by_text('Заметка сохранена.',exact=True)).to_have_count(0);p.get_by_role('button',name='Проверить и повторить запрос').click();assert len(creates)==2 and creates[0]==creates[1]
        expect(p.get_by_text('Версия 1',exact=True)).to_be_visible();assert row['title']=='';assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if rich:p.locator('#editor-body').fill('Новая редакция HTML')
        else:p.get_by_label('Текст заметки').fill('Ручная расшифровка')
        if width==390:
            expect(p.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible(timeout=12000);expect(p.get_by_text('Версия 1',exact=True)).to_be_visible();expect(p.get_by_label('Текст заметки')).to_have_value('Поздняя ручная правка');expect(p.get_by_text('Заметка сохранена.',exact=True)).to_have_count(0);p.get_by_role('button',name='Проверить и повторить запрос').click()
        expect(p.get_by_text('Версия 3' if width==390 else 'Версия 2',exact=True)).to_be_visible(timeout=14000)
        if width==390:expect(p.get_by_label('Текст заметки')).to_have_value('Поздняя ручная правка');assert len(updates)==3 and updates[0]==updates[1] and updates[2]['expected_version']==2
        p.get_by_text('Исходная запись и история',exact=True).click();p.get_by_role('button',name='Версия 1 · Исходная запись').click();expect(p.locator('.author-notes__snapshot')).to_contain_text('Первоначальная');assert p.locator('#editor-body').count()==(1 if rich else 0)
        p.get_by_role('button',name='В архив',exact=True).click();expect(p.get_by_role('button',name='Восстановить',exact=True)).to_be_visible();p.get_by_role('button',name='В корзину',exact=True).click();expect(p.get_by_role('button',name='В корзину',exact=True)).to_have_count(0);p.get_by_role('button',name='Восстановить',exact=True).click();expect(p.get_by_role('button',name='В корзину',exact=True)).to_be_visible();p.get_by_role('button',name='Восстановить',exact=True).click();expect(p.get_by_role('button',name='В архив',exact=True)).to_be_visible();assert row['status']=='active'
        if rich:p.get_by_role('button',name='HTML-исходник',exact=True).click();expect(p.locator('#editor-body-source')).to_be_visible()
        reload_check=True;p.get_by_role('button',name='Обновить с сервера').click();expect(p.get_by_role('button',name='Обновить с сервера')).to_be_enabled();assert locked==['archive','trash','restore','restore','reload'],locked
        assert row['title']=='' and row['provenance_kind']=='dictation' and row['provenance_detail']=='Исходная диктовка' and row['observed_at'] is None and 'НЕ ПРИНИМАТЬ' not in row['content']
        expect(p.get_by_label('Название (необязательно)')).to_have_value('');expect(p.get_by_label('Тип происхождения')).to_have_value('dictation');expect(p.get_by_label('Источник и обстоятельства (необязательно)')).to_have_value('Исходная диктовка');expect(p.get_by_label('Дата и время наблюдения (необязательно)')).to_have_value('')
        if rich:expect(p.locator('#editor-body-source')).to_have_value(row['content']);switch_after=True;p.get_by_role('button',name='В архив',exact=True).click();expect(p.get_by_role('heading',name='Заметки',exact=True)).not_to_be_visible();assert row['status']=='archived'
        if width==390:
            actor=other;p.get_by_label('Текст заметки').fill('Старая форма чужой сессии');p.get_by_role('button',name='Сохранить сейчас').click();expect(p.get_by_role('heading',name='Заметки',exact=True)).not_to_be_visible();assert row['content']=='Поздняя ручная правка'
        assert not errors and not external and not media,(errors,external,media)
        print(f'M03 HTTPS Chromium {width}: title optional, original, autosave, no media, archive/trash/restore, actor/replay, lifecycle/reload lock PASS')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-notes-') as work:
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
