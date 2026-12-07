import test from 'node:test';
import assert from 'node:assert/strict';
import {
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
