"""Browser acceptance of the actual editor build through its configured HTTPS entry.
Synthetic API fixture only; no real article, network, or account.
"""
import argparse
import base64
import re
import importlib.util
from copy import deepcopy
from pathlib import Path
from http.server import ThreadingHTTPServer
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

spec = importlib.util.spec_from_file_location('catalog_smoke', Path(__file__).with_name('smoke-editor-catalog.py'))
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
ENTRY, UID, ROOT = fixtures.ENTRY, fixtures.UID, fixtures.ROOT
NOTE = 'note-' + '1'*32
IMAGE = '00000000-0000-4000-8000-000000000022'
NEW_IMAGE = '00000000-0000-4000-8000-000000000023'
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAGUlEQVR4nGNkYPjPQApgIkn1qIZRDUNKAwA+MAEfWiW9ygAAAABJRU5ErkJggg==')
FIGURE = '<figure><img data-logos-editor-image="'+IMAGE+'" alt="Стендовая иллюстрация"><figcaption>Подпись</figcaption></figure>'
PLAIN = '<p>Отдельный абзац для инструментов.</p>'
TABLE = '<table data-logos-block="table">\n<thead><tr><th>Источник</th><th>Год</th></tr></thead>\n<tbody>\n<tr><td>Сборник</td><td>1899</td></tr>\n</tbody>\n</table>'
FLOW = '<ol data-logos-block="flow-graph" data-logos-edges="1:2">\n<li><strong>Начало</strong></li>\n<li><strong>Продолжение</strong></li>\n</ol>'
FOOTNOTE = '<p id="' + NOTE + '">Исторический источник<br>https://example.test/source</p>'
BODY_CITATION = '<a data-logos-citation="true" href="https://example.test/article?x=1&amp;y=2">Источник</a>'
CITED_NOTES = '<ol><li id="note-citation">Примечание <a href="https://example.test/first" data-logos-citation="true">Первый источник</a> <a data-logos-citation="true" href="https://example.test/second" rel="noopener noreferrer">Второй источник</a> <a href="#call-citation">Назад</a></li></ol>'
CAPTIONED_FIGURES = '<figure><figcaption><strong>Схема</strong></figcaption><ol data-logos-block="flow"><li><strong>Узел 1</strong></li><li><b>↓</b><strong> Узел 2</strong></li></ol></figure><figure><figcaption>Сводка</figcaption><table data-logos-block="table"><tbody><tr><td>Учёт</td><td>1899</td></tr></tbody></table></figure>'
from parallel_lane_fixture import full_scale_parallel
PARALLEL = '<figure><figcaption>Путь стенда</figcaption><p><strong>Общий узел</strong></p><ol data-logos-block="flow-lanes"><li><strong>Полоса 1</strong><ol data-logos-block="flow-lane"><li><b>↓</b> <strong>Первый</strong><p>Описание</p></li><li>Второй</li></ol></li><li><ol data-logos-block="flow-lane"><li><b>↓</b> Третий</li></ol></li></ol></figure>'

RICH = '<h2 id="chapter">Церковная традиция</h2>\n<p id="call-citation">Исследование <strong>исторических материалов</strong> и <em>научных источников</em>. <a href="#chapter">К разделу</a> '+BODY_CITATION+'<sup><a href="#'+NOTE+'">[*]</a></sup></p>\n<blockquote data-logos-block="callout"><strong>Комментарий</strong><p>Краткое пояснение.</p></blockquote>\n'+PLAIN+'\n'+TABLE+'\n'+FLOW+'\n'+FIGURE+'\n'+FOOTNOTE+'\n'+CITED_NOTES

def source(page):
    page.get_by_role('button',name='HTML-исходник',exact=True).click()
    node=page.locator('#editor-body-source')
    expect(node).to_be_visible()
    value=node.input_value()
    page.get_by_role('button',name='HTML-исходник',exact=True).click()
    expect(page.locator('#editor-body')).to_be_visible()
    return value

def select_text(page,selector,start=0,end=None):
    page.locator(selector).evaluate('''(el,args)=>{el.closest('[contenteditable=true]').focus();const text=el.firstChild;const r=document.createRange();r.setStart(text,args[0]);r.setEnd(text,args[1]===null?text.length:args[1]);const s=getSelection();s.removeAllRanges();s.addRange(r)}''',[start,end])

def paste(page,html):
    page.locator('#editor-body').evaluate('''(el,html)=>{const dt=new DataTransfer();dt.setData('text/html',html);el.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}))}''',html)

def check(browser,origin,width,shots):
    draft={'publication_id':UID,'title':'Источники церковной истории','content':RICH,'version':1,'state_version':0,'status':'draft','published_version':None,'category_id':ROOT,'cover_asset_id':None,'metadata':None}
    writes=[];errors=[];external=[]
    session={'actor':UID,'deny_preview':False}
    ctx=browser.new_context(viewport={'width':width,'height':968},ignore_https_errors=True)
    def handle(route):
        req=route.request;path=urlsplit(req.url).path
        if not req.url.startswith(origin+'/'):external.append(req.url);route.abort();return
        if not path.startswith('/api/editor/'):route.continue_();return
        def reply(data,status=200):route.fulfill(status=status,json=data,headers={'Cache-Control':'no-store'})
        if path=='/api/editor/me':reply({'uid':session['actor'],'role':'admin','permissions':fixtures.PERMISSIONS})
        elif path=='/api/editor/session/password':
            session['actor']='00000000-0000-4000-8000-000000000099';route.fulfill(status=204,body='')
        elif path=='/api/editor/categories':reply({'items':fixtures.CATEGORIES})
        elif path=='/api/editor/materials':reply({'items':[dict(publication_id=UID,title=draft['title'],version=draft['version'],updated_at=fixtures.public_smoke.STAMP,status='draft')],'next_before':None})
        elif path=='/api/editor/settings/entry':reply({'enabled':False,'path':ENTRY,'version':None})
        elif path.endswith('/workflow'):reply({'publication_id':UID,'draft_version':draft['version'],'state_version':0,'workflow_version':0,'required':False,'status':'none','history':[]})
        elif path=='/api/editor/drafts/'+UID:
            if session['deny_preview'] and urlsplit(req.url).query=='view=preview':
                session['deny_preview']=False;reply({'detail':'Synthetic expired session'},401);return
            if req.method=='PUT':
                data=req.post_data_json;writes.append(deepcopy(data))
                if data['expected_version']!=draft['version']:reply({'current_version':draft['version']},409);return
                draft.update(title=data['title'],content=data['content'],version=draft['version']+1)
            reply(draft)
        elif path=='/api/editor/media':reply({'items':[{'id':i,'name':name,'mime_type':'image/png','is_public':False,'size_bytes':len(PNG)} for i,name in [(IMAGE,'Стендовая'),(NEW_IMAGE,'Новая иллюстрация')]],'next_before':None})
        elif path.startswith('/api/editor/media/') and path.endswith('/preview'):route.fulfill(status=200,content_type='image/png',body=PNG)
        elif path in ('/api/editor/users','/api/editor/audit','/api/editor/registry/collections'):reply({'items':[],'next_before':None,'next':None})
        else:reply({'detail':'Synthetic unavailable'},404)
    ctx.route('**/*',handle)
    page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(origin+ENTRY+'/drafts/'+UID)
        body=page.locator('#editor-body')
        expect(body).to_be_visible();expect(body).to_have_attribute('contenteditable','true')
        expect(body.locator('h2')).to_have_text('Церковная традиция')
        expect(body.locator('a[data-logos-citation=true]')).to_have_count(3)
        expect(body.locator('a[data-logos-citation=true]').first).to_have_attribute('href','https://example.test/article?x=1&y=2')
        expect(body.locator('#note-citation a[data-logos-citation=true]')).to_have_count(2)
        assert source(page)==RICH
        body.locator('a[data-logos-citation=true]').first.click()
        assert page.url==origin+ENTRY+'/drafts/'+UID and not external
        expect(body.locator('table')).to_be_visible();expect(body.locator('ol[data-logos-edges]')).to_have_attribute('data-logos-edges','1:2')
        expect(body.locator('strong').first).to_have_text('исторических материалов')
        expect(body.locator('figure img')).to_have_attribute('src','/api/editor/media/'+IMAGE+'/preview')
        fit=lambda: page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        assert fit()
        toolbar=page.locator('.visual-toolbar')
        height=toolbar.bounding_box()['height']
        if width>600:assert height<=48,height
        if width<=600:
            assert 44<=height<=52,height
            assert toolbar.locator('button:visible').evaluate_all('(nodes)=>nodes.every(n=>n.getBoundingClientRect().width>=44 && n.getBoundingClientRect().height>=44)')
        assert page.get_by_text('Автосохранение не публикует статью.',exact=True).count()==0
        assert page.locator('.editor-save-bar').count()==0
        if shots:
            shots.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(shots/f'visual-editor-{width}.png'))
        insert=page.get_by_role('button',name='Вставить',exact=True)
        def open_insert(label):
            insert.click()
            menu=page.get_by_role('group',name='Вставка в материал')
            expect(menu).to_be_visible();assert fit()
            menu.get_by_role('button',name=label,exact=True).click()
        insert.click();menu=page.get_by_role('group',name='Вставка в материал')
        expect(menu).to_be_visible()
        bounds=menu.bounding_box();assert bounds['y']>=0 and bounds['y']+bounds['height']<=969,bounds
        for label in ('Таблица','Вертикальная схема','Выноска','Блок из Markdown / Mermaid','Заголовок раздела','Внутренняя ссылка','Изображение','Изменить таблицу 2','Изменить схему с развилками 3'):
            expect(menu.get_by_role('button',name=label,exact=True)).to_be_visible()
        if shots:page.screenshot(path=str(shots/f'insert-menu-{width}.png'))
        page.keyboard.press('Escape');expect(menu).to_have_count(0);expect(insert).to_be_focused()
        for name,legend in [('Таблица','Таблица'),('Вертикальная схема','Вертикальная схема'),('Выноска','Выноска'),('Блок из Markdown / Mermaid','Вставка разметки'),('Заголовок раздела','Заголовок раздела'),('Внутренняя ссылка','Внутренняя ссылка'),('Изменить таблицу 2','Таблица'),('Изменить схему с развилками 3','Подписи шагов схемы')]:
            open_insert(name)
            pane=page.get_by_role('group',name=legend,exact=True)
            expect(pane).to_be_visible()
            pane.get_by_role('button',name='Отмена',exact=True).click()
            expect(pane).to_have_count(0)
            expect(insert).to_be_focused()
        def format_button(label):
            if width<=600:
                page.get_by_role('button',name='Формат',exact=True).click()
                fmt=page.get_by_role('group',name='Форматирование текста',exact=True)
                expect(fmt).to_be_visible()
                bounds=fmt.bounding_box();assert bounds['y']>=0 and bounds['y']+bounds['height']<=969,bounds
                if shots and label=='Полужирный':page.screenshot(path=str(shots/f'format-menu-{width}.png'))
                fmt.get_by_role('button',name=label,exact=True).click()
            else:page.get_by_role('button',name=label,exact=True).click()
        def format_block(value):
            if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
            page.get_by_role('combobox',name='Стиль абзаца').select_option(value)
        for tag,action in [('h3','h3'),('blockquote','blockquote')]:
            select_text(page,'#editor-body > p:nth-of-type(2)')
            format_block(action);expect(body.locator(tag).filter(has_text='Отдельный абзац для инструментов.')).to_be_visible()
            format_button('Отменить')
        for label,tag in [('Маркированный список','ul'),('Нумерованный список','ol')]:
            select_text(page,'#editor-body > p:nth-of-type(2)');format_button(label)
            expect(body.locator(tag).filter(has_text='Отдельный абзац для инструментов.')).to_be_visible()
            format_button('Отменить')
        for label,tag in [('Курсив',':is(em,i)'),('Подчёркнутый','u'),('Зачёркнутый','s'),('Нижний индекс','sub'),('Верхний индекс','sup')]:
            select_text(page,'#editor-body > p:nth-of-type(2)',0,len('Отдельный'))
            format_button(label)
            expect(body.locator('p:nth-of-type(2) '+tag).filter(has_text='Отдельный')).to_be_visible()
            format_button('Отменить')
        select_text(page,'#editor-body > p:nth-of-type(2)',0,len('Отдельный'))
        format_button('Вставить ссылку')
        link=page.locator('#visual-link-target')
        link.fill('javascript:alert(1)');expect(page.get_by_role('button',name='Вставить',exact=True).last).to_be_disabled()
        link.fill('https://example.test/unmarked');expect(page.get_by_role('button',name='Вставить',exact=True).last).to_be_disabled()
        link.fill('#chapter');page.locator('.visual-link-panel').get_by_role('button',name='Вставить',exact=True).click()
        expect(body.locator('p:nth-of-type(2) a')).to_have_attribute('href','#chapter')
        format_button('Отменить')
        print('VISUAL_TOOLBAR',width,height)
        assert source(page)==RICH
        assert draft['content']==RICH
        # Select first text in paragraph and format via actual toolbar button.
        select_text(page,'#editor-body > p:first-of-type',0,len('Исследование'))
        format_button('Полужирный')
        expect(body.locator('p :is(b,strong)').first).to_have_text('Исследование')
        changed=source(page)
        assert TABLE in changed and FLOW in changed and FOOTNOTE in changed and FIGURE in changed and '<h2 id="chapter">' in changed,changed
        format_button('Отменить');assert source(page)==RICH
        format_button('Повторить');assert source(page)==changed
        # Paste an explicit attack and valid formatting into plain paragraph.
        select_text(page,'#editor-body > p:first-of-type :is(b,strong):first-child',len('Исследование'),len('Исследование'))
        paste(page,'<strong> Вставка </strong><img src="https://invalid.test/x" onerror="window.pwned=1"><script>window.pwned=1</script><a href="javascript:window.pwned=1">Ссылка</a><svg onload="window.pwned=1"></svg>')
        value=source(page)
        assert 'Вставка' in value and 'Ссылка' in value
        assert 'javascript:' not in value and 'onerror' not in value and '<script' not in value and '<svg' not in value
        assert TABLE in value and FLOW in value and FOOTNOTE in value and FIGURE in value
        assert not page.evaluate('Boolean(window.pwned)') and not external
        assert BODY_CITATION in value and CITED_NOTES in value
        page.get_by_role('button',name='Сохранить черновик',exact=True).click()
        for _ in range(50):
            if writes:break
            page.wait_for_timeout(20)
        assert writes and writes[-1]['content']==value,writes
        expect(page.locator('.draft-save-toast')).to_contain_text('Черновик сохранён · версия')
        page.reload();expect(body).to_be_visible();assert source(page)==value
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Отменить',exact=True)).to_be_disabled()
        if width<=600:page.keyboard.press('Escape')
        # Exact visual caret -> existing footnote and media insertion mechanisms.
        selector='#editor-body > p:nth-of-type(2)'
        before_typing=source(page)
        select_text(page,selector,16,16)
        page.keyboard.insert_text(' проба')
        typed_once=source(page)
        assert before_typing!=typed_once
        select_text(page,selector,22,22)
        page.keyboard.insert_text(' далее')
        typed_twice=source(page)
        assert typed_once!=typed_twice
        select_text(page,selector,2,2)
        page.get_by_role('button',name='Сноска',exact=True).click()
        expect(page.locator('#editor-footnote')).to_be_focused()
        page.locator('#editor-footnote').fill('Новая научная сноска')
        page.get_by_role('button',name='Вставить сноску',exact=True).click()
        new_source=source(page)
        assert re.search(r'От<sup><a href="#note-[0-9a-f]{32}">\[\*\]</a></sup>дельный',new_source),new_source
        assert 'Новая научная сноска' in new_source
        page.get_by_role('button',name='Закрыть сноски',exact=True).click()
        # The local footnote is one history transaction, with both earlier
        # native typing snapshots still reachable.
        format_button('Отменить');assert page.evaluate('getSelection().anchorOffset')==2
        assert source(page)==typed_twice
        format_button('Отменить');assert source(page)==typed_once
        format_button('Отменить');assert source(page)==before_typing
        format_button('Повторить');assert source(page)==typed_once
        format_button('Повторить');assert source(page)==typed_twice
        format_button('Повторить');assert source(page)==new_source
        select_text(page,selector,1,1)
        open_insert('Изображение')
        page.get_by_role('button',name='Открыть медиатеку',exact=True).click()
        page.locator('[data-media-id="'+NEW_IMAGE+'"]').click()
        page.locator('#editor-media-alt').fill('Новая')
        page.locator('#editor-media-caption').fill('Новая подпись')
        after=page.get_by_role('button',name='Вставить после абзаца',exact=True)
        expect(after).to_be_enabled();after.click()
        page.get_by_role('tab',name='Текст',exact=True).click()
        final=source(page)
        assert re.search(r'инструментов\.</p>\s*<figure><img data-logos-editor-image="'+NEW_IMAGE+'" alt="Новая"><figcaption>Новая подпись</figcaption></figure>',final),final
        assert TABLE in final and FLOW in final and FIGURE in final and FOOTNOTE in final
        # Parent image transaction shares the same history with the preceding
        # footnote and native text. Edit and delete are separate entries.
        format_button('Отменить');assert source(page)==new_source
        format_button('Отменить');assert source(page)==typed_twice
        format_button('Повторить');assert source(page)==new_source
        format_button('Повторить');assert source(page)==final
        def choose_media():
            open_insert('Изображение')
            toggle=page.get_by_role('button',name='Открыть медиатеку',exact=True)
            if toggle.count():toggle.click()
            page.locator('[data-media-id="'+NEW_IMAGE+'"]').click()
        choose_media()
        page.locator('#editor-media-alt').fill('Изменённый альтернативный текст')
        page.get_by_role('button',name='Применить альтернативный текст',exact=True).click()
        page.get_by_role('tab',name='Текст',exact=True).click()
        image_edited=source(page);assert 'Изменённый альтернативный текст' in image_edited
        format_button('Отменить');assert source(page)==final
        format_button('Повторить');assert source(page)==image_edited
        choose_media()
        page.get_by_role('button',name='Убрать из черновика',exact=True).click()
        page.get_by_role('tab',name='Текст',exact=True).click()
        image_removed=source(page);assert NEW_IMAGE not in image_removed
        format_button('Отменить');assert source(page)==image_edited
        format_button('Повторить');assert source(page)==image_removed
        format_button('Отменить');assert source(page)==image_edited
        # Divergent structured insertion invalidates redo, but its own undo
        # and earlier typing/footnote/image entries remain available.
        open_insert('Таблица')
        pane=page.get_by_role('group',name='Таблица',exact=True)
        for label,text in [('Заголовок столбца 1','Новый источник'),('Заголовок столбца 2','Год'),('Строка 1, столбец 1','Издание'),('Строка 1, столбец 2','1900')]:
            pane.get_by_label(label,exact=True).fill(text)
        pane.get_by_role('button',name='Вставить блок в материал',exact=True).click()
        table_inserted=source(page);assert 'Новый источник' in table_inserted and table_inserted.count('data-logos-block="table"')==2
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Повторить',exact=True)).to_be_disabled()
        if width<=600:page.keyboard.press('Escape')
        format_button('Отменить');assert source(page)==image_edited
        format_button('Отменить');assert source(page)==final
        format_button('Повторить');assert source(page)==image_edited
        format_button('Повторить');assert source(page)==table_inserted
        open_insert('Изменить таблицу 4')
        pane=page.get_by_role('group',name='Таблица',exact=True)
        pane.get_by_label('Заголовок столбца 1',exact=True).fill('Изменённый источник')
        pane.get_by_role('button',name='Применить изменения блока',exact=True).click()
        table_edited=source(page);assert 'Изменённый источник' in table_edited
        format_button('Отменить');assert source(page)==table_inserted
        format_button('Повторить');assert source(page)==table_edited
        final=table_edited
        # Invalid source remains dirty/inert and cannot trigger autosave or
        # manual save, even when viewing the visual surface again.
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        raw=page.locator('#editor-body-source')
        bad=final+'<img src="https://invalid.test/x" onerror="window.pwned=1"><script>window.pwned=1</script>'
        raw.fill(bad)
        expect(page.get_by_role('button',name='Сохранить черновик',exact=True)).to_be_disabled()
        expect(page.get_by_role('alert').filter(has_text='HTML содержит')).to_be_visible()
        count=len(writes)
        page.wait_for_timeout(1600)
        assert len(writes)==count
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        expect(body).to_have_attribute('contenteditable','false')
        assert not page.evaluate('Boolean(window.pwned)') and not external
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        expect(raw).to_have_value(bad)
        raw.fill(final)
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        expect(body).to_have_attribute('contenteditable','true')
        # Correcting invalid raw source must not leave the unsafe intermediate
        # buffer reachable via visual undo (there is no bypass of save validation).
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Отменить',exact=True)).to_be_disabled()
        if width<=600:page.keyboard.press('Escape')
        # An authoritative reset is not a local transaction even when the
        # server snapshot contains byte-identical HTML.
        select_text(page,selector,1,1);page.keyboard.insert_text(' Возврат')
        authoritative=source(page)
        draft.update(content=authoritative,version=draft['version']+1)
        page.get_by_role('button',name='Сохранить черновик',exact=True).click()
        page.get_by_role('button',name='Посмотреть версию сервера',exact=True).click()
        page.once('dialog',lambda dialog:dialog.accept())
        page.get_by_role('button',name='Отбросить мои правки',exact=True).click()
        assert source(page)==authoritative
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Отменить',exact=True)).to_be_disabled()
        expect(page.get_by_role('button',name='Повторить',exact=True)).to_be_disabled()
        if width<=600:page.keyboard.press('Escape')
        # An own confirmed save keeps local history. A real auth 401 then
        # login as another fixture actor is a hard boundary even when the
        # same article/HTML is returned by the authority.
        select_text(page,selector,1,1);page.keyboard.insert_text(' Новая правка')
        own_saved=source(page)
        page.get_by_role('button',name='Сохранить черновик',exact=True).click()
        expect(page.get_by_role('button',name='Предпросмотр статьи',exact=True)).to_be_enabled()
        assert draft['content']==own_saved
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Отменить',exact=True)).to_be_enabled()
        if width<=600:page.keyboard.press('Escape')
        session['deny_preview']=True
        page.get_by_role('button',name='Предпросмотр статьи',exact=True).click()
        expect(page.locator('#editor-login')).to_be_visible()
        page.locator('#editor-login').fill('synthetic-other')
        page.locator('#editor-password').fill('fixture-only')
        page.get_by_role('button',name='Войти',exact=True).click()
        page.get_by_role('tab',name='Текст',exact=True).click()
        expect(body).to_have_attribute('contenteditable','true')
        assert source(page)==own_saved
        if width<=600:page.get_by_role('button',name='Формат',exact=True).click()
        expect(page.get_by_role('button',name='Отменить',exact=True)).to_be_disabled()
        expect(page.get_by_role('button',name='Повторить',exact=True)).to_be_disabled()
        if width<=600:page.keyboard.press('Escape')
        # Marked citations survive actual typing, footnote/body edits, undo and save.
        assert BODY_CITATION in own_saved and CITED_NOTES in own_saved
        note_selector='#editor-body #note-citation'
        select_text(page,note_selector,0,0)
        page.keyboard.insert_text('Добавлено. ')
        note_edited=source(page)
        assert 'Добавлено. Примечание' in note_edited and BODY_CITATION in note_edited
        assert all(x in note_edited for x in ('https://example.test/first','https://example.test/second','href="#call-citation"'))
        format_button('Отменить');assert source(page)==own_saved
        format_button('Повторить');assert source(page)==note_edited
        # Explicit validated pasted citation: passive, only allowed attributes survive.
        select_text(page,selector,1,1)
        paste(page,'<a data-logos-citation="true" href="https://example.test/pasted" target="_blank" onclick="window.pwned=1" rel="noopener noreferrer">Цитата</a>')
        expect(body.locator('a[href="https://example.test/pasted"]')).to_have_attribute('data-logos-citation','true')
        assert body.locator('a[href="https://example.test/pasted"]').get_attribute('target') is None
        assert body.locator('a[href="https://example.test/pasted"]').get_attribute('onclick') is None
        # Hostile links may keep inert text, never an externally clickable URL/marker.
        bad_citations = [
            '<a href="https://example.test/unmarked">Без отметки</a>',
            '<a data-logos-citation="false" href="https://example.test/false">Отметка false</a>',
            '<a data-logos-citation="true" href="http://example.test/">HTTP</a>',
            '<a data-logos-citation="true" href="//example.test/">Относительная</a>',
            '<a data-logos-citation="true" href="javascript:window.pwned=1">Скрипт</a>',
            '<a data-logos-citation="true" href="https://user:pass@example.test/">Реквизиты</a>',
            '<a data-logos-citation="true" href="https://example.test:wrong/">Порт</a>',
            '<a data-logos-citation="true" href="https://example.test/a%0d%0a">Управляющие</a>',
            '<a data-logos-citation="true" href="https://exa%6dple.test/">Кодированный хост</a>',
            '<a data-logos-citation="true" href="https://example.test/\\b">Обратный слеш</a>',
            '<a data-logos-citation="true" href="https://example.test/\u200bghost">Невидимый символ</a>',
            '<a data-logos-citation="true" href="https://example.test/a b">Пробел</a>',
            '<a data-logos-citation="true" href="https://">Нет хоста</a>',
            '<a data-logos-citation="true" href="https://example.test/'+('a'*2048)+'">Длина</a>',
            '<a data-logos-citation="true" data-logos-citation="true" href="https://example.test/duplicate">Дубль отметки</a>',
            '<a data-logos-citation="true" href="https://example.test/first-duplicate" href="https://example.test/second-duplicate">Дубль ссылки</a>',
            '<img data-logos-citation="true" src="https://example.test/image.png" alt="Внешняя картинка">',
            '<iframe data-logos-citation="true" src="https://example.test/frame">Внешний объект</iframe>'
        ]
        for malformed in bad_citations:
            # Select an actual text boundary before each paste, not a protected link.
            select_text(page,selector,0,0)
            paste(page,malformed)
            expect(body.locator('a[data-logos-citation=true]')).to_have_count(4)
        all_marked=body.locator('a[data-logos-citation=true]').evaluate_all('(nodes)=>nodes.map(n=>n.getAttribute("href"))')
        assert sorted(all_marked)==sorted(['https://example.test/article?x=1&y=2','https://example.test/first','https://example.test/second','https://example.test/pasted']),all_marked
        assert not page.evaluate('Boolean(window.pwned)') and not external
        safe=source(page)
        # Raw unsafe source cannot save until corrected, including duplicate attrs lost by DOM parsing.
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        raw=page.locator('#editor-body-source')
        for malformed in bad_citations:
            raw.fill(safe+'<p>'+malformed+'</p>')
            expect(page.get_by_role('button',name='Сохранить черновик',exact=True)).to_be_disabled()
            expect(page.get_by_role('alert').filter(has_text='HTML содержит')).to_be_visible()
        for malformed in (PARALLEL.replace('data-logos-block="flow-lanes"','data-logos-block="flow-lanes" data-logos-block="flow"'),
                          PARALLEL.replace('<li><ol data-logos-block="flow-lane"><li><b>↓</b> Третий</li></ol></li>',''),
                          PARALLEL.replace('<li>Второй</li>','<li><ul><li>Второй</li></ul></li>'),
                          PARALLEL.replace('<b>↓</b>','<b>Не стрелка</b>',1)):
            raw.fill(safe+'\n'+malformed)
            expect(page.get_by_role('button',name='Сохранить черновик',exact=True)).to_be_disabled()
            expect(page.get_by_role('alert').filter(has_text='HTML содержит')).to_be_visible()
        raw.fill(safe+'\n'+CAPTIONED_FIGURES+'\n'+PARALLEL+'\n'+full_scale_parallel())
        page.get_by_role('button',name='HTML-исходник',exact=True).click()
        expect(body).to_have_attribute('contenteditable','true')
        expect(body.get_by_role('figure',name='Схема',exact=True)).to_be_visible()
        expect(body.locator('ol[data-logos-block=flow-lanes]')).to_have_count(4)
        assert body.locator('ol[data-logos-block=flow-lanes]').evaluate_all("nodes=>nodes.every(e=>e.getAttribute('contenteditable')==='false')")
        expect(body.locator('ol[data-logos-block=flow-lane]')).to_have_count(9)
        select_text(page,selector,0,0);page.keyboard.insert_text('Финал ')
        citation_final=source(page)
        assert CAPTIONED_FIGURES in citation_final and BODY_CITATION in citation_final and PARALLEL in citation_final and full_scale_parallel() in citation_final
        format_button('Отменить');assert source(page)==safe+'\n'+CAPTIONED_FIGURES+'\n'+PARALLEL+'\n'+full_scale_parallel()
        format_button('Повторить');assert source(page)==citation_final
        page.get_by_role('button',name='Сохранить черновик',exact=True).click()
        expect(page.get_by_role('button',name='Предпросмотр статьи',exact=True)).to_be_enabled()
        assert draft['content']==citation_final and writes[-1]['content']==citation_final
        page.reload();expect(body).to_have_attribute('contenteditable','true');assert source(page)==citation_final
        assert not external and not errors,(external,errors)
        print(f'PASS citations width={width}: marked body+note URLs, note edit/undo, passive paste, 18 malformed links and embeddings, raw barrier, captioned figures, save/reload; no external request')
        print(f'PASS visual editor width={width}: exact untouched HTML, rich blocks stable, toolbar, undo/redo, malicious paste, save/reload; no pageerrors/external requests')
        print(f'PASS R01 history width={width}: footnote + two native edits, caret, image insert/alt/remove, table insert/edit, divergent redo, own-save retention, same-HTML authoritative reset, 401/account switch, invalid source barrier')
    finally:ctx.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dist',type=Path,required=True);parser.add_argument('--port',type=int,default=19473);parser.add_argument('--screenshots',type=Path);parser.add_argument('--chromium-executable')
    args=parser.parse_args();dist=args.dist.resolve(strict=True);origin=f'https://127.0.0.1:{args.port}'
    with TemporaryDirectory(prefix='logos-visual-editor-') as work:
        cert,key=str(Path(work)/'cert.pem'),str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1','-keyout',key,'-out',cert],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(('127.0.0.1',args.port),fixtures.public_smoke.make_handler(dist,origin,[],editor_entry=ENTRY)) as server:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.load_cert_chain(cert,key);server.socket=tls.wrap_socket(server.socket,server_side=True);thread=Thread(target=server.serve_forever);thread.start()
            try:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(**({'executable_path':args.chromium_executable} if args.chromium_executable else {}))
                    try:
                        for width in (1151,390,320,1280):check(browser,origin,width,args.screenshots)
                    finally:browser.close()
            finally:server.shutdown();thread.join()

if __name__=='__main__':main()
