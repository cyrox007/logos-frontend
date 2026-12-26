import test from 'node:test';
import assert from 'node:assert/strict';
import { draftNeedsExitWarning, draftDiffersFromServer } from '../src/domain/draft-save-state.mjs';

const clean = {
    dirty: false,
    saving: false,
    uncertainSave: null,
    conflict: null,
    flowEditing: false,
    articleBlockEditing: false
};

test('Возврат к A после потерянной записи B не разрешает выход при серверной версии C', () => {
    assert.equal(draftNeedsExitWarning(clean), false);
    assert.equal(draftNeedsExitWarning({ ...clean, uncertainSave: { expected_version: 0 } }), true);
    assert.equal(draftNeedsExitWarning({ ...clean, conflict: 1 }), true);
    assert.equal(draftNeedsExitWarning({ ...clean, conflict: 0 }), true);
    assert.equal(
        draftDiffersFromServer('Заголовок', 'A', { title: 'Заголовок', content: 'C' }),
        true
    );
    assert.equal(draftDiffersFromServer('Заголовок', 'A', null), true);
    assert.equal(
        draftDiffersFromServer('Заголовок', 'A', { title: 'Заголовок', content: 'A' }),
        false
    );
});

test('Незавершённое обычное редактирование сохраняет предупреждение о выходе', () => {
    for (const key of ['dirty', 'saving', 'flowEditing', 'articleBlockEditing'])
        assert.equal(draftNeedsExitWarning({ ...clean, [key]: true }), true);
});
