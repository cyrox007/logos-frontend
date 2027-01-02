"""Actual built Logos catalog/create/edit, loopback HTTPS synthetic fixture only.

No production data or credentials. Optional --before collects comparison visuals
from the exact old built source without asserting the new UI on the old build.
"""
import argparse
from copy import deepcopy
import importlib.util
from http.server import ThreadingHTTPServer
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import expect, sync_playwright
from editor_test_html import fill_html, expect_html

spec=importlib.util.spec_from_file_location('public_smoke',Path(__file__).with_name('smoke-build.py'))
public_smoke=importlib.util.module_from_spec(spec); spec.loader.exec_module(public_smoke)
ENTRY='/workspace-fixture'; UID=public_smoke.UID
ROOT='00000000-0000-4000-8000-000000000101'; CHILD='00000000-0000-4000-8000-000000000102'; OTHER='00000000-0000-4000-8000-000000000103'; NEW='00000000-0000-4000-8000-000000000104'; GRAND='00000000-0000-4000-8000-000000000105'; ROOT_DOC='00000000-0000-4000-8000-000000000106'; CHILD_DOC='00000000-0000-4000-8000-000000000107'; GRAND_DOC='00000000-0000-4000-8000-000000000108'; OTHER_DOC='00000000-0000-4000-8000-000000000109'
CATEGORIES=[dict(public_smoke.CATEGORY,id=ROOT,title='Богословие',slug='theology',parent_id=None,is_visible=True,sort_order=0,category_version=1),dict(public_smoke.CATEGORY,id=CHILD,title='Пастырское богословие',slug='pastoral',parent_id=ROOT,is_visible=True,sort_order=0,category_version=1),dict(public_smoke.CATEGORY,id=GRAND,title='Источники пастырского богословия',slug='pastoral-sources',parent_id=CHILD,is_visible=True,sort_order=0,category_version=1),dict(public_smoke.CATEGORY,id=OTHER,title='Закрытый раздел',slug='hidden',parent_id=None,is_visible=False,sort_order=0,category_version=1)]
PERMISSIONS=['read','write','create','publish','category','media_read','media_write','users','audit','review']


def check(browser,origin,width,shots,before):
    errors=[]; seen=[]; posts=[]; create_state={'mode':'reject','actor':UID,'permissions':PERMISSIONS}; held_create=[]; creation_payloads={}
    categories=deepcopy(CATEGORIES); category_writes=[]; settings_writes=[]; held_settings=[]; settings_mode={'mode':'normal'}
    settings={'version':1,'values':{'site_name':'Логос','wordmark':'Логос','tagline':'','footer_description':'','footer_title':'','footer_credit':'','home_description':'','seo_title':'Логос','seo_description':'','contact_email':'','menu':None,'footer_menu':None,'home_latest_limit':6,'home_featured_ids':[],'editorial_review_required':False}}
    drafts={UID:{'publication_id':UID,'title':'Стендовый материал','content':'<p>Стендовый текст</p>','version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None}}
    for identity,name,category,status in [(ROOT_DOC,'Статья без рубрики',None,'draft'),(CHILD_DOC,'Опубликованная глава',CHILD,'published'),(GRAND_DOC,'Глубокая статья',GRAND,'draft'),(OTHER_DOC,'Архив закрытого раздела',OTHER,'archived')]:
        drafts[identity]={**drafts[UID],'publication_id':identity,'title':name,'category_id':category,'status':status}
    ctx=browser.new_context(viewport={'width':width,'height':968},ignore_https_errors=True)
    def handle(route):
        req=route.request; url=urlsplit(req.url); path=url.path; query=parse_qs(url.query)
        if not req.url.startswith(origin+'/'):route.abort();return
        if not path.startswith('/api/editor/'):
            if path==public_smoke.API+'/categories':
                route.fulfill(status=200,json={'site':public_smoke.SITE,'items':categories[:2]},headers={'X-JSInt-Public-API':public_smoke.CONTRACT});return
            route.continue_();return
        seen.append((req.method,path,query))
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':create_state['actor'],'role':'admin','permissions':create_state['permissions']})
        elif path=='/api/editor/session/password' and req.method=='POST':route.fulfill(status=204,body='')
        elif path=='/api/editor/categories':reply({'items':categories})
        elif path.startswith('/api/editor/categories/') and req.method in ('PUT','POST'):
            bits=path.split('/');row=next(x for x in categories if x['id']==bits[4]);payload=req.post_data_json;category_writes.append((path,payload));assert payload['expected_version']==row['category_version']
            if path.endswith('/cover'):row.update(cover_asset_id=payload['asset_id'],cover_alt=payload['alt'])
            else:row.update({k:v for k,v in payload.items() if k!='expected_version'})
            row['category_version']+=1;reply(row)
        elif path=='/api/editor/materials':
            category=query.get('category_id',[None])[0];status=query.get('status',['all'])[0]
            direct=query.get('scope')==['direct'];rows=[dict(publication_id=d['publication_id'],title=d['title'],version=d['version'],updated_at=public_smoke.STAMP,status=d['status'],**({'category_id':d['category_id']} if direct else {}),**({'slug':'fixture','category_slug':'pastoral'} if d['status']=='published' else {})) for d in drafts.values() if ((category==d['category_id']) if direct else (not category or category==d['category_id'])) and (status=='all' or status==d['status'])]
            reply({'items':rows,'next_before':None})
        elif path=='/api/editor/drafts' and req.method=='POST':
            payload=req.post_data_json;posts.append(deepcopy(payload));uid=payload['uid'];assert payload.get('content') is not None
            if create_state['mode']=='reject':reply({'detail':'Адрес занят'},409);return
            if create_state['mode']=='503':reply({'detail':'Стендовая недоступность'},503);return
            if create_state['mode']=='403':create_state['permissions']=[p for p in PERMISSIONS if p!='create'];reply({'detail':'Нет прав'},403);return
            if create_state['mode']=='401':reply({'detail':'Сеанс истёк'},401);return
            if uid in drafts:
                assert creation_payloads[uid]==payload;reply(drafts[uid]);return
            metadata=payload.get('metadata');stored_meta={'authors':[],'bibliography':[],'abstract':metadata.get('abstract',''),'keywords':metadata.get('keywords',[])} if metadata else None
            drafts[uid]={'publication_id':uid,'title':payload['title'],'content':payload['content'],'version':1,'state_version':0,'status':'draft','published_version':None,'category_id':payload.get('category_id'),'cover_asset_id':None,'metadata':stored_meta};creation_payloads[uid]=deepcopy(payload)
            if create_state['mode']=='hold-drop':held_create.append(route);return
            reply(drafts[uid],201)
        elif path.startswith('/api/editor/drafts/'):
            uid=path.split('/')[4];draft=drafts.get(uid)
            if draft is None:reply({'detail':'Нет материала'},404)
            elif path.endswith('/workflow'):reply({'publication_id':uid,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
            elif req.method=='GET':reply(draft)
            elif req.method=='PUT':
                data=req.post_data_json;draft.update(title=data['title'],content=data['content'],version=draft['version']+1);reply(draft)
            else:reply({'detail':'Синтетическое ограничение'},404)
        elif path=='/api/editor/settings/entry':reply({'enabled':False,'path':ENTRY,'version':None})
        elif path=='/api/editor/settings':
            if req.method=='PUT':
                payload=req.post_data_json;settings_writes.append(payload);assert payload['expected_version']==settings['version']
                if settings_mode['mode']=='fail':reply({'detail':'Стендовая ошибка 503'},503);return
                settings.update(version=settings['version']+1,values=payload['values'])
                if settings_mode['mode']=='hold':held_settings.append((route,deepcopy(settings)));return
            reply(settings)
        elif path=='/api/editor/pages':reply({'items':[]})
        elif path in ('/api/editor/media','/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply({'items':[],'next_before':None,'next':None})
        else:reply({'detail':'Синтетическое ограничение'},404)
    ctx.route('**/*',handle);page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    def shot(name):
        if shots:
            shots.mkdir(parents=True,exist_ok=True)
            expect(page.locator('.editor-shell')).to_have_css('opacity','1')
            page.screenshot(path=str(shots/f'{"before" if before else "after"}-{name}-{width}.png'))
    def fit(): assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    def tab(name):page.get_by_role('tab',name=name,exact=True).click()
    try:
        page.goto(origin+ENTRY)
        expect(page.get_by_role('link',name='Статья без рубрики' if not before else 'Стендовый материал',exact=True)).to_be_visible()
        if not before:
            for name in ('Стендовый материал','Опубликованная глава','Глубокая статья','Архив закрытого раздела'):expect(page.get_by_role('link',name=name,exact=True)).to_have_count(0)
            expect(page.locator('.catalog-card--folder')).to_have_count(2);expect(page.locator('.catalog-card--article')).to_have_count(1)
            assert any(q.get('scope')==['direct'] and not q.get('category_id') for m,p,q in seen if p=='/api/editor/materials')
            assert page.locator('.catalog-icon--folder svg').first.is_visible() and page.locator('.catalog-icon--article svg').first.is_visible()
            assert page.locator('.catalog-heading').inner_text()=='Корень каталога'
        shot('catalog')
        if before:
            page.goto(origin+ENTRY+'/settings');expect(page.get_by_role('heading',name='Настройки сайта',exact=True)).to_be_visible();expect(page.get_by_role('heading',name='Оформление и контакты')).to_be_visible();shot('settings');print(f'BASELINE settings width={width}: scrollHeight={page.evaluate("document.documentElement.scrollHeight")}');return
        expect(page.get_by_role('heading',name='Новый черновик')).to_have_count(0)
        header=page.locator('.draft-heading');assert header.evaluate('(el)=>el.offsetHeight')<=(160 if width<760 else 80)
        row=page.get_by_role('link',name='Статья без рубрики',exact=True);assert (row.bounding_box()['y']+row.bounding_box()['height']<968 if width<760 else row.bounding_box()['y']<560),page.locator('.draft-heading,.material-results,.catalog-filters,.catalog-folders,.draft-list,.editor-shell__nav').evaluate_all('(nodes)=>nodes.map(n=>[n.className,n.getBoundingClientRect().y,n.getBoundingClientRect().height])')
        assert page.get_by_role('navigation',name='Разделы редакции').get_by_text('Рубрики',exact=True).count()==0
        assert page.get_by_role('navigation',name='Разделы редакции').get_by_text('Спецпроекты и курсы',exact=True).count()==0
        expect(page.get_by_role('link',name='Спецпроекты и курсы',exact=True)).to_have_count(0)
        folders=page.get_by_role('list',name='Вложенные разделы');expect(folders.get_by_role('button',name='Богословие',exact=True)).to_be_visible();expect(folders.get_by_text('Скрытый раздел',exact=True)).to_be_visible()
        folders.get_by_role('button',name='Богословие',exact=True).click()
        expect(folders.get_by_role('button',name='Пастырское богословие',exact=True)).to_be_visible();assert any(q.get('category_id')==[ROOT] for m,p,q in seen if p=='/api/editor/materials')
        expect(page.get_by_role('button',name='На уровень выше')).to_be_visible()
        row=page.get_by_role('link',name='Стендовый материал',exact=True);expect(row).to_be_visible();expect(page.get_by_role('link',name='Статья без рубрики',exact=True)).to_have_count(0);expect(page.get_by_role('link',name='Глубокая статья',exact=True)).to_have_count(0);shot('catalog-folder');fit()
        folders.get_by_role('button',name='Пастырское богословие',exact=True).click();expect(page.get_by_role('link',name='Опубликованная глава',exact=True)).to_be_visible();expect(page.get_by_role('link',name='Открыть на сайте',exact=True)).to_be_visible();expect(page.get_by_role('link',name='Редактировать статью Опубликованная глава',exact=True)).to_be_visible();expect(page.get_by_role('link',name='Стендовый материал',exact=True)).to_have_count(0);expect(folders.get_by_role('button',name='Источники пастырского богословия',exact=True)).to_be_visible()
        folders.get_by_role('button',name='Источники пастырского богословия',exact=True).click();expect(page.get_by_role('link',name='Глубокая статья',exact=True)).to_be_visible();expect(page.get_by_role('link',name='Опубликованная глава',exact=True)).to_have_count(0);expect(page.get_by_role('navigation',name='Путь в каталоге').get_by_role('button',name='Богословие',exact=True)).to_be_visible();shot('catalog-nested');fit()
        page.go_back();expect(page.get_by_role('link',name='Опубликованная глава',exact=True)).to_be_visible();page.go_back();expect(row).to_be_visible();expect(page.locator('.catalog-heading')).to_be_focused()
        if width>980:
            nav=page.get_by_role('navigation',name='Рубрики материалов');toggle=nav.get_by_role('button',name='Свернуть раздел Богословие',exact=True);toggle.focus();page.keyboard.press('Enter');expect(toggle).to_have_count(0);expect(nav.get_by_role('button',name='Богословие › Пастырское богословие',exact=True)).to_have_count(0);nav.get_by_role('button',name='Раскрыть раздел Богословие',exact=True).click();expect(nav.get_by_role('button',name='Богословие › Пастырское богословие',exact=True)).to_be_visible()
        if width<=980:page.get_by_role('combobox',name='Статус материалов',exact=True).select_option('published')
        else:page.get_by_role('button',name='Опубликованные',exact=True).click()
        expect(row).to_have_count(0);expect(folders.get_by_role('button',name='Пастырское богословие',exact=True)).to_be_visible()
        if width<=980:
            page.get_by_role('combobox',name='Статус материалов',exact=True).select_option('draft');expect(page.get_by_role('combobox',name='Статус материалов',exact=True)).to_have_value('draft')
        else:
            page.get_by_role('button',name='Черновики',exact=True).click();expect(page.get_by_role('button',name='Черновики',exact=True)).to_have_attribute('aria-pressed','true')
        page.get_by_role('button',name='Новая статья',exact=True).click();expect(page.get_by_role('heading',name='Новая статья',exact=True)).to_be_visible();expect(page.locator('#editor-title')).to_be_focused();expect(row).to_have_count(0);assert not posts
        assert [x.inner_text() for x in page.get_by_role('tab').all()]==['Текст','Публикация','Сведения и источники','Медиа','История'];expect(page.get_by_role('heading',name='Новый черновик')).to_have_count(0)
        title=page.locator('#editor-title');body=page.locator('#editor-body');title.fill('Новая статья о Церкви');fill_html(page,'<p>Первый текст</p>');tab('Публикация');expect(page.locator('#create-category')).to_have_value(ROOT);expect(page.locator('#create-slug')).to_have_value('novaya-statya-o-tserkvi');page.locator('#create-slug').fill('ruchnoy-adres');tab('Текст');title.fill('Изменённый заголовок');tab('Публикация');expect(page.locator('#create-slug')).to_have_value('ruchnoy-adres');tab('Сведения и источники');page.get_by_label('Аннотация',exact=True).fill('Первая аннотация');tab('Медиа');expect(page.get_by_text('Сначала сохраните черновик.',exact=False)).to_be_visible();tab('История');expect(page.get_by_text('История появится после первого сохранения черновика.',exact=True)).to_be_visible();assert not posts
        dialogs=[];page.once('dialog',lambda dialog:(dialogs.append(dialog.message),dialog.dismiss()));page.get_by_role('link',name='К каталогу',exact=True).click();assert dialogs;tab('Текст');expect(title).to_have_value('Изменённый заголовок');expect_html(page,'<p>Первый текст</p>');shot('create');fit()
        save=page.get_by_role('button',name='Сохранить черновик',exact=True);save.click();expect(page.get_by_text('Не удалось подтвердить создание черновика. Проверьте короткий адрес и повторите.',exact=True)).to_be_visible();assert len(posts)==1 and posts[0]['content']=='<p>Первый текст</p>' and posts[0]['metadata']['abstract']=='Первая аннотация';tab('Публикация');expect(page.locator('#create-slug')).to_have_value('ruchnoy-adres')
        create_state['mode']='hold-drop';page.locator('#create-slug').fill('ruchnoy-adres-2');tab('Текст');save.click()
        for _ in range(30):
            if held_create:break
            page.wait_for_timeout(20)
        assert len(held_create)==1 and len(posts)==2;expect(page.get_by_role('button',name='Сохраняем…',exact=True)).to_be_disabled();page.get_by_role('button',name='Сохраняем…',exact=True).evaluate('(el)=>el.click()');assert len(posts)==2;pending=held_create.pop();pending.abort();expect(page.get_by_text('Сохранение не подтверждено. Повторите сохранение:',exact=False)).to_be_visible();expect_html(page,'<p>Первый текст</p>');expect(body).to_have_attribute('contenteditable','false');uid=posts[-1]['uid'];assert len(creation_payloads)==1
        create_state['mode']='success';page.get_by_role('button',name='Повторить сохранение',exact=True).click();expect(page).to_have_url(origin+ENTRY+'/drafts/'+uid+'?status=draft&category='+ROOT);assert len(posts)==3 and posts[-1]==posts[-2] and len(creation_payloads)==1
        expect(title).to_have_value('Изменённый заголовок');expect_html(page,'<p>Первый текст</p>');tab('Сведения и источники');expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Первая аннотация');tab('Текст');shot('edit-text')
        fill_html(page,'<p>Новый текст</p>');tab('Сведения и источники');page.get_by_label('Аннотация',exact=True).fill('Локальная аннотация');tab('Текст');expect_html(page,'<p>Новый текст</p>');page.get_by_role('tab',name='Текст',exact=True).focus();page.keyboard.press('ArrowRight');expect(page.get_by_role('tab',name='Публикация',exact=True)).to_be_focused();expect(page.get_by_role('tab',name='Публикация',exact=True)).to_have_attribute('aria-selected','true');shot('edit-publishing');tab('Сведения и источники');expect(page.get_by_label('Аннотация',exact=True)).to_have_value('Локальная аннотация');shot('edit-metadata');fit()
        # Cancel opening an unnamed/unsaved article never posts; a 503 retry uses the same ID and exact snapshot.
        page.once('dialog',lambda dialog:dialog.accept());page.goto(origin+ENTRY);page.get_by_role('button',name='Новая статья',exact=True).click();title.fill('Отмена статьи');fill_html(page,'Не сохранять');page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('link',name='К каталогу',exact=True).click();expect(page).to_have_url(origin+ENTRY);assert len(posts)==3
        page.get_by_role('button',name='Новая статья',exact=True).click();title.fill('Временная ошибка');fill_html(page,'<p>Сохранить после ошибки</p>');create_state['mode']='503';page.get_by_role('button',name='Сохранить черновик',exact=True).click();expect(page.get_by_text('Сохранение не подтверждено. Повторите сохранение:',exact=False)).to_be_visible();expect_html(page,'<p>Сохранить после ошибки</p>');assert len(posts)==4 and len(creation_payloads)==1;create_state['mode']='success';page.get_by_role('button',name='Повторить сохранение',exact=True).click();uid2=posts[-1]['uid'];expect(page).to_have_url(origin+ENTRY+'/drafts/'+uid2);assert len(posts)==5 and posts[-1]==posts[-2] and len(creation_payloads)==2
        # Terminal 403 refreshes permissions and hides stale create controls; 401 followed by different account never reveals/submits old data.
        page.goto(origin+ENTRY);page.get_by_role('button',name='Новая статья',exact=True).click();title.fill('Локальные данные');fill_html(page,'Не передавать другой роли');create_state['mode']='403';page.get_by_role('button',name='Сохранить черновик',exact=True).click();expect(page.get_by_text('Нет права создавать статьи в текущем сеансе.',exact=True)).to_be_visible();expect(page.locator('#editor-body')).to_have_count(0);assert len(posts)==6 and len(creation_payloads)==2
        page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('link',name='К каталогу',exact=True).click();create_state['permissions']=PERMISSIONS;page.reload();page.get_by_role('button',name='Новая статья',exact=True).click();title.fill('Личные данные');fill_html(page,'Личный текст');create_state['mode']='401';page.get_by_role('button',name='Сохранить черновик',exact=True).click();expect(page.locator('#editor-login')).to_be_visible();create_state['actor']=OTHER;page.locator('#editor-login').fill('fixture');page.locator('#editor-password').fill('fixture');page.get_by_role('button',name='Войти',exact=True).click();expect(page.get_by_text('Несохранённая статья принадлежит другой учётной записи.',exact=False)).to_be_visible();expect(page.locator('#editor-body')).to_have_count(0);assert len(posts)==7 and len(creation_payloads)==2
        page.once('dialog',lambda dialog:dialog.accept());page.get_by_role('link',name='К каталогу',exact=True).click();create_state.update(mode='success',actor=UID,permissions=PERMISSIONS)
        page.goto(origin+ENTRY+'/settings');expect(page.get_by_role('heading',name='Настройки сайта',exact=True)).to_be_visible();expect(page.get_by_role('heading',name='Оформление и контакты')).to_be_visible();assert page.locator('.publication-list__header').evaluate('(el)=>el.offsetHeight')<=80;assert page.locator('.publication-list__header h1').evaluate('(el)=>parseFloat(getComputedStyle(el).fontSize)')<=28;shot('settings');fit()
        heights={'Оформление':page.evaluate('document.documentElement.scrollHeight')};counts=len([x for x in seen if x[1]=='/api/editor/settings'])
        assert heights['Оформление']<=1100,heights
        page.get_by_label('Название сайта',exact=True).fill('Локальное название');tab('Главная и SEO');page.get_by_label('SEO-заголовок главной',exact=True).fill('');tab('Меню');page.get_by_role('button',name='Сохранить настройки',exact=True).click();expect(page.get_by_role('tab',name='Главная и SEO',exact=True)).to_have_attribute('aria-selected','true');expect(page.get_by_label('SEO-заголовок главной',exact=True)).to_be_focused();assert not settings_writes;expect(page.get_by_role('alert')).to_contain_text('Заполните обязательное поле')
        page.get_by_label('SEO-заголовок главной',exact=True).fill('Локальный SEO');expect(page.get_by_role('alert')).to_have_count(0);tab('Подвал');page.get_by_label('Название в подвале',exact=True).fill('Локальный подвал');tab('Оформление');expect(page.get_by_label('Название сайта',exact=True)).to_have_value('Локальное название');assert len([x for x in seen if x[1]=='/api/editor/settings'])==counts
        for name in ('Логотип','Главная и SEO','Меню','Подвал','Редакция','Страницы','Адрес входа'):
            tab(name);heights[name]=page.evaluate('document.documentElement.scrollHeight');assert page.locator('[role=tabpanel]:visible').count()==1;fit()
            if name in ('Главная и SEO','Меню','Страницы'):shot('settings-'+{'Главная и SEO':'home','Меню':'menu','Страницы':'pages'}[name])
        expect(page.get_by_text('Изменение из панели пока недоступно:',exact=False)).to_be_visible();assert len([x for x in seen if x[1]=='/api/editor/settings/entry'])==1
        page.get_by_role('tab',name='Адрес входа',exact=True).focus();page.keyboard.press('Home');expect(page.get_by_role('tab',name='Оформление',exact=True)).to_be_focused()
        settings_mode['mode']='fail';page.get_by_role('button',name='Сохранить настройки',exact=True).click();expect(page.get_by_text('Стендовая ошибка 503',exact=True)).to_be_visible();expect(page.get_by_label('Название сайта',exact=True)).to_have_value('Локальное название');assert len(settings_writes)==1
        settings_mode['mode']='hold';page.get_by_role('button',name='Сохранить настройки',exact=True).click()
        for _ in range(30):
            if held_settings:break
            page.wait_for_timeout(20)
        assert len(held_settings)==1
        tab('Подвал');page.get_by_label('Название в подвале',exact=True).fill('Более новая правка');pending,response=held_settings.pop();pending.fulfill(status=200,json=response,headers={'Cache-Control':'no-store'});expect(page.get_by_label('Название в подвале',exact=True)).to_have_value('Более новая правка');expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_be_visible();expect(page.get_by_role('button',name='Сохранить настройки',exact=True)).to_be_enabled();settings_mode['mode']='normal';page.get_by_role('button',name='Сохранить настройки',exact=True).click();expect(page.get_by_text('Есть несохранённые общие настройки.',exact=True)).to_have_count(0);assert settings_writes[-1]['expected_version']==2 and settings['values']['footer_title']=='Более новая правка';assert len(settings_writes)==3
        # Rubric tabs preserve independently edited fields and require deliberate cover confirmation after details save.
        page.goto(origin+ENTRY+'/categories?selected='+ROOT);expect(page.locator('#managed-category')).to_have_value(ROOT);heading=page.locator('.editor-page-heading');help=heading.locator('summary');assert page.get_by_role('tablist').bounding_box()['y']<(300 if width<760 else 175);expect(heading.get_by_text('Рекомендуемые направления:',exact=False)).not_to_be_visible();help.focus();page.keyboard.press('Enter');expect(heading.get_by_text('Рекомендуемые направления:',exact=False)).to_be_visible();page.keyboard.press('Space');expect(heading.get_by_text('Рекомендуемые направления:',exact=False)).not_to_be_visible();details=page.locator('#editor-panel-details');cover=page.locator('#editor-panel-cover');expect(details.get_by_role('link',name='Спецпроекты и курсы',exact=True)).to_be_visible();details.get_by_role('link',name='Спецпроекты и курсы',exact=True).click();expect(page).to_have_url(origin+ENTRY+'/collections');expect(page.get_by_role('heading',name='Спецпроекты и курсы',exact=True)).to_be_visible();page.goto(origin+ENTRY+'/categories?selected='+ROOT);expect(page.locator('#managed-category')).to_have_value(ROOT);details.get_by_label('Описание',exact=True).fill('Локальное описание');tab('Обложка');cover.get_by_label('Альтернативный текст',exact=True).fill('Локальная обложка');cover.get_by_label('Подтверждаю изменение публичной обложки выбранной рубрики').check();expect(cover.get_by_role('button',name='Изменить обложку')).to_be_disabled();tab('Настройки');expect(details.get_by_label('Описание',exact=True)).to_have_value('Локальное описание');tab('Новая рубрика');expect(page.get_by_role('button',name='Создать',exact=True)).to_be_disabled();tab('Настройки');details.get_by_role('button',name='Сохранить',exact=True).click();expect(page.get_by_text('Изменения сохранены.',exact=True)).to_be_visible();tab('Обложка');expect(cover.get_by_label('Альтернативный текст',exact=True)).to_have_value('Локальная обложка');expect(cover.get_by_label('Подтверждаю изменение публичной обложки выбранной рубрики')).not_to_be_checked();cover.get_by_label('Подтверждаю изменение публичной обложки выбранной рубрики').check();cover.get_by_role('button',name='Изменить обложку').click();expect(page.get_by_text('Обложка обновлена.',exact=True)).to_be_visible();assert len(category_writes)==2 and category_writes[-1][1]['expected_version']==2
        tab('Настройки');expect(details.get_by_label('Описание',exact=True)).to_have_value('Локальное описание');shot('category-settings');fit()
        print(f'PASS settings tabs width={width}: heights={heights}; hidden invalid field focus, no requests on tab changes, 503/retry/late edits, rubric tabs preserve unsaved values')
        assert not errors,errors
        print(f'PASS compact width={width}: unified catalog, role actions, filter/child folder, single create/save/409/503/replay/role/account isolation, tabs+keyboard+state, compact settings')
    finally:ctx.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--before',action='store_true');args=parser.parse_args()
    dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-compact-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem');subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch()
                    try:
                        for width in ((1124,1151) if args.before else (360,390,1124,1151,1280,1440)):
                            check(browser,origin,width,args.screenshots,args.before)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
