import test from 'node:test';
import assert from 'node:assert/strict';
import {
    draftImageBlock,
    draftImageCount,
    hasDraftImage,
    removeDraftImage,
    editableBlockHtml,
    findEditableBlocks,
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
