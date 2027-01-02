"""M09 built editor: exact selected note fragment and frozen actor under synthetic delayed ACK."""
import argparse,importlib.util,ssl,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4
from hashlib import sha256
from playwright.sync_api import sync_playwright,expect
spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'));public_smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(public_smoke)
def check(browser,origin,width):
    owner,other,note,uid=(str(uuid4()) for _ in range(4));actor=owner
    draft={'publication_id':uid,'version':1,'state_version':0,'published_version':None,'status':'draft','category_id':None,'metadata':None,'title':'Статья fixture','content':'<p>А</p><p>Б</p>'}
    fragment='Выделенный 🧪 & <точный> фрагмент';source='Закрытая часть\n'+fragment+'\nНе переносить';path='/api/editor/drafts/'+uid;writes=[];receipt=None;errors=[];external=[]
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def handle(route):
        nonlocal actor,receipt
        req=route.request;endpoint=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not endpoint.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if endpoint=='/api/editor/me':reply({'uid':actor,'role':'admin','permissions':['read','write','publish','category','media_read','media_write']});return
        if endpoint==path:reply(draft);return
        if endpoint==path+'/workflow':reply({'publication_id':uid,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]});return
        if endpoint=='/api/editor/categories':reply({'items':[]});return
        if endpoint=='/api/editor/media':reply({'items':[],'next_before':None});return
        if endpoint.startswith(path+'/note-transfer') or endpoint=='/api/editor/notes':assert req.headers.get('x-logos-research-actor')==owner
        if endpoint=='/api/editor/notes':reply({'items':[{'id':note,'title':'Заметка fixture','version':2}],'before':None});return
        if endpoint==path+'/note-transfer/source':
            assert req.url.endswith('version=1');reply({'note_id':note,'version':1,'text':source,'title':'Заметка fixture'});return
        if endpoint==path+'/note-transfer':
            b=req.post_data_json;writes.append(b)
            if receipt is None:
                if b['expected_state_version']!=draft['state_version']:
                    reply({'code':'draft_state_conflict','current_version':draft['version'],'current_state_version':draft['state_version'],'status':draft['status']},409);return
                assert b['note_id']==note and b['note_version']==1 and b['expected_version']==1 and b['fragment_sha256']==sha256(fragment.encode()).hexdigest()
                assert source[b['start_offset']:b['end_offset']]==fragment
                assert b['insert_offset']==len(draft['content'])
                receipt={'id':b['uid'],'publication_id':uid,'base_version':1,'base_state_version':b['expected_state_version'],'new_version':2,**{k:b[k] for k in ('note_id','note_version','start_offset','end_offset','insert_offset','fragment_sha256')}}
                draft.update(version=2,content=draft['content']+'<p>Выделенный 🧪 &amp; &lt;точный&gt; фрагмент</p>')
                if width==390:draft.update(state_version=1,status='archived');reply({});return
                if width==1280:actor=other
            else:assert writes[0]==b
            reply({'receipt':receipt,'current_version':2,'current_state_version':draft['state_version'],'current_status':draft['status'],'draft':draft if draft['state_version']==receipt['base_state_version'] else None});return
        reply({},404)
    ctx.route('**/*',handle);p=ctx.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.on('dialog',lambda d:d.accept())
    try:
        p.goto(origin+'/editor/drafts/'+uid);panel=p.locator('.note-transfer');expect(panel).to_be_visible();panel.get_by_text('Перенести фрагмент из заметки',exact=True).click()
        panel.get_by_label('Заметка для переноса').select_option(note);panel.get_by_label('Редакция заметки для переноса').fill('1');panel.get_by_role('button',name='Показать текст заметки').click()
        field=panel.get_by_label('Текст заметки для переноса');expect(field).to_have_value(source)
        field.evaluate("(el,fragment)=>{const a=el.value.indexOf(fragment);el.setSelectionRange(a,a+fragment.length);el.dispatchEvent(new Event('select'))}",fragment)
        expect(panel.get_by_label('Предпросмотр фрагмента')).to_have_value(fragment)
        if width==1280:
            boxes=p.evaluate("()=>({panel:document.querySelector('.note-transfer').getBoundingClientRect().x,editor:document.querySelector('#editor-body').getBoundingClientRect().x})")
            assert boxes['panel']>boxes['editor'],boxes
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if width==360:
            panel.get_by_text('Перенести фрагмент из заметки',exact=True).click()
            p.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{if(!window.failedMe&&String(args[0])==='/api/editor/me'){window.failedMe=true;return new Response('{}',{status:503,headers:{'Content-Type':'application/json'}})}return f(...args)}}""")
            panel.get_by_text('Перенести фрагмент из заметки',exact=True).click();expect(panel.get_by_role('alert')).to_contain_text('Закрытые заметки не показаны');expect(panel.get_by_label('Текст заметки для переноса')).to_have_count(0);expect(panel.get_by_text('Заметка fixture',exact=False)).to_have_count(0)
            panel.get_by_role('button',name='Проверить доступ').click()
            panel.get_by_label('Заметка для переноса').select_option(note);panel.get_by_label('Редакция заметки для переноса').fill('1');panel.get_by_role('button',name='Показать текст заметки').click();field=panel.get_by_label('Текст заметки для переноса');expect(field).to_have_value(source)
            field.evaluate("(el,fragment)=>{const a=el.value.indexOf(fragment);el.setSelectionRange(a,a+fragment.length);el.dispatchEvent(new Event('select'))}",fragment);expect(panel.get_by_label('Предпросмотр фрагмента')).to_have_value(fragment)
            draft.update(state_version=1,status='published',published_version=1)
        second=None
        if width==1280:
            second=ctx.new_page();second.goto(origin+'/editor/drafts/'+uid);other_panel=second.locator('.note-transfer');expect(other_panel).to_be_visible();other_panel.get_by_text('Перенести фрагмент из заметки',exact=True).click();other_panel.get_by_label('Заметка для переноса').select_option(note);other_panel.get_by_label('Редакция заметки для переноса').fill('1');other_panel.get_by_role('button',name='Показать текст заметки').click();expect(other_panel.get_by_label('Текст заметки для переноса')).to_have_value(source)
            other_panel.get_by_text('Перенести фрагмент из заметки',exact=True).click();expect(other_panel.get_by_label('Текст заметки для переноса')).to_have_count(0)
            second.evaluate("""()=>{const f=window.fetch;window.fetch=async(...args)=>{const r=await f(...args);if(!window.meStarted&&String(args[0])==='/api/editor/me'){window.meStarted=true;await new Promise(resolve=>window.releaseMe=resolve)}return r}}""")
        panel.get_by_role('button',name='Перенести выделенный текст').click()
        if width==390:
            expect(panel.get_by_role('button',name='Проверить и повторить перенос')).to_be_visible();expect(panel.get_by_label('Предпросмотр фрагмента')).to_have_value(fragment);panel.get_by_role('button',name='Проверить и повторить перенос').click()
            expect(panel.get_by_text('Перенос сохранён в истории; редакция или состояние публикации изменились.',exact=True)).to_be_visible();assert len(writes)==2 and writes[0]==writes[1]
        elif width==1280:
            expect(panel).not_to_be_visible();other_panel.get_by_text('Перенести фрагмент из заметки',exact=True).click();second.wait_for_function('window.meStarted===true');expect(other_panel.get_by_label('Текст заметки для переноса')).to_have_count(0);expect(other_panel.get_by_text('Заметка fixture',exact=False)).to_have_count(0);second.evaluate('window.releaseMe()');expect(other_panel).not_to_be_visible();second.close()
        else:
            expect(panel.get_by_text('Черновик или состояние публикации изменились.',exact=False)).to_be_visible();expect(panel.get_by_label('Предпросмотр фрагмента')).to_have_value(fragment);assert draft['version']==1
            p.get_by_role('button',name='Посмотреть версию сервера').click();expect(p.get_by_text('Состояние: На сайте · версия состояния 1')).to_be_visible();p.get_by_role('button',name='Принять версию сервера').click()
            panel.get_by_role('button',name='Перенести выделенный текст').click();expect(panel.get_by_text('Фрагмент сохранён в новой версии черновика.',exact=True)).to_be_visible();assert len(writes)==2
        assert draft['version']==2 and 'Закрытая часть' not in draft['content'] and 'Не переносить' not in draft['content']
        assert not errors and not external,(errors,external)
        print(f'M09 HTTPS Chromium {width}: exact fragment, distinct actor, retry without duplication, compact presentation PASS')
    finally:ctx.close()
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-note-transfer-') as work:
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
