"""M04 production frontend HTTPS fixture; owner ACL and target invariance also tested on actual PG."""
import argparse
import importlib.util
import ssl
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
ENTRY='/staff-logos';API='/api/editor/researches'


def check(browser,origin,width):
    owner,other,rid=str(uuid4()),str(uuid4()),str(uuid4());actor=owner;role_state="admin";hide_foreign=False;errors=[];external=[];writes=[];damage=width==390
    research={'id':rid,'title':'Стендовое исследование','initial_intent':'Замысел','subject':'','motivation':'','overview':'','next_action':'','readiness':'','type_id':None,'priority':None,'status':'idea','previous_status':None,'version':1,'created_at':public_smoke.STAMP,'updated_at':public_smoke.STAMP}
    targets={kind:{'id':str(uuid4()),'label':label} for kind,label in [('work','Произведение fixture'),('publication','Материал fixture'),('note','Заметка fixture'),('research','Другое исследование fixture')]}
    state={'research_id':rid,'version':0,'items':[],'last_change':None};ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def intercept(route):
        nonlocal damage
        req=route.request;parsed=urlsplit(req.url);path=parsed.path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':actor,'role':role_state,'permissions':['read','write','create']});return
        if path in ('/api/editor/materials','/api/editor/categories'):reply({'items':[],'next_before':None});return
        if not path.startswith(API):reply({},404);return
        assert req.headers.get('x-logos-research-actor')==owner
        if actor!=owner:reply({'code':'research_actor_mismatch'},409);return
        if path==API and req.method=='GET':reply({'items':[{**research,'label':research['title']}],'before':None});return
        if path==API+'/types':reply({'items':[],'next_before':None});return
        if path==API+'/'+rid and req.method=='GET':reply(research);return
        if path==API+'/'+rid+'/link-options':
            k=parse_qs(parsed.query)['kind'][0];reply({'items':[] if hide_foreign and k=='publication' else [targets[k]],'before':None});return
        if path==API+'/'+rid+'/links' and req.method=='GET':
            reply({**state,'items':[x for x in state['items'] if not (hide_foreign and x['kind']=='publication')]});return
        if path==API+'/'+rid+'/methodology' and req.method=='GET':reply({'research_id':rid,'version':0,'items':[],'last_change':None});return
        if path==API+'/'+rid+'/links' and req.method=='PUT':
            value=req.post_data_json;writes.append(value)
            if value['expected_version']!=state['version']:reply({},409);return
            if value['operation']=='link':
                assert value['target_id']==targets[value['kind']]['id'];item={'id':str(uuid4()),'target_id':value['target_id'],'label':targets[value['kind']]['label'],'kind':value['kind'],'role':value['role'],'position':value['position'],'locator':value['locator']};state['items'].append(item);link_id=item['id']
            else:assert value['operation']=='unlink';link_id=value['link_id'];state['items']=[row for row in state['items'] if row['id']!=link_id]
            state['version']+=1;state['last_change']={'operation':value['operation'],'link_id':link_id,'version':state['version']}
            if damage:damage=False;reply({});return
            reply(state);return
        reply({},404)
    ctx.route('**/*',intercept);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));dialogs=[];p.on('dialog',lambda d:(dialogs.append(d.type),d.dismiss()))
    try:
        p.goto(origin+ENTRY+'?section=research');p.get_by_role('button',name=research['title'],exact=False).click();p.get_by_role('tab',name='Материалы и заметки',exact=True).click();panel=p.locator('.research-links');expect(panel.get_by_role('heading',name='Связанные материалы')).to_be_visible();expect(panel.get_by_text('Связей пока нет.',exact=True)).to_be_visible();panel.get_by_text('Добавить связь',exact=True).click()
        def select(kind,role,locator):
            panel.get_by_label('Тип материала').select_option(kind);panel.get_by_label('Существующий материал').select_option(targets[kind]['id']);panel.get_by_label('Назначение связи').select_option(role);panel.get_by_label('Глава / часть / локатор (личная пометка)').fill(locator)
        select('work','primary','Приватная глава')
        p.get_by_role('button',name='К списку',exact=True).click();assert dialogs
        expect(panel.get_by_label('Глава / часть / локатор (личная пометка)')).to_have_value('Приватная глава')
        n=len(dialogs);p.get_by_role('navigation',name='Разделы редакции').get_by_role('button',name='Заметки').click();assert len(dialogs)==n+1
        expect(panel.get_by_label('Глава / часть / локатор (личная пометка)')).to_have_value('Приватная глава')
        assert p.evaluate("()=>{const e=new Event('beforeunload',{cancelable:true});window.dispatchEvent(e);return e.defaultPrevented}")
        panel.get_by_role('button',name='Связать',exact=True).click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить связь')).to_be_visible();expect(panel.get_by_label('Глава / часть / локатор (личная пометка)')).to_have_value('Приватная глава');expect(panel.get_by_text('Связи сохранены.',exact=True)).to_have_count(0);panel.get_by_role('button',name='Проверить и повторить связь').click();expect(panel.get_by_role('button',name='Проверить и повторить связь')).to_have_count(0);assert len(writes)==2 and writes[0]==writes[1]
        expect(panel.get_by_text(targets['work']['label'],exact=True)).to_be_visible();expect(panel.get_by_label('Глава / часть / локатор (личная пометка)')).to_have_value('');assert panel.get_by_label('Существующий материал').locator(f'option[value="{targets["work"]["id"]}"]').count()==0
        for kind,role in [('note','evidence'),('publication','reference'),('research','continues')]:
            select(kind,role,'Личная связь');panel.get_by_role('button',name='Связать',exact=True).click();expect(panel.get_by_text(targets[kind]['label'],exact=True)).to_be_visible()
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');panel.get_by_role('button',name='Удалить связь: '+targets['work']['label']).click();expect(panel.get_by_text(targets['work']['label'],exact=True)).to_have_count(0);assert state['version']==5 and len(state['items'])==3
        panel.get_by_label('Тип материала').select_option('publication')
        expect(panel.get_by_text(targets['publication']['label'],exact=True)).to_be_visible()
        hide_foreign=True;role_state='author';panel.get_by_role('button',name='Обновить связи').click()
        expect(panel.get_by_text(targets['publication']['label'],exact=True)).to_have_count(0)
        expect(panel.get_by_label('Существующий материал')).to_be_visible()
        assert panel.get_by_label('Существующий материал').locator(f'option[value="{targets["publication"]["id"]}"]').count()==0
        # Already loaded options remain stale after account change; actor check
        # must retire the form, not write as the other account.
        actor=owner;select('work','primary','Старая форма');actor=other;panel.get_by_role('button',name='Связать',exact=True).click();expect(p.get_by_role('heading',name='Исследования',exact=True)).not_to_be_visible();assert state['version']==5
        assert not errors and not external,(errors,external);print(f'M04 HTTPS Chromium {width}: all four links, duplicate exclusion, exact receipt/retry, unlink, stale actor PASS')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-links-') as work:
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
