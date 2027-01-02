"""M05 actual built frontend on synthetic HTTPS fixture; real PG/ACL separate."""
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
ENTRY='/staff-logos';API='/api/editor/methodology/';RESEARCH='/api/editor/researches'


def check(browser,origin,width):
    owner,other=str(uuid4()),str(uuid4());actor=owner;damage=width==390;delayed={'next':False};errors=[];external=[];creates=[]
    dirs={};methods={};versions={};researches={};pins={}
    for name in ('Нравственное богословие','Догматическое богословие','Сравнительное богословие и религиоведение','Философская критика'):
        uid=str(uuid4());row={'id':uid,'name':name,'description':'','status':'active','version':1,'is_default':True,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};dirs[uid]=row;versions[uid]=[dict(row)]
    for name in ('Исследование A','Исследование B'):
        uid=str(uuid4());researches[uid]={'id':uid,'title':name,'label':name,'initial_intent':'Замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};pins[uid]={'research_id':uid,'version':0,'items':[],'last_change':None}
    a,b=list(researches.values());ctx=browser.new_context(viewport={'width':width,'height':920},ignore_https_errors=True)
    def intercept(route):
        nonlocal damage,actor
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def method_view(row):
            if 'direction_id' not in row:return row
            d=dirs.get(row['direction_id']);v=versions[row['direction_id']][row['direction_version']-1] if d else None
            return {**row,'direction_reference':{'pinned_name':v['name'],'pinned_version':v['version'],'current_name':d['name'],'current_version':d['version'],'current_status':d['status']} if d else None}
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':'author','permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        if path.startswith(API) or path.startswith(RESEARCH):
            assert req.headers.get('x-logos-research-actor')==owner
            if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path.startswith(API):
            parts=path[len(API):].split('/');kind=parts[0];records=dirs if kind=='direction' else methods
            if len(parts)==1:
                if req.method=='GET':reply({'items':[{'id':row['id'],'label':row['name' if kind=='direction' else 'title'],'version':row['version'],'status':row['status'],'is_default':row['is_default'],**({'kind':row['kind']} if kind=='methodology' else {})} for row in records.values()],'before':None});return
                value=req.post_data_json;uid=value['uid']
                if kind=='methodology':creates.append(value)
                if uid in records:assert kind=='methodology' and creates[0]==value;reply(method_view(records[uid]));return
                row={**value,'id':uid,'version':1,'status':'active','is_default':False,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP};row.pop('uid');records[uid]=row;versions[uid]=[dict(row)]
                if kind=='methodology' and damage:damage=False;reply({},201);return
                reply(method_view(row),201);return
            row=records[parts[1]]
            if len(parts)==2:
                if req.method=='GET':reply(method_view(row));return
                value=req.post_data_json;assert value['expected_version']==row['version'];
                if value['operation']=='revise':row.update(value['fields'])
                elif value['operation']=='archive':row['status']='archived'
                else:raise AssertionError(value)
                row['version']+=1;versions[row['id']].append(dict(row));reply(method_view(row));return
            if len(parts)==3:reply({'items':[{'version':v['version'],'status':v['status'],'created_at':v['created_at']} for v in reversed(versions[row['id']])],'before':None});return
            if len(parts)==4:
                result=method_view(versions[row['id']][int(parts[3])-1]);
                if delayed['next'] and kind=='methodology':delayed['next']=False;actor=other
                reply(result);return
        if path==RESEARCH:reply({'items':list(researches.values()),'before':None});return
        if path==RESEARCH+'/types':reply({'items':[],'next_before':None});return
        if path.startswith(RESEARCH+'/'):
            parts=path[len(RESEARCH)+1:].split('/');rid=parts[0]
            if len(parts)==1:reply(researches[rid]);return
            if parts[1]=='links':reply({'research_id':rid,'version':0,'items':[],'last_change':None});return
            if parts[1]=='link-options':reply({'items':[],'before':None});return
            if parts[1]=='methodology':
                state=pins[rid]
                if req.method=='GET':reply(state);return
                value=req.post_data_json;assert value['expected_version']==state['version'];op=value['operation']
                if op=='pin':
                    snap=versions[value['target_id']][value['target_version']-1];item={'id':str(uuid4()),'kind':value['kind'],'target_id':value['target_id'],'target_version':value['target_version'],'label':snap.get('name') or snap['title']};state['items'].append(item);pid=item['id']
                else:assert op=='unpin';pid=value['pin_id'];state['items']=[row for row in state['items'] if row['id']!=pid]
                state['version']+=1;state['last_change']={'operation':op,'pin_id':pid,'version':state['version']};reply(state);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+ENTRY);p.get_by_role('button',name='Методология',exact=True).click();pane=p.locator('.methodology');expect(pane.get_by_role('button',name='Нравственное богословие',exact=False)).to_be_visible();pane.get_by_role('button',name='Нравственное богословие',exact=False).click();expect(pane.get_by_label('Название направления')).to_be_disabled();pane.get_by_role('button',name='Создать свою копию').click();pane.get_by_label('Название направления').fill('Личное направление');pane.get_by_label('Описание',exact=True).fill('Исходное описание');pane.get_by_role('button',name='Сохранить',exact=True).click();expect(pane.get_by_text('Версия 1',exact=True)).to_be_visible();direction=next(row for row in dirs.values() if row['name']=='Личное направление')
        pane.get_by_role('button',name='К списку',exact=True).click();pane.get_by_role('button',name='Методики и шаблоны').click();pane.get_by_role('button',name='Новая методика').click();title='Методика fixture';pane.get_by_label('Вид методики').select_option('template');pane.get_by_label('Название методики').fill(title);pane.get_by_label('Текст методики').fill('Исходная методика');pane.get_by_role('button',name='Добавить проверочный пункт').click();pane.get_by_label('Проверочный пункт 1',exact=True).fill('Первый критерий\nпродолжение одного пункта');pane.get_by_role('button',name='Добавить проверочный пункт').click();pane.get_by_label('Проверочный пункт 2',exact=True).fill('Второй критерий');pane.get_by_label('Направление',exact=True).select_option(direction['id']+':1');pane.get_by_role('button',name='Сохранить',exact=True).click()
        if width==390:
            expect(pane.get_by_role('button',name='Проверить и повторить запрос')).to_be_visible();expect(pane.get_by_label('Текст методики')).to_have_value('Исходная методика');pane.get_by_role('button',name='Проверить и повторить запрос').click();expect(pane.get_by_role('button',name='Проверить и повторить запрос')).to_have_count(0);assert len(creates)==2 and creates[0]==creates[1]
        expect(pane.get_by_text('Версия 1',exact=True)).to_be_visible();mid=creates[0]['uid'];assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        def open_research(row):p.get_by_role('button',name='Исследования',exact=True).click();p.get_by_role('button',name=row['title'],exact=False).click();p.get_by_role('tab',name='Методология',exact=True).click();panel=p.locator('.research-methodology');expect(panel.get_by_role('heading',name='Методология исследования')).to_be_visible();return panel
        def pin(panel,ver):panel.get_by_text('Закрепить направление или методику',exact=True).click();panel.get_by_label('Категория методологии').select_option('methodology');panel.get_by_label('Запись методологии').select_option(mid);panel.get_by_label('Точная версия').select_option(str(ver));panel.get_by_role('button',name='Закрепить',exact=True).click()
        panel=open_research(a);pin(panel,1);expect(panel.get_by_text(title,exact=True)).to_be_visible();p.get_by_role('button',name='К списку',exact=True).click();p.get_by_role('button',name=b['title'],exact=False).click();p.get_by_role('tab',name='Методология',exact=True).click();panel=p.locator('.research-methodology');pin(panel,1);expect(panel.get_by_text(title,exact=True)).to_be_visible()
        p.get_by_role('button',name='Методология',exact=True).click();pane=p.locator('.methodology');pane.get_by_role('button',name='Личное направление',exact=False).click();pane.get_by_label('Название направления').fill('Переименованное направление');pane.get_by_role('button',name='Сохранить',exact=True).click();expect(pane.get_by_text('Версия 2',exact=True)).to_be_visible();pane.get_by_role('button',name='К списку',exact=True).click();pane.get_by_role('button',name='Методики и шаблоны').click();pane.get_by_role('button',name=title,exact=False).click();expect(pane.get_by_label('Проверочный пункт 1',exact=True)).to_have_value('Первый критерий\nпродолжение одного пункта');expect(pane.get_by_role('button',name='Сохранить',exact=True)).to_be_disabled();expect(pane.get_by_label('Направление',exact=True)).to_have_value(direction['id']+':1');expect(pane.get_by_label('Направление',exact=True).locator('option:checked')).to_contain_text('Личное направление');pane.get_by_label('Направление',exact=True).select_option(direction['id']+':2');newtitle='Новая редакция';pane.get_by_label('Название методики').fill(newtitle);pane.get_by_label('Текст методики').fill('Изменённая методика');pane.get_by_role('button',name='Сохранить',exact=True).click();expect(pane.get_by_text('Версия 2',exact=True)).to_be_visible()
        panel=open_research(a);expect(panel.get_by_text(title,exact=True)).to_be_visible();panel.get_by_role('button',name='Читать редакцию: '+title).click();expect(panel.locator('.research-methodology__snapshot')).to_contain_text('Исходная методика');expect(panel.locator('.research-methodology__snapshot')).to_contain_text('Первый критерий');panel.get_by_role('button',name='Снять закрепление: '+title).click();expect(panel.get_by_text(title,exact=True)).to_have_count(0);pin(panel,2);expect(panel.get_by_text(newtitle,exact=True)).to_be_visible()
        p.get_by_role('button',name='К списку',exact=True).click();p.get_by_role('button',name=b['title'],exact=False).click();p.get_by_role('tab',name='Методология',exact=True).click();panel=p.locator('.research-methodology');expect(panel.get_by_text(title,exact=True)).to_be_visible();assert pins[a['id']]['items'][0]['target_version']==2 and pins[b['id']]['items'][0]['target_version']==1
        panel.get_by_text('Закрепить направление или методику',exact=True).click();panel.get_by_label('Категория методологии').select_option('direction');panel.get_by_label('Запись методологии').select_option(direction['id']);panel.get_by_label('Точная версия').select_option('1');actor=other;panel.get_by_role('button',name='Закрепить',exact=True).click();expect(p.get_by_role('heading',name='Исследования',exact=True)).not_to_be_visible();assert len(pins[b['id']]['items'])==1
        actor=owner;p.goto(origin+ENTRY);p.get_by_role('button',name='Методология',exact=True).click();pane=p.locator('.methodology');pane.get_by_role('button',name='Методики и шаблоны').click();pane.get_by_role('button',name=newtitle,exact=False).click();pane.get_by_text('История версий',exact=True).click();delayed['next']=True;pane.get_by_role('button',name='Версия 1',exact=True).click();expect(pane).not_to_be_visible();assert not delayed['next'];expect(p.get_by_text('Исходная методика',exact=True)).to_have_count(0)
        assert not errors and not external,(errors,external);print(f'M05 HTTPS Chromium {width}: configurable defaults, template/checklist, exact v1 pins survive v2, explicit repin, actor/replay PASS')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-methodology-') as work:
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
