import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    catalogCategoryOptions,
    catalogChildren,
    suggestedEditorSlug
} from '../src/domain/editor-catalog.mjs';

test('Catalogue displays current-level folders with canonical parent relationships and hidden state', () => {
    const data = catalogCategoryOptions([
        { id: 'root', title: 'Богословие', parent_id: null, is_visible: true },
        { id: 'child', title: 'Пастырское', parent_id: 'root', is_visible: false },
        { id: 'other', title: 'История', parent_id: null }
    ]);
    assert.deepEqual(
        catalogChildren(data, '').map(x => x.id),
        ['root', 'other']
    );
    const [child] = catalogChildren(data, 'root');
    assert.equal(child.depth, 1);
    assert.equal(child.label, 'Богословие › Пастырское');
    assert.equal(child.visible, false);
    assert.deepEqual(catalogChildren(data, 'child'), []);
    assert.throws(() =>
        catalogCategoryOptions([
            { id: 'same', title: 'A' },
            { id: 'same', title: 'B' }
        ])
    );
});
test('Genealogy transliteration generates valid bounded suggestions for Logos', () => {
    assert.equal(suggestedEditorSlug('  Воронежъ — Чтение и Ёлка  '), 'voronezh-chtenie-i-elka');
    assert.equal(suggestedEditorSlug('   !!! '), '');
    assert.equal(suggestedEditorSlug('a-'.repeat(255)).length, 255);
    assert.match(suggestedEditorSlug('Щука и Йоанн'), /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
});
