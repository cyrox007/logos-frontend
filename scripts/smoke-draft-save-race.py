"""Actual built editor, deterministic synthetic transport failures, R02/R03.

The fixture is loopback-only, with fake draft/cover IDs; real persistence,
ACL and publication snapshots are covered in the backend's PostgreSQL stand.
"""
import argparse
import base64
import importlib.util
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit
from http.server import ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright
from editor_test_html import fill_html, expect_html

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
public_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_smoke)
UID = public_smoke.UID
OLD = '00000000-0000-4000-8000-000000000011'
NEW = '00000000-0000-4000-8000-000000000012'
COMPETING = '00000000-0000-4000-8000-000000000013'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGNkYPjPQApgIkn1qIZRDUNKAwA+MAEfWiW9ygAAAABJRU5ErkJggg==')
DRAFT = '/api/editor/drafts/' + UID


def check(origin, browser, width):
    draft = {'publication_id': UID, 'version': 4, 'state_version': 1,
             'published_version': 4, 'status': 'published', 'category_id': None,
             'title': 'Заголовок', 'content': '<p>Текст A</p>', 'cover_asset_id': OLD, 'metadata': None}
    writes = []
    mode = {'put': 'normal', 'metadata': 200}
    context = browser.new_context(viewport={'width': width, 'height': 900}, ignore_https_errors=True)
    errors = []
    def handle(route):
        req = route.request
        if not req.url.startswith(origin + '/'):
            route.abort(); return
        path = urlsplit(req.url).path
        if not path.startswith('/api/editor/'):
            route.continue_(); return
        def reply(data, status=200):
            route.fulfill(status=status, json=data, headers={'Cache-Control': 'no-store'})
        if path == DRAFT and req.method == 'GET':
            reply(draft)
        elif path == DRAFT and req.method == 'PUT':
            payload = req.post_data_json
            writes.append(payload)
            if payload['expected_version'] != draft['version']:
                reply({'detail':'Synthetic optimistic conflict','current_version':draft['version']},409)
                return
            if mode['put'] == 'reject':
                reply({'detail':'Доступно только загруженное закрытое изображение PNG, JPEG или WebP'},422)
                return
            if mode['put'] == 'drop':
                route.abort(); return
            draft.update(title=payload['title'], content=payload['content'], version=draft['version']+1)
            if 'cover_asset_id' in payload:
                draft['cover_asset_id'] = payload['cover_asset_id']
            if mode['put'] == 'commit_drop':
                route.abort(); return
            reply(draft)
        elif path == DRAFT+'/workflow':
            reply({'publication_id': UID, 'draft_version':draft['version'], 'state_version':1,
                   'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path == DRAFT+'/lifecycle':
            if mode['metadata']==413:
                reply({'detail':'Synthetic body too large'},413)
            else:
                payload=req.post_data_json
                draft.update(version=draft['version']+1,metadata={'authors':[],'bibliography':[],
                    'abstract':payload['metadata']['abstract'],'keywords':[]})
                reply(draft)
        elif path == '/api/editor/me':
            reply({'uid': UID,'role':'admin','permissions':['read','write','publish','category','media_read','media_write']})
        elif path == '/api/editor/categories':
            reply({'items':[public_smoke.CATEGORY,public_smoke.SECONDARY]})
        elif path == '/api/editor/media':
            reply({'items':[{'id':i,'name':label,'mime_type':'image/png','is_public':False,'size_bytes':len(PNG)}
                            for i,label in [(OLD,'Старая'),(NEW,'Новая'),(COMPETING,'Другая')]],'next_before':None})
        elif path.startswith('/api/editor/media/') and path.endswith('/preview'):
            route.fulfill(status=200,content_type='image/png',body=PNG)
        else:
            reply({'detail':'Unexpected synthetic endpoint'},404)
    context.route('**/*',handle)
    page=context.new_page()
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.goto(origin+'/editor/drafts/'+UID)
    body=page.locator('#editor-body')
    save=page.get_by_role('button',name='Сохранить черновик',exact=True)
    preview=page.get_by_role('button',name='Предпросмотр статьи',exact=True)
    expect_html(page,'<p>Текст A</p>')
    def tab(name):
        page.get_by_role('tab',name=name,exact=True).click()
    tab('Медиа')
    page.get_by_role('button',name='Открыть медиатеку',exact=True).click()
    def choose(asset):
        tab('Медиа')
        page.locator('[data-media-id="'+asset+'"]').click()
        button=page.get_by_role('button',name='Выбрать обложкой материала',exact=True)
        expect(button).to_be_enabled()
        button.click()
    def uncertain():
        expect(page.get_by_text('Сохранение не подтверждено',exact=True)).to_be_visible()
        expect(preview).to_be_disabled()
        assert page.evaluate("() => !window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
        expect(page.get_by_role('button',name='Отменить изменение обложки',exact=True)).to_have_count(0)
    def version(n):
        expect(page.get_by_text(f'На сайте версия 4 · черновик версии {n}',exact=True)).to_be_visible()
        assert draft['version']==n
    try:
        mode['put']='drop'; choose(NEW); uncertain()
        mode['put']='normal';save.click();version(5)
        assert draft['cover_asset_id']==NEW and writes[-1]['cover_asset_id']==NEW
        mode['put']='drop';tab('Медиа');page.get_by_role('button',name='Убрать обложку',exact=True).click();uncertain()
        tab('Текст');fill_html(page,'<p>Новый местный текст</p>')
        mode['put']='normal';save.click();version(6)
        assert draft['cover_asset_id'] is None and draft['content']=='<p>Новый местный текст</p>'
        mode['put']='commit_drop';choose(NEW);uncertain()
        count=len(writes)
        mode['put']='normal';save.click();version(7)
        assert len(writes)==count
        mode['put']='commit_drop';tab('Медиа');page.get_by_role('button',name='Убрать обложку',exact=True).click();uncertain()
        tab('Текст');fill_html(page,'<p>Правка после ответа</p>');mode['put']='normal';save.click();version(9)
        assert draft['cover_asset_id'] is None and draft['content']=='<p>Правка после ответа</p>'
        mode['put']='drop';choose(NEW);uncertain()
        draft.update(version=10,cover_asset_id=COMPETING);mode['put']='normal'
        count=len(writes);save.click()
        expect(page.get_by_text('Сохранение не согласовано с сервером',exact=True)).to_be_visible()
        expect(preview).to_be_disabled();assert len(writes)==count
        assert draft['cover_asset_id']==COMPETING
        page.once('dialog',lambda d:d.accept());page.get_by_role('button',name='Отбросить мои правки',exact=True).click()
        expect(preview).to_be_enabled()
        tab('Сведения и источники')
        page.get_by_label('Аннотация',exact=True).fill('Несохранённая аннотация')
        meta=page.get_by_role('button',name='Сохранить метаданные рабочей версии',exact=True)
        mode['metadata']=413
        page.once('dialog',lambda d:d.accept());meta.click()
        expect(page.get_by_text('Метаданные не сохранены: превышен лимит 256 КиБ в UTF-8. Сократите объём. Введённые данные остались в форме.',exact=True)).to_be_visible()
        expect(meta).to_be_enabled();expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Несохранённая аннотация')
        assert draft['version']==10
        mode['metadata']=200
        page.once('dialog',lambda d:d.accept());meta.click();version(11)
        assert draft['metadata']['abstract']=='Несохранённая аннотация'
        assert not errors,errors
        print(f'PASS width={width}: replacement, removal + text, committed response lost, later text, competing cover, known 413')
        cancel=page.get_by_role('button',name='Отменить изменение обложки',exact=True)
        mode['put']='reject'; choose(NEW)
        expect(page.get_by_text('Изменение обложки отклонено сервером',exact=True)).to_be_visible()
        expect(cancel).to_be_enabled()
        expect(save).to_be_disabled()
        expect(preview).to_be_disabled()
        tab('Текст');fill_html(page,'<p>Текст после отказа</p>')
        assert page.evaluate("() => !window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
        count=len(writes)
        cancel.click()
        expect_html(page,'<p>Текст после отказа</p>')
        expect(save).to_be_enabled()
        mode['put']='normal';save.click();version(12)
        assert len(writes)==count+1 and 'cover_asset_id' not in writes[-1]
        assert draft['cover_asset_id']==COMPETING and draft['content']=='<p>Текст после отказа</p>'

        # Explicit replacement after rejection; preserve new text and don't send
        # a request until Save. The old rejected ID is never sent again.
        mode['put']='reject';choose(NEW)
        expect(cancel).to_be_enabled()
        tab('Текст');fill_html(page,'<p>Текст перед заменой</p>')
        count=len(writes)
        mode['put']='normal';choose(OLD)
        expect(cancel).to_have_count(0);expect(save).to_be_enabled()
        assert len(writes)==count
        save.click();version(13)
        assert writes[-1]['cover_asset_id']==OLD and draft['content']=='<p>Текст перед заменой</p>'

        # Explicit removal after rejection and then a concurrent revision:
        # stale optimistic version still receives 409 and leaves text intact.
        mode['put']='reject';choose(NEW)
        expect(cancel).to_be_enabled()
        tab('Текст');fill_html(page,'<p>Правка перед снятием</p>')
        tab('Медиа');page.get_by_role('button',name='Убрать обложку',exact=True).click()
        expect(cancel).to_have_count(0);expect(save).to_be_enabled()
        draft.update(version=14,cover_asset_id=COMPETING)
        mode['put']='normal';save.click()
        expect(page.get_by_text('Сохранение не согласовано с сервером',exact=True)).to_be_visible()
        expect(cancel).to_have_count(0);expect(preview).to_be_disabled()
        expect_html(page,'<p>Правка перед снятием</p>')
        assert writes[-1]['cover_asset_id'] is None and writes[-1]['expected_version']==13
        assert draft['version']==14 and draft['cover_asset_id']==COMPETING
        print(f'PASS R04 width={width}: known 422 cancel+text, replacement+text, removal+409 preserves edits')
    finally:
        context.close()


def check_archive_editor(origin,browser,width):
    """Actual editor controls against deterministic contract-shaped synthetic responses."""
    typ={'id':'00000000-0000-4000-8000-000000000030','name':'Инструкция','review_date_applicable':True,'version':1}
    work={**public_smoke.WORK,'version':1}
    draft={'publication_id':UID,'version':1,'state_version':0,'published_version':None,'status':'draft','category_id':public_smoke.CATEGORY['id'],'title':'Учебная глава','content':'<p>Текст стенда</p>','cover_asset_id':None,'metadata':None}
    writes=[];collections=[];collection_writes=[];collection_reads=[];read_fault=None;hide_collection=False;hold_next=False;held=[];errors=[];other_context=None;context=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
    def handle(route):
        req=route.request
        if not req.url.startswith(origin+'/'):route.abort();return
        path=urlsplit(req.url).path
        if not path.startswith('/api/editor/'):
            route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path==DRAFT and req.method=='GET':reply(draft)
        elif path==DRAFT+'/workflow':reply({'publication_id':UID,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path=='/api/editor/me':reply({'uid':UID,'role':'admin','permissions':['read','write','publish','category','media_read','media_write']})
        elif path=='/api/editor/categories':reply({'items':[public_smoke.CATEGORY,public_smoke.SECONDARY]})
        elif path=='/api/editor/registry/publication-types':reply({'items':[typ],'next_before':None})
        elif path=='/api/editor/registry/works':reply({'items':[work],'next_before':None})
        elif path=='/api/editor/registry/sources':reply({'items':[{**public_smoke.SOURCE,'version':1}],'next_before':None})
        elif path=='/api/editor/media':reply({'items':[{'id':NEW,'name':'Учебная памятка.pdf','mime_type':'application/pdf','is_public':False,'size_bytes':1024}],'next_before':None})
        elif path==DRAFT+'/lifecycle' and req.method=='POST':
            data=req.post_data_json;writes.append(data);m=data['metadata'];c=m['classification'];r=m['reading_context']
            draft.update(version=2,metadata={'authors':[],'bibliography':[public_smoke.SOURCE],'abstract':m['abstract'],'keywords':[], 'additional_category_ids':m['additional_category_ids'], 'classification':{'publication_type':typ,'origin':c['origin'],'origin_source_id':None,'checked_on':c['checked_on']},'reading_context':{'works':[work],'spoiler_warning':r['spoiler_warning'],'scripture':[dict(r['scripture'][0],reference='Матфей 6:9–13')],'patristic':[],'attachments':[{'asset_id':NEW,'description':r['attachments'][0]['description'],'name':'Учебная памятка.pdf','mime_type':'application/pdf','size_bytes':1024,'sha256':'0'*64}]}});reply(draft)
        elif path=='/api/editor/materials':reply({'items':[{'publication_id':UID,'title':'Учебная глава','status':'draft'},{'publication_id':NEW,'title':'Глава второго редактора','status':'draft'}],'next_before':None})
        elif path=='/api/editor/registry/collections' and req.method=='GET':
            nonlocal hold_next
            before=parse_qs(urlsplit(req.url).query).get('before',[None])[0];collection_reads.append(before)
            if before and read_fault:reply({'detail':'Ошибка загрузки второй страницы'},read_fault);return
            rows=sorted((row for row in collections if not hide_collection or row is not collections[0]),key=lambda row:row['id'])
            if before:rows=[row for row in rows if row['id']>before]
            data={'items':rows[:50],'next_before':rows[49]['id'] if len(rows)>50 else None}
            if hold_next:
                hold_next=False;held.append((route,data));return
            reply(data)
        elif path=='/api/editor/registry/collections' and req.method=='POST':
            row={'id':'00000000-0000-4000-8000-0000000000ff','version':1,**req.post_data_json};collections.append(row);reply(row,201)
        elif collections and path=='/api/editor/registry/collections/'+collections[0]['id'] and req.method=='PUT':
            data=req.post_data_json;collection_writes.append(data)
            if data['expected_version']!=collections[0]['version']:
                reply({'detail':'Подборка изменилась; публичный адрес сохраняется'},409)
            else:
                row={**{k:v for k,v in data.items() if k!='expected_version'},'id':collections[0]['id'],'version':collections[0]['version']+1};collections[0]=row;reply(row)
        else:reply({'detail':'Unexpected synthetic endpoint'},404)
    context.route('**/*',handle);page=context.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)));page.on('dialog',lambda dialog:dialog.accept())
    try:
        page.goto(origin+'/editor/drafts/'+UID);expect_html(page,'<p>Текст стенда</p>')
        page.get_by_role('tab',name='Сведения и источники',exact=True).click()
        page.get_by_text('Рубрики, тип и происхождение материала',exact=True).click()
        page.locator('#secondary-categories').select_option([public_smoke.SECONDARY['id']]);page.locator('#publication-type').select_option(typ['id']);page.locator('#publication-origin').select_option('author');page.locator('#checked-on').fill('2026-12-20')
        page.get_by_text('Справочник источников',exact=True).click();page.get_by_role('button',name='Добавить',exact=True).first.click()
        page.get_by_text('Произведения, цитирование и приложения',exact=True).click()
        expect(page.locator('#context-work')).to_have_accessible_name('Добавить произведение');page.locator('#context-work').select_option(work['id']);page.get_by_label('Предупредить о спойлерах перед текстом').check()
        page.get_by_role('button',name='Добавить библейскую ссылку',exact=True).click();expect(page.locator('#context-book-0')).to_have_accessible_name('Книга');page.locator('#context-book-0').select_option('Матфей');page.locator('#context-chapter-0').fill('6');page.locator('#context-verse-start-0').fill('9');page.locator('#context-verse-end-0').fill('13')
        page.locator('#context-translation-0').fill('Стендовый перевод');page.locator('#context-source-0').select_option(public_smoke.SOURCE_ID);page.locator('#context-excerpt-0').fill('Синтетический текст, не цитата')
        verified=page.locator('#context-verified-0');verified.check();expect(verified).to_be_checked();page.locator('#context-verse-start-0').fill('10');expect(verified).not_to_be_checked();page.locator('#context-verse-start-0').fill('9');verified.check();page.locator('#context-translation-0').fill('Уточнённый перевод');expect(verified).not_to_be_checked();verified.check()
        page.get_by_role('button',name='Найти файл',exact=True).click();expect(page.locator('#context-attachment')).to_have_accessible_name('Добавить приложение');page.locator('#context-attachment').select_option(NEW);page.locator('#context-attachment-description-0').fill('Учебная памятка')
        save=page.get_by_role('button',name='Сохранить метаданные рабочей версии',exact=True);expect(save).to_be_enabled();save.click();expect(page.get_by_text('Черновик сохранён · версия 2',exact=True)).to_be_visible()
        assert len(writes)==1;m=writes[0]['metadata'];assert m['additional_category_ids']==[public_smoke.SECONDARY['id']] and m['classification']['checked_on']=='2026-12-20' and m['reading_context']['work_ids']==[work['id']]
        assert m['reading_context']['scripture'][0]['verse_start']==9 and m['reading_context']['scripture'][0]['verse_end']==13 and m['reading_context']['scripture'][0]['verified'] is True and m['reading_context']['scripture'][0]['translation']=='Уточнённый перевод' and m['reading_context']['attachments'][0]['asset_id']==NEW
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        page.goto(origin+'/editor/collections');page.get_by_role('button',name='Подготовить «Приход в информационном пространстве»',exact=True).click();expect(page.get_by_label('Название',exact=True)).to_have_value('Приход в информационном пространстве')
        page.get_by_role('tab',name='Содержание',exact=True).click()
        expect(page.locator('#collection-material-0')).to_have_accessible_name('Добавить материал');page.locator('#collection-material-0').select_option(UID)
        page.get_by_role('tab',name='Настройки',exact=True).click();page.get_by_label('Название',exact=True).fill('');page.get_by_role('tab',name='Содержание',exact=True).click();page.get_by_role('button',name='Сохранить подборку',exact=True).click();expect(page.get_by_role('tab',name='Настройки',exact=True)).to_have_attribute('aria-selected','true');expect(page.get_by_label('Название',exact=True)).to_be_focused();expect(page.get_by_role('alert')).to_contain_text('Заполните обязательное поле');assert not collections
        page.get_by_label('Название',exact=True).fill('Приход в информационном пространстве');expect(page.get_by_role('alert')).to_have_count(0);page.get_by_role('tab',name='Содержание',exact=True).click();expect(page.get_by_text('Учебная глава',exact=True)).to_be_visible();page.get_by_role('button',name='Сохранить подборку',exact=True).click();expect(page.get_by_text('Подборка сохранена. Материалы не перепубликовывались.',exact=True)).to_be_visible()
        assert len(collections)==1 and not collections[0]['is_visible'] and collections[0]['kind']=='course' and collections[0]['sections'][0]['publication_ids']==[UID]
        # Two independently hydrated actual Vue editor sessions share one versioned synthetic server.
        collection_id=collections[0]['id'];page.get_by_role('tab',name='Настройки',exact=True).click();page.get_by_label('Название',exact=True).fill('Несохранённая правка первого редактора')
        other_context=browser.new_context(viewport={'width':width,'height':900},ignore_https_errors=True)
        other_context.route('**/*',handle);other=other_context.new_page();other.on('pageerror',lambda exc:errors.append(str(exc)))
        other.goto(origin+'/editor/collections');other.locator('#collection-selector').select_option(collection_id)
        other.get_by_role('tab',name='Содержание',exact=True).click();other.locator('#collection-material-0').select_option(NEW)
        other.get_by_role('button',name='Сохранить подборку',exact=True).click();expect(other.get_by_text('Подборка сохранена. Материалы не перепубликовывались.',exact=True)).to_be_visible()
        assert collections[0]['version']==2 and collections[0]['sections'][0]['publication_ids']==[UID,NEW]
        page.get_by_role('button',name='Обновить список',exact=True).click()
        expect(page.get_by_label('Название',exact=True)).to_have_value('Несохранённая правка первого редактора')
        page.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(page.get_by_role('alert')).to_contain_text('Ваши правки остались в форме')
        assert [x['expected_version'] for x in collection_writes]==[1,1]
        assert collections[0]['version']==2 and collections[0]['sections'][0]['publication_ids']==[UID,NEW]
        expect(page.get_by_label('Название',exact=True)).to_have_value('Несохранённая правка первого редактора')
        page.get_by_role('button',name='Загрузить актуальную версию',exact=True).click()
        expect(page.get_by_role('status')).to_contain_text('Актуальная версия загружена')
        page.get_by_role('tab',name='Содержание',exact=True).click();expect(page.get_by_text('Глава второго редактора',exact=True)).to_be_visible()
        page.get_by_role('tab',name='Настройки',exact=True).click();page.get_by_label('Название',exact=True).fill('Согласованная правка')
        page.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(page.get_by_text('Подборка сохранена. Материалы не перепубликовывались.',exact=True)).to_be_visible()
        assert [x['expected_version'] for x in collection_writes]==[1,1,2]
        assert collections[0]['version']==3 and collections[0]['title']=='Согласованная правка' and collections[0]['sections'][0]['publication_ids']==[UID,NEW]
        print(f'PASS L22-R01 two editors width={width}: stale version rejected after list refresh; explicit reload; both chapters preserved')
        # The server contract caps collections at 100 and returns 50 per cursor page.
        # Keep the original successful course as the 51st item in UUID order.
        collections.extend({'id':f'00000000-0000-4000-8000-{i:012x}','version':1,'slug':f'fixture-{i}',
                            'title':f'Стенд {i:02d}','description':'','kind':'project','sort_order':0,
                            'is_visible':False,'sections':[]} for i in range(1,51))
        for editor in (page,other):
            editor.goto(origin+'/editor/collections')
            expect(editor.locator('#collection-selector option')).to_have_count(51)
            editor.get_by_role('button',name='Ещё подборки',exact=True).click()
            expect(editor.locator('#collection-selector option')).to_have_count(52)
            editor.locator('#collection-selector').select_option(collection_id)
        title=page.get_by_label('Название',exact=True);title.fill('Несохранённая правка на второй странице')
        other.get_by_label('Название',exact=True).fill('Новая версия второго редактора')
        other.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(other.get_by_text('Подборка сохранена. Материалы не перепубликовывались.',exact=True)).to_be_visible()
        assert collections[0]['version']==4
        page.get_by_role('button',name='Обновить список',exact=True).click()
        expect(page.get_by_role('button',name='Ещё подборки',exact=True)).to_be_visible()
        expect(title).to_have_value('Несохранённая правка на второй странице')
        page.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(page.get_by_role('alert')).to_contain_text('Ваши правки остались в форме')
        assert collection_writes[-1]['expected_version']==3
        reload=page.get_by_role('button',name='Загрузить актуальную версию',exact=True)
        for fault in (503,401,403):
            read_fault=fault;reads_before=len(collection_reads);reload.click()
            expect(page.get_by_role('alert')).to_have_text('Ошибка загрузки второй страницы')
            expect(title).to_have_value('Несохранённая правка на второй странице')
            expect(page.locator('#collection-selector')).to_have_value(collection_id)
            assert len(collection_reads)==reads_before+2 and collection_reads[-2] is None and collection_reads[-1] is not None
        read_fault=None;hide_collection=True;reload.click()
        expect(page.get_by_role('alert')).to_contain_text('Подборка не найдена')
        expect(title).to_have_value('Несохранённая правка на второй странице')
        hide_collection=False
        page.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(page.get_by_role('alert')).to_contain_text('Ваши правки остались в форме')
        assert collection_writes[-1]['expected_version']==3 and collections[0]['version']==4
        expect(title).to_have_value('Несохранённая правка на второй странице')
        # A stale response must not overwrite a changed selection. Normal UI is
        # disabled while loading; deliberately dispatch a controlled change event.
        hold_next=True
        with page.expect_request(lambda request:urlsplit(request.url).path=='/api/editor/registry/collections' and request.method=='GET'):
            reload.click()
        expect(page.locator('#collection-selector')).to_be_disabled()
        for _ in range(20):
            if held:break
            page.wait_for_timeout(20)
        assert len(held)==1
        replacement=collections[1]['id']
        page.locator('#collection-selector').evaluate('(el,id) => { el.value=id; el.dispatchEvent(new Event("change", {bubbles:true})); }',replacement)
        expect(title).to_have_value(collections[1]['title'])
        pending,data=held.pop();pending.fulfill(status=200,json=data,headers={'Cache-Control':'no-store'})
        expect(page.locator('#collection-selector')).to_be_enabled()
        expect(page.locator('#collection-selector')).to_have_value(replacement)
        expect(title).to_have_value(collections[1]['title'])
        page.get_by_role('button',name='Ещё подборки',exact=True).click()
        page.locator('#collection-selector').select_option(collection_id)
        title.fill('Проверка загрузки второй страницы')
        reads_before=len(collection_reads);reload.click()
        expect(page.get_by_role('status')).to_have_text('Актуальная версия загружена.')
        expect(title).to_have_value('Новая версия второго редактора')
        page.get_by_role('tab',name='Содержание',exact=True).click();expect(page.get_by_text('Глава второго редактора',exact=True)).to_be_visible();page.get_by_role('tab',name='Настройки',exact=True).click()
        assert len(collection_reads)==reads_before+2 and collection_reads[-2] is None and collection_reads[-1] is not None
        title.fill('Согласованная правка второй страницы');page.get_by_role('button',name='Сохранить подборку',exact=True).click()
        expect(page.get_by_text('Подборка сохранена. Материалы не перепубликовывались.',exact=True)).to_be_visible()
        assert collection_writes[-1]['expected_version']==4 and collections[0]['version']==5 and collections[0]['sections'][0]['publication_ids']==[UID,NEW]
        print(f'PASS L22-P3 width={width}: #51 reload across 2 pages, 401/403/503 and deleted target preserve draft, stale selection protected, concurrent version stays correct')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        assert not errors,errors
        print(f'PASS L19-L28 editor width={width}: actual classification/reading context draft payload, hidden course composition')
    finally:
        if other_context:other_context.close()
        context.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,default=Path('dist'))
    parser.add_argument('--port',type=int,default=19473)
    args=parser.parse_args()
    dist=args.dist.resolve(strict=True)
    assert (dist/'index.html').is_file() and 1024<=args.port<=65534
    origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-draft-race-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
            '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],
            check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[])) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key)
            server.socket=tls.wrap_socket(server.socket,server_side=True)
            thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in (390,1280):
                            check(origin,browser,width)
                            check_archive_editor(origin,browser,width)
                    finally:browser.close()
            finally:
                server.shutdown();thread.join()

if __name__=='__main__':main()
