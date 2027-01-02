"""M10 built editor synthetic HTTPS: exact proposals and decisions, three-way compare."""
import argparse,importlib.util,ssl,subprocess,json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from hashlib import sha256
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
def hashed(title,content):return sha256(json.dumps([title,content],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def check(browser,origin,width):
    owner,other,uid=(str(uuid4()) for _ in range(3));actor=owner;damage=width==390;decision_damage=width==390;swap=width==1280
    draft={'publication_id':uid,'version':1,'state_version':0,'published_version':None,'status':'draft','category_id':None,'metadata':None,'title':'Статья M10','content':'<p>Точный исходник</p>'}
    path='/api/editor/drafts/'+uid;proposals=path+'/proposals';rows={};revs={1:dict(draft)};writes=[];errors=[];external=[]
    def detail(row):
        return {**row,'state':'conflict' if row['state']=='pending' and row['base_version']!=draft['version'] else row['state'],'current':dict(draft)}
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def handle(route):
        nonlocal actor,damage,decision_damage,swap
        req=route.request;endpoint=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not endpoint.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if endpoint=='/api/editor/me':reply({'uid':actor,'role':'admin','permissions':['read','write','publish','category','media_read','media_write']});return
        if endpoint==path:reply(draft);return
        if endpoint==path+'/workflow':reply({'publication_id':uid,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]});return
        if endpoint=='/api/editor/categories':reply({'items':[]});return
        if endpoint=='/api/editor/media':reply({'items':[],'next_before':None});return
        if endpoint.startswith(proposals):assert req.headers.get('x-logos-research-actor')==owner
        if endpoint==proposals:
            if req.method=='GET':reply({'items':[detail(r) for r in rows.values()],'before':None});return
            b=req.post_data_json;writes.append((endpoint,b))
            if b['uid'] not in rows:
                base=revs[b['base_version']];assert b['base_hash']==hashed(base['title'],base['content'])
                row={'id':b['uid'],'publication_id':uid,'base_version':b['base_version'],'base_hash':b['base_hash'],'proposed_hash':hashed(b['title'],b['content']),'title':b['title'],'origin':'manual','state':'pending','accepted_version':None,'decision_uid':None,'created_at':public_smoke.STAMP,'base':{k:base[k] for k in ('version','title','content')},'proposed':{k:b[k] for k in ('title','content')}}
                rows[b['uid']]=row
                if damage:damage=False;reply({});return
            else:assert writes[0]==writes[1]
            reply(detail(rows[b['uid']]));return
        if endpoint.startswith(proposals+'/'):
            row=rows[endpoint.split('/')[6]]
            if req.method=='GET':reply(detail(row));return
            b=req.post_data_json;writes.append((endpoint,b))
            if row['state']=='accepted':
                assert row['decision_uid']==b['uid'];reply(detail(row));return
            if b['expected_version']!=draft['version'] or b['expected_state_version']!=draft['state_version'] or (b['action']=='accept' and row['base_version']!=draft['version']):
                reply({'code':'draft_version_conflict','current_version':draft['version']},409);return
            if b['action']=='accept':
                draft.update(**row['proposed'],version=draft['version']+1);revs[draft['version']]=dict(draft)
                row.update(state='accepted',accepted_version=draft['version'],decision_uid=b['uid'])
                if decision_damage:decision_damage=False;reply({});return
                if swap:actor=other;swap=False
            else:row.update(state='rejected',decision_uid=b['uid'])
            reply(detail(row));return
        reply({},404)
    ctx.route('**/*',handle);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+'/editor/drafts/'+uid);panel=p.locator('.change-proposals');expect(panel).to_be_visible();panel.get_by_role('button',name='Предложения редакций').click();panel.get_by_role('button',name='Новое предложение').click()
        def fill(html):
            panel.get_by_role('button',name='HTML-исходник',exact=True).click();field=panel.locator('#proposal-editor-body-source');expect(field).to_be_visible();field.fill(html);panel.get_by_role('button',name='HTML-исходник',exact=True).click()
        private='<p>Прежнее предложение, не перезаписывать статью</p>';fill(private);panel.get_by_role('button',name='Сохранить предложение').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить действие')).to_be_visible();panel.get_by_role('button',name='Проверить и повторить действие').click()
        expect(panel.get_by_text('Предложение сохранено. Состояние: Ожидает решения.',exact=True)).to_be_visible()
        assert draft['version']==1
        manual='<p>Ручная редакция, не терять</p>';draft.update(content=manual,version=2);revs[2]=dict(draft)
        panel.get_by_role('button',name='Применить к черновику').click();expect(panel.get_by_text('Статья изменилась. Старое предложение сохранено.',exact=True)).to_be_visible()
        expect(panel.get_by_text('Статья изменилась после исходной редакции.',exact=False)).to_be_visible()
        expect(panel.get_by_role('button',name='Применить к черновику')).to_have_count(0)
        expect(panel.get_by_text('Ручная редакция, не терять',exact=True)).to_be_visible();expect(panel.get_by_text('Прежнее предложение, не перезаписывать статью',exact=True)).to_be_visible()
        expect(panel.get_by_text('изменённый диапазон',exact=False)).to_have_count(2)
        assert draft['version']==2
        panel.get_by_role('button',name='Создать согласованное предложение').click();expect(panel.locator('#proposal-editor-body')).to_contain_text('Ручная редакция, не терять')
        merged=manual+'<p>Согласованное дополнение</p>';fill(merged);panel.get_by_role('button',name='Сохранить предложение').click();expect(panel.get_by_text('Предложение сохранено. Состояние: Ожидает решения.',exact=True)).to_be_visible()
        assert draft['version']==2
        if width==360:
            draft.update(state_version=1,status='published',published_version=2)
            panel.get_by_role('button',name='Применить к черновику').click();expect(panel.get_by_text('Статья изменилась. Старое предложение сохранено.',exact=True)).to_be_visible();expect(panel.get_by_text('Состояние статьи: На сайте · версия состояния 1')).to_be_visible();assert draft['version']==2
        panel.get_by_role('button',name='Применить к черновику').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить действие')).to_be_visible();panel.get_by_role('button',name='Проверить и повторить действие').click();expect(panel.get_by_text('Предложение принято в черновик.',exact=True)).to_be_visible();assert writes[-1]==writes[-2]
        if width==1280:expect(panel).not_to_be_visible()
        else:
            expect(panel.get_by_text('Предложение принято в черновик.',exact=True)).to_be_visible();assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1');panel.get_by_role('button',name='Вернуться к статье').click()
        assert draft['version']==3 and draft['content']==merged and len(rows)==2
        assert not errors and not external,(errors,external)
        print(f'M10 HTTPS Chromium {width}: immutable comparison, stale refusal, retained manual branch, explicit reconciliation, actor and exact retry PASS')
    finally:ctx.close()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-proposals-') as work:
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
