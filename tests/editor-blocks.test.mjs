import test from 'node:test';
import assert from 'node:assert/strict';
import {
    DRAFT_IMAGE_PLACEMENT_LIMIT,
    changeDraftFootnote,
    draftFootnotes,
    draftArticleOptions,
    draftNavigationBlock,
    draftSectionOptions,
    draftImageAlt,
    draftImageCaption,
    draftImagePairAction,
    toggleDraftImagePair,
    draftImageBlock,
    draftImageCount,
    draftImageLimitReached,
    draftImageParagraphEnd,
    hasDraftImage,
    insertDraftFootnote,
    footnoteSourceUrl,
    removeDraftImage,
    updateDraftImageAlt,
    updateDraftImageCaption,
    editableBlockHtml,
    findEditableBlocks,
    flowGraphTargets,
    readBlockSource
} from '../src/domain/editor-blocks.mjs';

test('Таблица и выноска снова открываются для редактирования без потери текста', () => {
    const source = '| Этап | Ответ |\n| --- | --- |\n| А \\| Б | < текст |';
    const table = readBlockSource(source);
    const note = readBlockSource('> [!NOTE] Важно\n> А & Б');
    assert.deepEqual(table.rows[1], ['А | Б', '< текст']);
    const saved = editableBlockHtml(table) + '\n' + editableBlockHtml(note);
    assert.ok(saved.includes('&lt; текст'));
    const [storedTable, storedNote] = findEditableBlocks(saved);
    assert.deepEqual(storedTable.rows, table.rows);
    assert.equal(storedNote.value, note.value);
    assert.equal(storedNote.title, note.title);
});

test('Линейный Mermaid даёт обычные карточки; неизвестный синтаксис не изменяет статью', () => {
    const code = '```mermaid\nflowchart TD\nA[Первый] --> B[Второй]\n```';
    assert.deepEqual(
        readBlockSource(code).steps.map(({ title }) => title),
        ['Первый', 'Второй']
    );
    assert.ok(editableBlockHtml(readBlockSource(code)).includes('data-logos-block="flow"'));
    assert.equal(readBlockSource(code.replace('TD', 'LR')), null);
    assert.equal(readBlockSource(code.replace('B[Второй]', 'A[Второй]')), null);
    assert.equal(readBlockSource('<p>произвольная разметка</p>'), null);
});

test('Закрытое изображение хранит только ID и безопасный alt, удаление не меняет остальной текст', () => {
    const uid = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc1';
    const image = draftImageBlock(uid, '"Кавычки" <схема> & знак');
    assert.equal(
        image,
        '<img data-logos-editor-image="5b82b7bf-0463-4f27-9c38-31cffc8dfcc1" alt="&quot;Кавычки&quot; &lt;схема&gt; &amp; знак">'
    );
    const text = '<p>До</p>\n' + image + '\n<p>После</p>';
    assert.equal(hasDraftImage(text, uid), true);
    assert.equal(draftImageCount(text), 1);
    assert.equal(draftImageCount('<img src="diagram.png" alt="схема">'), 0);
    assert.equal(removeDraftImage(text, uid), '<p>До</p>\n\n<p>После</p>');
    assert.equal(draftImageBlock(uid, 'ю'.repeat(301)), null);
    assert.equal(draftImageBlock('not-an-id', ''), null);
});

test('Место иллюстрации вычисляется только после целого абзаца вне составных блоков', () => {
    const html = '<p>А <em>вместе</em></p><table><tr><td><p>Таблица</p></td></tr></table><p>Б</p>';
    assert.equal(draftImageParagraphEnd(html, html.indexOf('вместе')), html.indexOf('<table>'));
    assert.equal(draftImageParagraphEnd(html, html.indexOf('Таблица')), null);
    assert.equal(draftImageParagraphEnd(html, html.indexOf('Б')), html.length);
    assert.equal(draftImageParagraphEnd('<p>Незакрытый', 4), null);
    assert.equal(draftImageParagraphEnd('<p>А</p>\n<pre>Код</pre>', 14), null);
    const plain = 'Первый абзац\nвторая строка\n\nВторой абзац';
    assert.equal(draftImageParagraphEnd(plain, plain.indexOf('вторая')), plain.indexOf('\n\n'));
    assert.equal(draftImageParagraphEnd(plain, plain.indexOf('Второй')), plain.length);
    assert.equal(draftImageParagraphEnd('```js\nconst x = 1;\n```', 8), null);
});

test('Лимит черновика учитывает каждую вставку, включая повтор одного изображения', () => {
    const image = draftImageBlock('5b82b7bf-0463-4f27-9c38-31cffc8dfcc1', 'Иллюстрация');
    assert.equal(DRAFT_IMAGE_PLACEMENT_LIMIT, 48);
    assert.equal(draftImageLimitReached(image.repeat(40)), false);
    assert.equal(draftImageLimitReached(image.repeat(47)), false);
    assert.equal(draftImageLimitReached(image.repeat(48)), true);
    assert.equal(draftImageLimitReached(image.repeat(49)), true);
});

test('Alt редактируется на прежнем месте без замены других изображений', () => {
    const id = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc1';
    const other = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc2';
    const image = draftImageBlock(id, 'А & Б');
    const before =
        '<p>До</p>\n' + image + '\n' + draftImageBlock(other, 'Другое') + '\n<p>После</p>';
    const edited = updateDraftImageAlt(before, id, '<«Текст»> & "цитата"');
    assert.equal(edited, before.replace(image, draftImageBlock(id, '<«Текст»> & "цитата"')));
    assert.equal(draftImageAlt(edited, id), '<«Текст»> & "цитата"');
    assert.equal(draftImageAlt(edited, other), 'Другое');
    assert.equal(draftImageAlt(edited, 'absent'), null);
    assert.equal(updateDraftImageAlt(edited, id, 'а'.repeat(301)), edited);
    assert.equal(draftImageAlt(updateDraftImageAlt(edited, id, ''), id), '');
});

test('Редактор вставляет заголовки с якорями и внутренние ссылки', () => {
    const heading = draftNavigationBlock('heading', 'Глава <1> & итог', 'chapter-1', '');
    assert.equal(heading, '<h2 id="chapter-1">Глава &lt;1&gt; &amp; итог</h2>');
    assert.deepEqual(draftSectionOptions(heading + heading), [
        { id: 'chapter-1', title: 'Глава <1> & итог' }
    ]);
    assert.equal(
        draftNavigationBlock('link', 'К главе', '#chapter-1', heading),
        '<p><a href="#chapter-1">К главе</a></p>'
    );
    assert.equal(
        draftNavigationBlock('link', 'Вторая & статья', '/catalog/history/second', heading),
        '<p><a href="/catalog/history/second">Вторая &amp; статья</a></p>'
    );
    assert.equal(draftNavigationBlock('heading', 'Повтор', 'chapter-1', heading), null);
    assert.equal(draftNavigationBlock('heading', 'Неверный якорь', 'Глава 1', heading), null);
    for (const target of [
        '#absent',
        '/catalog/history/second#chapter',
        '/catalog/history/second?q=1',
        '/editor',
        'https://other.test'
    ])
        assert.equal(draftNavigationBlock('link', 'Текст', target, heading), null);
});

test('Выбор другой статьи использует только допустимые уникальные пути каталога', () => {
    const category = { slug: 'public-section', title: 'Публичный раздел' };
    const publication = { title: '  Статья & примечание ', slug: 'one-article', category };
    assert.deepEqual(
        draftArticleOptions([
            publication,
            { ...publication, title: 'Дубль' },
            { ...publication, category: null },
            { ...publication, slug: '../draft' },
            { ...publication, slug: 'a'.repeat(250) },
            { ...publication, title: ' ' }
        ]),
        [
            {
                path: '/catalog/public-section/one-article',
                title: 'Статья & примечание',
                category: 'Публичный раздел'
            }
        ]
    );
    assert.deepEqual(draftArticleOptions(null), []);
});

test('Подпись независима от alt: редактирование, очистка и удаление сохраняют соседние блоки', () => {
    const id = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc1';
    const alt = 'Описание & схема';
    const image = draftImageBlock(id, alt);
    const source = '<p>До</p>' + image + '<p>После</p>';
    const caption = 'Рис. 3. <Линия> & «связь»';
    const withCaption = updateDraftImageCaption(source, id, caption);
    assert.equal(
        withCaption,
        source.replace(
            image,
            '<figure>' +
                image +
                '<figcaption>Рис. 3. &lt;Линия&gt; &amp; «связь»</figcaption></figure>'
        )
    );
    assert.equal(draftImageCaption(withCaption, id), caption);
    const editAlt = updateDraftImageAlt(withCaption, id, 'Другое описание');
    assert.equal(draftImageCaption(editAlt, id), caption);
    assert.equal(draftImageAlt(editAlt, id), 'Другое описание');
    assert.equal(updateDraftImageCaption(withCaption, id, '   '), source);
    assert.equal(removeDraftImage(withCaption, id), '<p>До</p><p>После</p>');
    assert.equal(updateDraftImageCaption(source, id, 'я'.repeat(501)), source);
    assert.equal(draftImageBlock(id, alt, 'a\nb'), null);
    const max = '&'.repeat(500);
    assert.equal(draftImageCaption(draftImageBlock(id, alt, max), id), max);
});

test('Повторные и вручную собранные иллюстрации не редактируются неоднозначно', () => {
    const id = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc1';
    const image = draftImageBlock(id, 'описание');
    for (const source of [
        image + image,
        image + "<img alt='' data-logos-editor-image='" + id.toUpperCase() + "'>",
        '<figure class="manual">' + image + '<figcaption>Ручная подпись</figcaption></figure>',
        '<figure>' + image + '<figcaption><em>Составная подпись</em></figcaption></figure>'
    ]) {
        assert.equal(draftImageCaption(source, id), null);
        assert.equal(updateDraftImageCaption(source, id, 'Новая подпись'), source);
    }
});

test('Развилка Mermaid сохраняет обе ветви и схождение в порядке шагов', () => {
    const source =
        '\x60\x60\x60mermaid\nflowchart TD\nA[Начало] --> B[А & Б]\nA --> C[Второй путь]\nB --> D[Финиш]\nC --> D\n\x60\x60\x60';
    assert.equal(readBlockSource(source), null);
    const graph = readBlockSource(source, { allowBranching: true });
    assert.equal(graph.kind, 'flowGraph');
    const html = editableBlockHtml(graph);
    assert.match(html, /data-logos-edges="1:2,1:3,2:4,3:4"/);
    assert.match(html, /А &amp; Б/);
    assert.deepEqual(flowGraphTargets('1:2,1:3,2:4,3:4', 4), [[2, 3], [4], [4], []]);
});

test('Некорректная нумерация не становится схемой', () => {
    for (const raw of [
        null,
        '1:2,3:4',
        '1:2,1:2,1:3,1:4',
        '1:2,2:1,1:3,1:4',
        '1:5',
        '01:2',
        '1:2,1:3,1:4\n'
    ]) {
        assert.equal(flowGraphTargets(raw, 4), null, String(raw));
    }
});

test('Подписи сохранённых шагов можно править, не меняя переходы', () => {
    const source =
        '<ol data-logos-block="flow-graph" data-logos-edges="1:2,1:3,2:4,3:4">\n' +
        ['Начало', 'А &amp; Б', 'Второй путь', 'Финиш']
            .map(title => '<li><strong>' + title + '</strong></li>')
            .join('\n') +
        '\n</ol>';
    const prefix = editableBlockHtml({ kind: 'callout', title: 'Вводная', value: 'Сохраняется' });
    const suffix = '<p>Остальной текст</p>';
    const content = prefix + '\n' + source + '\n' + suffix;
    const [callout, graph] = findEditableBlocks(content);
    assert.equal(callout.kind, 'callout');
    assert.equal(graph.start, prefix.length + 1);
    assert.equal(graph.nodes[1].title, 'А & Б');
    assert.equal(editableBlockHtml(graph), source);
    graph.nodes[1].title = 'Новая & подпись';
    const html = editableBlockHtml(graph);
    assert.equal(html, source.replace('А &amp; Б', 'Новая &amp; подпись'));
    assert.equal(content.slice(graph.start + graph.source.length), '\n' + suffix);
    assert.deepEqual(findEditableBlocks(source.replace('2:4,3:4', '2:2')), []);
});

test('Редактор не перезаписывает якоря абзаца и сноски заголовком', () => {
    const body = [
        '<P lang="ru" ID=call-first>Текст</P>',
        "<ol><li data-extra='a > b' id='note-first'>Источник</li></ol>",
        '<h2 class="chapter" id="existing">Раздел</h2>',
        '<!-- <p id="comment-only"> -->',
        '<p title="не якорь: id=attribute-only">Абзац</p>'
    ].join('');
    for (const id of ['call-first', 'note-first', 'existing'])
        assert.equal(draftNavigationBlock('heading', 'Новый', id, body), null);
    for (const id of ['fresh', 'comment-only', 'attribute-only'])
        assert.equal(
            draftNavigationBlock('heading', 'Новый', id, body),
            '<h2 id="' + id + '">Новый</h2>'
        );
    assert.equal(draftNavigationBlock('link', 'К сноске', '#note-first', body), null);
});

test('Пара сохраняет позиции, две независимые подписи и лимит вставок', () => {
    const a = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc1';
    const b = '5b82b7bf-0463-4f27-9c38-31cffc8dfcc2';
    const left = draftImageBlock(a, 'Схема A', 'Левая & часть');
    const right = draftImageBlock(b, 'Схема B');
    const from = '<p>До</p>\n\n' + left + '\n\n' + right + '\n\n<p>После</p>';
    assert.equal(draftImagePairAction(from, a), 'pair');
    const result = toggleDraftImagePair(from, a);
    assert.match(result, /<p>До<\/p>\n\n<figure>\n<figure>/);
    assert.equal(draftImagePairAction(result, b), 'split');
    assert.equal(draftImageCount(result), 2);
    assert.equal(draftImageCaption(result, a), 'Левая & часть');
    assert.equal(draftImageCaption(result, b), '');
    assert.equal(toggleDraftImagePair(result, b), from);
    const edited = updateDraftImageCaption(result, b, '<Вторая>');
    assert.equal(draftImageCaption(edited, b), '<Вторая>');
    assert.equal(draftImagePairAction(updateDraftImageCaption(edited, b, ''), a), 'split');
    assert.equal(removeDraftImage(result, a), '<p>До</p>\n\n' + right + '\n\n<p>После</p>');
    assert.equal(draftImageAlt(updateDraftImageAlt(result, b, 'Другое'), b), 'Другое');

    for (const unsafe of [
        '<pre>' + left + right + '</pre>',
        '<!-- ' + left + right + ' -->',
        left + '<p>Разделяющий текст</p>' + right,
        left + right + left,
        left + right + right,
        left + '<figure class="manual">' + right + '</figure>'
    ]) {
        assert.equal(draftImagePairAction(unsafe, a), null);
        assert.equal(toggleDraftImagePair(unsafe, a), unsafe);
    }
});

test('The footnote keeps a stable reference and never changes adjacent markup', () => {
    const source = '<h2 id="first">Intro</h2><p>One &amp; two <em>three</em>.</p>';
    const id = 'note-' + 'd'.repeat(32);
    const offset = source.indexOf(' &amp;');
    const result = insertDraftFootnote(source, offset, id, ' Довод <источник> & проверка ');
    const marker = '<sup><a href="#' + id + '">[*]</a></sup>';
    assert.equal(
        result.content,
        source.slice(0, offset) +
            marker +
            source.slice(offset) +
            '\n\n<p id="' +
            id +
            '">Довод &lt;источник&gt; &amp; проверка</p>'
    );
    assert.equal(result.caret, offset + marker.length);
    assert.equal(insertDraftFootnote(source, source.indexOf('&amp;') + 3, id, 'Text'), null);
    assert.equal(insertDraftFootnote(source, source.indexOf('<em>') + 2, id, 'Text'), null);
    assert.equal(insertDraftFootnote(source, source.indexOf('three') + 1, id, 'Text'), null);
    assert.equal(insertDraftFootnote(source, source.indexOf('Intro'), id, 'Text'), null);
    assert.equal(insertDraftFootnote(result.content, offset, id, 'Other'), null);
    assert.equal(insertDraftFootnote(source, offset, id, ' '), null);
    assert.equal(
        insertDraftFootnote('Simple text', 6, id, 'Valid').content.startsWith(
            '<p>Simple' + marker + ' text</p>'
        ),
        true
    );
});

test('Сноска принимает HTTPS-источник, но не активную разметку или реквизиты', () => {
    const id = 'note-' + 'a'.repeat(32);
    const href = 'https://example.test/item?a=1&b=2#p';
    assert.equal(footnoteSourceUrl(href), href);
    assert.match(
        insertDraftFootnote('<p>Example</p>', 9, id, 'Section 4', href).content,
        /<br>https:\/\/example.test\/item\?a=1&amp;b=2#p<\/p>$/
    );
    for (const value of [
        'http://example.test/',
        'javascript:doThing()',
        'https://u:p@example.test/',
        'https://example.test/a b',
        '//example.test',
        'https://example.test/' + 'а'.repeat(100)
    ]) {
        assert.equal(footnoteSourceUrl(value), null);
        assert.equal(insertDraftFootnote('<p>Example</p>', 9, id, 'Section 4', value), null);
    }
});

test('Сохранённая сноска правится по ID и удаляет только свои отметки', () => {
    const a = 'note-' + 'a'.repeat(32);
    const b = 'note-' + 'b'.repeat(32);
    const reference = id => '<sup><a href="#' + id + '">[*]</a></sup>';
    const fakeCode = '<pre>&lt;sup&gt;показать разметку&lt;/sup&gt;</pre>';
    const unrelated = '<p id="bibliography">Библиография</p>';
    const src =
        '<p>Сначала' +
        reference(b) +
        '</p><p>Затем' +
        reference(a) +
        reference(b) +
        '</p>' +
        fakeCode +
        '<p id="' +
        a +
        '">А</p><p id="' +
        b +
        '">Б</p>' +
        unrelated;
    assert.deepEqual(
        draftFootnotes(src).map(({ id, number }) => [id, number]),
        [
            [b, 1],
            [a, 2]
        ]
    );
    const changed = changeDraftFootnote(src, b, 'Правка & новое', 'https://example.test/a?b=1&c=2');
    assert.equal(
        changed.content,
        src.replace('>Б</p>', '>Правка &amp; новое<br>https://example.test/a?b=1&amp;c=2</p>')
    );
    assert.equal(changed.caret, src.indexOf(reference(b)));
    const removed = changeDraftFootnote(changed.content, b, '', '', true);
    assert.equal(
        removed.content,
        src.replaceAll(reference(b), '').replace('<p id="' + b + '">Б</p>', '')
    );
    assert.deepEqual(
        draftFootnotes(removed.content).map(({ id, number }) => [id, number]),
        [[a, 1]]
    );
    assert.equal(
        changeDraftFootnote(src + '<p id="' + b + '"><strong>Дубль</strong></p>', b, 'тест'),
        null
    );
    assert.equal(changeDraftFootnote(src, b, 'текст', 'javascript:foo()'), null);
});
