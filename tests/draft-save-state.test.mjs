import test from 'node:test';
import assert from 'node:assert/strict';
import {
    draftNeedsExitWarning,
    draftDiffersFromServer,
    draftWriteMatches,
    draftSavePayload,
    remainingCoverIntent
} from '../src/domain/draft-save-state.mjs';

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

test('Подтверждение записи требует точной версии, нормализованного заголовка и текста', () => {
    const previous = { version: 0, title: 'Заголовок', content: 'A' };
    const submitted = { expected_version: 0, title: '\u0085 Заголовок \u00a0', content: 'B' };
    const committed = { version: 1, title: 'Заголовок', content: 'B' };
    assert.equal(draftWriteMatches(committed, submitted, previous), true);
    assert.equal(draftWriteMatches({ ...committed, version: 0 }, submitted, previous), false);
    assert.equal(draftWriteMatches({ ...committed, version: 2 }, submitted, previous), false);
    assert.equal(draftWriteMatches({ ...committed, title: 'Другое' }, submitted, previous), false);
    assert.equal(draftWriteMatches({ ...committed, content: 'C' }, submitted, previous), false);
    assert.equal(draftWriteMatches(previous, { ...submitted, content: 'A' }, previous), true);
});

test('Неподтверждённая замена и удаление обложки остаются в повторной записи с новым текстом', () => {
    const old = { version: 4, title: 'Заголовок', content: 'A', cover_asset_id: 'old' };
    for (const id of ['new', null]) {
        const intent = { id };
        const submitted = draftSavePayload(old, old.title, old.content, intent);
        assert.equal(submitted.cover_asset_id, id);
        assert.equal(draftWriteMatches(old, submitted, old), false);
        assert.equal(remainingCoverIntent(intent, submitted, old), intent);
        assert.deepEqual(draftSavePayload(old, 'Новый заголовок', 'B', intent), {
            expected_version: 4,
            title: 'Новый заголовок',
            content: 'B',
            cover_asset_id: id
        });
        const committed = { ...old, version: 5, cover_asset_id: id };
        assert.equal(draftWriteMatches(committed, submitted, old), true);
        assert.equal(remainingCoverIntent(intent, submitted, committed), null);
        assert.equal(
            draftDiffersFromServer(
                old.title,
                old.content,
                { ...old, version: 5, cover_asset_id: 'other' },
                intent
            ),
            true
        );
        assert.equal(draftWriteMatches({ ...committed, version: 4 }, submitted, old), false);
    }
    assert.equal(
        Object.hasOwn(draftSavePayload(old, old.title, old.content), 'cover_asset_id'),
        false
    );
});
