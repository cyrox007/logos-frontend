import { test } from 'node:test';
import assert from 'node:assert/strict';
import { initialDraftPayload, confirmedInitialDraft } from '../src/domain/editor-initial-draft.mjs';
const uid = '00000000-0000-4000-8000-000000000101';
const metadata = { abstract: 'Стенд', author_ids: [] };
const payload = initialDraftPayload({
    uid,
    title: ' Статья ',
    slug: 'article',
    content: '<p>Текст</p>',
    metadata
});
const response = {
    publication_id: uid,
    version: 1,
    state_version: 0,
    status: 'draft',
    published_version: null,
    cover_asset_id: null,
    title: 'Статья',
    content: '<p>Текст</p>',
    category_id: null,
    metadata: { abstract: 'Стенд', authors: [] }
};
test('first-save payload preserves exact initial data across retry without mutable references', () => {
    assert.deepEqual(payload, {
        uid,
        title: 'Статья',
        slug: 'article',
        content: '<p>Текст</p>',
        metadata: { abstract: 'Стенд', author_ids: [] }
    });
    metadata.abstract = 'Новая правка';
    assert.equal(payload.metadata.abstract, 'Стенд');
    assert.equal(
        'metadata' in initialDraftPayload({ uid, title: 'А', slug: 'a', content: '' }),
        false
    );
});
test('first-save confirmation accepts only exact atomic v1 and same UID/content/category', () => {
    assert.equal(confirmedInitialDraft(201, response, payload), true);
    assert.equal(confirmedInitialDraft(200, response, payload), true);
    for (const bad of [
        { version: 0 },
        { version: 2 },
        { publication_id: 'other' },
        { content: '' },
        { metadata: null },
        { status: 'published' },
        { state_version: 1 },
        { category_id: uid },
        { cover_asset_id: uid }
    ])
        assert.equal(confirmedInitialDraft(201, { ...response, ...bad }, payload), false);
    assert.equal(confirmedInitialDraft(409, response, payload), false);
});
