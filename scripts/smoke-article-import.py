"""Real built direct-import UI, synthetic same-origin HTTPS fixture only."""
import argparse, base64, hashlib, importlib.util, json, re, ssl, struct, subprocess, zlib
from copy import deepcopy
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect, sync_playwright

spec=importlib.util.spec_from_file_location('catalog',Path(__file__).with_name('smoke-editor-catalog.py'))
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
F=fixture.public_smoke;ENTRY=fixture.ENTRY;UID=fixture.UID;ROOT=fixture.ROOT;OTHER=fixture.OTHER;PERMISSIONS=fixture.PERMISSIONS
API='/api/editor/article-imports'

# Two genuine tiny PNG files; no external asset source.
def png(rgb):
    def chunk(tag,body):return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',1,1,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0'+bytes(rgb)))+chunk(b'IEND',b'')
FILES=[{'name':'one.png','mimeType':'image/png','buffer':png((10,20,30))},{'name':'two.png','mimeType':'image/png','buffer':png((40,50,60))}]
HTML='<h2 id="chapter">Стендовая глава</h2><p id="ref">Текст <strong>точно</strong><sup><a href="#note">1</a></sup>.</p><figure><img src="media/one.png" alt="Первая"><figcaption>Первая подпись <a href="https://example.test/source" data-logos-citation="true">Источник</a></figcaption></figure><figure><img data-logos-import-image="two.png" alt="Вторая"><figcaption>Вторая подпись</figcaption></figure><table data-logos-block="table"><thead><tr><th>Название</th></tr></thead><tbody><tr><td>Ячейка</td></tr></tbody></table><ol><li id="note">Сноска <a href="#ref">↩</a> <a href="https://docs.google.com/document/d/fixture" data-logos-citation="true">Частный источник</a></li></ol>'

def check(browser,origin,width,shots):
    ctx=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    errors=[];external=[];calls=[];drafts={};sessions={};cancelled=set();actors={'uid':UID,'role':'admin','permissions':PERMISSIONS};fault={'start':False,'upload':False,'complete':False,'reject':False,'expired':False,'uncommitted':False,'cancel_failed':False,'cancel_lost':False,'switch_me':0};mismatches=[];
    def receipt(session):
        data={'uid':session['manifest']['uid'],'status':'completed' if session['completed'] else 'uploading','images':deepcopy(session['images'])}
        if session['completed']:data.update(publication_id=data['uid'],version=1)
        return data
    def reply(route,data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.resource_type);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        if path=='/api/editor/me':
            snapshot=deepcopy(actors)
            if fault['switch_me']:
                fault['switch_me']-=1
                if not fault['switch_me']:actors['uid']=OTHER
            reply(route,snapshot);return
        if path=='/api/editor/session/password' and req.method=='POST':
            login=req.post_data_json.get('login')
            if login=='account-a':actors['uid']=UID
            if login=='account-b':actors['uid']=OTHER
            route.fulfill(status=204,body='');return
        if path==API or path.startswith(API+'/'):
            actor=req.headers.get('x-logos-import-actor');assert actor in (UID,OTHER), (path,actor)
            if actor!=actors['uid']:
                mismatches.append((req.method,path,actor));reply(route,{'code':'import_actor_mismatch'},409);return
        if path=='/api/editor/categories':reply(route,{'items':fixture.CATEGORIES});return
        if path=='/api/editor/materials':
            query=parse_qs(urlsplit(req.url).query);direct=query.get('scope')==['direct'];category=query.get('category_id',[None])[0];reply(route,{'items':[{'publication_id':d['publication_id'],'title':d['title'],'version':1,'updated_at':F.STAMP,'status':'draft',**({'category_id':d['category_id']} if direct else {})} for d in drafts.values() if not direct or d['category_id']==category],'next_before':None});return
        if path=='/api/editor/settings/entry':reply(route,{'enabled':False,'path':ENTRY,'version':None});return
        if path==API+'/current' and req.method=='GET':
            if actors['role']!='admin':reply(route,{'detail':'denied'},403);return
            own=next((v for v in sessions.values() if v['owner']==actors['uid'] and not v['completed']),None)
            if own:
                current=receipt(own);current['fingerprint']=hashlib.sha256(json.dumps(own['manifest'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest();current['expires_at']='2027-01-02T18:00:00+00:00';reply(route,current)
            else:route.fulfill(status=200,body='null',content_type='application/json',headers={'Cache-Control':'no-store'})
            return
        if path==API and req.method=='POST':
            value=req.post_data_json;uid=value['uid'];calls.append(('start',uid,deepcopy(value)))
            if fault['uncommitted']:fault['uncommitted']=False;route.abort();return
            if (actors['uid'],uid) in cancelled:reply(route,{'code':'import_cancelled'},409);return
            if uid in drafts and uid not in sessions:reply(route,{'code':'import_conflict'},409);return
            if fault['reject']:reply(route,{'code':'import_invalid','detail':'fixture'},422);return
            if actors['role']!='admin':reply(route,{'detail':'denied'},403);return
            if uid in sessions:
                if value!=sessions[uid]['manifest']:reply(route,{'code':'import_conflict'},409);return
                reply(route,receipt(sessions[uid]));return
            assert value['category_id']==ROOT
            if value['images']:
                assert value['images']==[{'key':f'image-{i:02d}','name':f['name'],'mime_type':'image/png','size_bytes':len(f['buffer']),'sha256':hashlib.sha256(f['buffer']).hexdigest()} for i,f in enumerate(FILES,1)]
                assert all(f'/api/editor/import-media/image-{i:02d}' in value['content'] for i in (1,2)) and '<figcaption>Первая подпись' in value['content'] and 'data-logos-citation="true"' in value['content'] and '#note' in value['content']
            else:assert '<p>Только текст</p>' in value['content'] and '<img' not in value['content']
            state={'manifest':value,'owner':actors['uid'],'images':[{'key':i['key'],'status':'pending'} for i in value['images']],'completed':False};sessions[uid]=state
            if fault['start']:fault['start']=False;route.abort();return
            reply(route,receipt(state),201);return
        if path.startswith(API+'/'):
            bits=path.split('/');uid=bits[4];session=sessions.get(uid);calls.append((req.method,path))
            if path.endswith('/cancel') and req.method=='POST':
                if fault['cancel_failed']:fault['cancel_failed']=False;reply(route,{'detail':'unavailable'},503);return
                result={'uid':uid,'status':'cancelled'}
                if uid in drafts and drafts[uid].get('_owner')==actors['uid']:result.update(status='draft_exists',publication_id=uid)
                else:
                    cancelled.add((actors['uid'],uid))
                    if session and session['owner']==actors['uid'] and not session['completed']:del sessions[uid]
                if fault['cancel_lost']:fault['cancel_lost']=False;route.abort();return
                reply(route,result);return
            if not session or actors['uid']!=session['owner']:reply(route,{'code':'import_not_found','detail':'fixture'},404);return
            if fault['expired']:fault['expired']=False;reply(route,{'detail':'expired'},401);return
            if req.method=='GET':reply(route,receipt(session));return
            if req.method=='DELETE':assert not session['completed'];del sessions[uid];route.fulfill(status=204,body='');return
            if req.method=='PUT' and '/images/' in path:
                key=bits[-1];idx=next(i for i,row in enumerate(session['images']) if row['key']==key);row=session['images'][idx];assert row['status']=='pending';assert hashlib.sha256(req.post_data_buffer).hexdigest()==session['manifest']['images'][idx]['sha256'];row.update(status='uploaded',normalized_sha256='a'*64,normalized_bytes=len(req.post_data_buffer))
                if fault['upload']:fault['upload']=False;route.abort();return
                reply(route,receipt(session));return
            if path.endswith('/complete') and req.method=='POST':
                assert not session['completed'] and all(i['status']=='uploaded' for i in session['images']);session['completed']=True;content=session['manifest']['content']
                for i,row in enumerate(session['images'],1):
                    asset=f'00000000-0000-4000-8000-{i+1000:012d}';row['asset_id']=asset;content=content.replace(f'src="/api/editor/import-media/{row["key"]}"',f'data-logos-editor-image="{asset}"')
                drafts[uid]={'publication_id':uid,'title':session['manifest']['title'],'content':content,'version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None,'_owner':actors['uid']}
                if fault['complete']:fault['complete']=False;route.abort();return
                reply(route,receipt(session));return
            raise AssertionError('unexpected import operation')
        if path.startswith('/api/editor/drafts/'):
            uid=path.split('/')[4];draft=drafts.get(uid)
            if path.endswith('/workflow'):reply(route,{'publication_id':uid,'draft_version':1,'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]});return
            if req.method=='GET' and draft:reply(route,draft);return
        if path.startswith('/api/editor/media/') and path.endswith('/preview'):route.fulfill(status=200,content_type='image/png',body=FILES[0]['buffer']);return
        if path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply(route,{'items':[],'next_before':None,'next':None});return
        reply(route,{'detail':'fixture unavailable'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda dialog:dialog.accept())
    def open_form():
        page.get_by_role('button',name='Импорт материала',exact=True).click();panel=page.get_by_role('dialog',name='Импорт материала');expect(panel).to_be_visible();return panel
    def fill(panel,title='Импорт статьи'):
        panel.get_by_label('Название статьи').fill(title);panel.get_by_label('Рубрика').select_option(ROOT)
        panel.get_by_label('Выбрать HTML или текстовый файл').set_input_files({'name':'article.html','mimeType':'text/html','buffer':HTML.encode()})
        expect(panel.get_by_label('HTML статьи')).to_have_value(HTML)
        panel.get_by_label('Выбрать все изображения').set_input_files(FILES)
        expect(panel.get_by_text('Файл выбран',exact=True)).to_have_count(2)
        expect(panel.get_by_text('В статье 1 ссылок Google Docs/Drive.',exact=False)).to_be_visible()
    try:
        page.goto(origin+ENTRY);expect(page.get_by_role('button',name='Новая статья')).to_be_visible();panel=open_form();expect(panel.get_by_label('Название статьи')).to_be_focused();fill(panel)
        save=panel.get_by_role('button',name='Создать черновик');expect(save).to_be_enabled()
        panel.get_by_label('Рубрика').evaluate("e=>{e.value='';e.dispatchEvent(new Event('change',{bubbles:true}))}");expect(save).to_be_disabled();expect(panel.get_by_text('Выберите существующую рубрику',exact=False)).to_be_visible();assert not calls;panel.get_by_label('Рубрика').select_option(ROOT);expect(save).to_be_enabled()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1') and panel.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/f'import-{width}.png'))
        # Missing, duplicate, external image and syntactically ambiguous source never transmit.
        panel.get_by_label('Выбрать все изображения').set_input_files(FILES[:1]);expect(panel.get_by_text('Не выбран файл: two.png')).to_be_visible();expect(save).to_be_disabled()
        panel.get_by_label('Выбрать все изображения').set_input_files([FILES[0],FILES[0]]);expect(panel.get_by_text('Два выбранных файла имеют одно имя: one.png')).to_be_visible();expect(save).to_be_disabled()
        panel.get_by_label('Выбрать все изображения').set_input_files(FILES)
        panel.get_by_label('HTML статьи').fill('<img src="https://external.test/a.png" alt="">');expect(panel.get_by_text('Каждому изображению требуется',exact=False)).to_be_visible();expect(save).to_be_disabled()
        panel.get_by_label('HTML статьи').fill('<img src="one.png" src="two.png" alt="">');expect(panel.get_by_text('Повторяющийся атрибут HTML: src')).to_be_visible();expect(save).to_be_disabled();assert not calls
        panel.get_by_label('HTML статьи').fill(HTML);expect(save).to_be_enabled()
        # A committed but lost start, upload and complete response; each is
        # recovered from owner status without new UID or duplicate upload/save.
        fault.update(start=True,upload=True,complete=True);save.click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();uid=next(iter(sessions));retry=panel.get_by_role('button',name='Проверить и продолжить');expect(retry).to_be_enabled()
        retry.click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();assert sessions[uid]['images'][0]['status']=='uploaded';expect(retry).to_be_enabled()
        retry.click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();assert sessions[uid]['completed'];expect(retry).to_be_enabled()
        retry.click();expect(page).to_have_url(origin+ENTRY+'/drafts/'+uid);expect(page.locator('#editor-title')).to_have_value('Импорт статьи');expect(page.locator('#editor-body')).to_be_visible();expect(page.locator('#editor-body img[data-logos-editor-image]')).to_have_count(2)
        assert len(drafts)==len(sessions)==1 and sum(c[0]=='start' for c in calls)==1 and sum(c[0]=='PUT' for c in calls)==2 and sum(c[0]=='POST' and str(c[1]).endswith('/complete') for c in calls)==1
        assert not page.evaluate("actor=>sessionStorage.getItem('logos.article-import.pending.v1.'+actor)",UID)
        assert not external and not errors,(external,errors)
        print(f'PASS direct import {width}: visible file inputs, local matching, missing/duplicate/unsafe HTML rejected, start/upload/complete lost acknowledgments recovered by same UID, one private v1, former editor intact')
        # Roles do not inherit import from ordinary write/create privileges.
        actors['role']='editor';page.goto(origin+ENTRY);expect(page.get_by_role('button',name='Новая статья')).to_be_visible();expect(page.get_by_role('button',name='Импорт материала')).to_have_count(0)
        print(f'PASS direct import ACL {width}: ordinary editor cannot start bulk import')
        if width==1280:
            actors['role']='admin';page.reload();panel=open_form();fill(panel,'Статья без иллюстраций')
            panel.get_by_role('button',name='Очистить изображения').click();expect(panel.get_by_text('0 выбрано.',exact=False)).to_be_visible()
            panel.get_by_role('radio',name='Обычный текст').check();panel.get_by_label('Текст статьи').fill('Только текст');expect(panel.get_by_role('button',name='Создать черновик')).to_be_enabled()
            before=sum(c[0]=='PUT' for c in calls);panel.get_by_role('button',name='Создать черновик').click();expect(page).to_have_url(re.compile(re.escape(origin+ENTRY+'/drafts/')+r'[0-9a-f-]{36}$'));text_uid=next(k for k in sessions if k!=uid)
            expect(page).to_have_url(origin+ENTRY+'/drafts/'+text_uid);assert len(drafts)==2 and sum(c[0]=='PUT' for c in calls)==before and sessions[text_uid]['manifest']['images']==[]
            print('PASS text-only direct import: clear files, escaped text, zero uploads, private draft')
        if width==390:
            actors['role']='admin';page.reload();panel=open_form();fill(panel,'Повтор после перезагрузки')
            fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();uid2=next(k for k in sessions if k!=uid)
            saved_pointer=page.evaluate("actor=>JSON.parse(sessionStorage.getItem('logos.article-import.pending.v1.'+actor))",UID)
            assert set(saved_pointer)=={'owner','uid','fingerprint'} and saved_pointer['uid']==uid2
            page.reload();panel=open_form();expect(panel.get_by_text('Есть незавершённый импорт.',exact=False)).to_be_visible()
            fill(panel,'Другой заголовок');before=len(calls);panel.get_by_role('button',name='Проверить и продолжить').click();expect(panel.get_by_text('Выбранные данные отличаются',exact=False)).to_be_visible();assert len(calls)==before
            fill(panel,'Повтор после перезагрузки');expect(panel.get_by_role('button',name='Проверить и продолжить')).to_be_enabled();panel.get_by_role('button',name='Проверить и продолжить').click();expect(page).to_have_url(origin+ENTRY+'/drafts/'+uid2);assert len(drafts)==2
            # Definite invalid request terminally retires its UUID before editing.
            page.goto(origin+ENTRY);panel=open_form();fill(panel,'Исправляемый импорт');fault['reject']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Сервер отклонил данные.',exact=False)).to_be_visible();expect(panel.get_by_label('Название статьи')).to_be_enabled();rejected_uid=[c[1] for c in calls if c[0]=='start'][-1];fault['reject']=False
            panel.get_by_label('Название статьи').fill('Исправленный импорт');fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();new_uid=[c[1] for c in calls if c[0]=='start'][-1];assert new_uid!=rejected_uid and (UID,rejected_uid) in cancelled
            # Explicit cancel discards server staging, not any completed draft.
            panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_text('Импорт отменён.',exact=False)).to_be_visible();assert new_uid not in sessions and len(drafts)==2
            # Lost PRE-dispatch start, status404, replay422, cancellation503 and lost ACK.
            fill(panel,'Потерянный старт');fault['uncommitted']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();missing_uid=[c[1] for c in calls if c[0]=='start'][-1];assert missing_uid not in sessions
            fault['reject']=True;panel.get_by_role('button',name='Проверить и продолжить').click();expect(panel.get_by_text('Сервер отклонил данные.',exact=False)).to_be_visible();expect(panel.get_by_label('Название статьи')).to_be_disabled();fault['reject']=False
            fault['cancel_failed']=True;panel.get_by_role('button',name='Исправить данные').click();expect(panel.get_by_text('Не удалось подтвердить отмену.',exact=False)).to_be_visible();expect(panel.get_by_label('Название статьи')).to_be_disabled();assert (UID,missing_uid) not in cancelled
            fault['cancel_lost']=True;panel.get_by_role('button',name='Исправить данные').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();expect(panel.get_by_label('Название статьи')).to_be_disabled();assert (UID,missing_uid) in cancelled
            panel.get_by_role('button',name='Исправить данные').click();expect(panel.get_by_label('Название статьи')).to_be_enabled();expect(panel.get_by_label('Название статьи')).to_have_value('Потерянный старт');expect(panel.get_by_label('HTML статьи')).to_have_value(HTML);assert not page.evaluate("actor=>sessionStorage.getItem('logos.article-import.pending.v1.'+actor)",UID)
            panel.get_by_label('Название статьи').fill('Новая попытка после отмены');fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();new_id=[c[1] for c in calls if c[0]=='start'][-1];assert new_id!=missing_uid
            # New independent tab (no sessionStorage): discover and compare exact manifest.
            second=ctx.new_page();second.goto(origin+ENTRY);second.get_by_role('button',name='Импорт материала').click();new_panel=second.get_by_role('dialog',name='Импорт материала');expect(new_panel.get_by_text('Есть незавершённый импорт.',exact=False)).to_be_visible();assert second.evaluate("actor=>JSON.parse(sessionStorage.getItem('logos.article-import.pending.v1.'+actor)).uid",UID)==new_id
            fill(new_panel,'Неверный материал');before=len(calls);new_panel.get_by_role('button',name='Проверить и продолжить').click();expect(new_panel.get_by_text('Выбранные данные отличаются',exact=False)).to_be_visible();assert len(calls)==before
            fill(new_panel,'Новая попытка после отмены');fault['complete']=True;new_panel.get_by_role('button',name='Проверить и продолжить').click();expect(new_panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();assert sessions[new_id]['completed'];del sessions[new_id] # receipt TTL expires, actual draft remains
            second.on('dialog',lambda dialog:dialog.accept());new_panel.get_by_role('button',name='Отменить импорт').click();expect(new_panel.get_by_role('button',name='Открыть черновик')).to_be_enabled();new_panel.get_by_role('button',name='Открыть черновик').click();expect(second).to_have_url(origin+ENTRY+'/drafts/'+new_id);assert len(drafts)==3;second.close()
            # Original stale tab cancels: server points to already committed draft instead of duplication.
            panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_role('button',name='Открыть черновик')).to_be_enabled();panel.get_by_role('button',name='Открыть черновик').click();expect(page).to_have_url(origin+ENTRY+'/drafts/'+new_id);page.goto(origin+ENTRY);panel=open_form()
            # TTL without a publication must also permit explicit safe cancellation.
            fill(panel,'Просроченная загрузка');fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();ttl_uid=[c[1] for c in calls if c[0]=='start'][-1];del sessions[ttl_uid];panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_text('Импорт отменён.',exact=False)).to_be_visible();assert (UID,ttl_uid) in cancelled
            print('PASS R01: lost uncommitted+404+422, cancel503/lost ACK, terminal retirement, new-tab exact discovery, receipt TTL committed safe open and uncommitted cancel')
            fill(panel,'Истечение сеанса');fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();old_session=next(k for k,v in sessions.items() if not v['completed']);fault['expired']=True;panel.get_by_role('button',name='Проверить и продолжить').click();expect(page.locator('#editor-login')).to_be_visible();actors['uid']=OTHER;page.locator('#editor-login').fill('fixture');page.locator('#editor-password').fill('fixture');page.get_by_role('button',name='Войти',exact=True).click();panel=open_form();expect(panel.get_by_label('Название статьи')).to_have_value('');expect(panel.get_by_label('HTML статьи')).to_have_value('');expect(panel.get_by_role('button',name='Создать черновик')).to_be_disabled();assert old_session in sessions and len(drafts)==3
            print('PASS direct import recovery: reload/reselect exact fingerprint, mismatch no requests, 422 correction after terminal cancellation, explicit discard, 401 and different-account isolation')
            # R02: the first tab must never use a second tab's current actor.
            panel.get_by_role('button',name='Закрыть').click();other=ctx.new_page();other.goto(origin+ENTRY)
            def switch(login):
                assert other.evaluate("async login=>(await fetch('/api/editor/session/password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({login,password:'fixture'})})).status",login)==204
            def owner_form():
                switch('account-a');page.goto(origin+ENTRY);return open_form()
            def assert_retired(panel):
                expect(panel).not_to_be_visible();expect(page.get_by_text('Не удалось подтвердить исходную учётную запись.',exact=False)).to_be_visible();expect(page.get_by_role('button',name='Импорт материала')).to_be_visible()
            # Recover and cancel earlier A import legitimately before new scenarios.
            panel=owner_form();expect(panel.get_by_text('Есть незавершённый импорт.',exact=False)).to_be_visible();panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_text('Импорт отменён.',exact=False)).to_be_visible()
            fill(panel,'Данные первого аккаунта');switch('account-b');before=len(calls);panel.get_by_role('button',name='Создать черновик').click();assert_retired(panel);assert len(calls)==before
            # Race after immediate /me: server rejects expected A with current B.
            for operation,checks,expected_upload_count in [('start',2,0),('upload',3,0),('complete',5,2)]:
                panel=owner_form();fill(panel,'Гонка '+operation);fault['switch_me']=checks;before=len(mismatches);before_drafts=len(drafts);panel.get_by_role('button',name='Создать черновик').click();assert_retired(panel);assert len(mismatches)==before+1 and mismatches[-1][2]==UID and len(drafts)==before_drafts
                akey=page.evaluate("actor=>JSON.parse(sessionStorage.getItem('logos.article-import.pending.v1.'+actor))",UID)['uid']
                if operation=='start':assert akey not in sessions and mismatches[-1][1]==API
                else:assert sessions[akey]['owner']==UID and sum(x['status']=='uploaded' for x in sessions[akey]['images'])==expected_upload_count and not sessions[akey]['completed']
                bpanel=open_form();expect(bpanel.get_by_label('Название статьи')).to_have_value('');expect(bpanel.get_by_label('HTML статьи')).to_have_value('');expect(bpanel.get_by_text('Есть незавершённый импорт.',exact=False)).to_have_count(0);assert page.evaluate("actor=>sessionStorage.getItem('logos.article-import.pending.v1.'+actor)",UID)
                bpanel.get_by_role('button',name='Закрыть').click();panel=owner_form();expect(panel.get_by_text('Есть незавершённый импорт.',exact=False)).to_be_visible();panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_text('Импорт отменён.',exact=False)).to_be_visible();assert (UID,akey) in cancelled and (OTHER,akey) not in cancelled
                panel.get_by_role('button',name='Закрыть').click()
            panel=owner_form();fill(panel,'Гонка отмены');fault['start']=True;panel.get_by_role('button',name='Создать черновик').click();expect(panel.get_by_text('Связь прервалась.',exact=False)).to_be_visible();akey=[c[1] for c in calls if c[0]=='start'][-1];fault['switch_me']=1;before=len(mismatches);panel.get_by_role('button',name='Отменить импорт').click();assert_retired(panel);assert len(mismatches)==before+1 and mismatches[-1][1].endswith('/cancel') and akey in sessions and (OTHER,akey) not in cancelled
            panel=owner_form();expect(panel.get_by_text('Есть незавершённый импорт.',exact=False)).to_be_visible();panel.get_by_role('button',name='Отменить импорт').click();expect(panel.get_by_text('Импорт отменён.',exact=False)).to_be_visible();assert (UID,akey) in cancelled
            other.close();print('PASS R02: adjacent-tab login, after-/me start/upload/complete/cancel races, frozen expected identity, no foreign stage/draft/tombstone, original owner recovery')


    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);args=parser.parse_args();origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-import-ui-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),F.make_handler(args.dist.resolve(strict=True),origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (320,390,1280):check(browser,origin,width,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();thread.join()
if __name__=='__main__':main()
