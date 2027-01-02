import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    catalogCategoryOptions,
    catalogChildren,
    catalogTreeRows,
    catalogBreadcrumb,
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

test('Catalogue navigation is depth-first, preserves ancestor path and never duplicates folders', () => {
    const options = catalogCategoryOptions([
        { id: 'a', title: 'Богословие', parent_id: null },
        { id: 'b', title: 'Ветхозаветные источники', parent_id: 'a' },
        { id: 'c', title: 'Канон', parent_id: 'b' },
        { id: 'd', title: 'История', parent_id: null },
        { id: 'e', title: 'Недоступный родитель', parent_id: 'private' }
    ]);
    assert.deepEqual(
        catalogChildren(options, '').map(x => x.id),
        ['a', 'd']
    );
    assert.deepEqual(
        catalogBreadcrumb(options, 'c').map(x => x.id),
        ['a', 'b', 'c']
    );
    assert.deepEqual(
        catalogTreeRows(options).map(x => [x.id, x.depth]),
        [
            ['a', 0],
            ['b', 1],
            ['c', 2],
            ['d', 0],
            ['e', 0]
        ]
    );
    assert.deepEqual(
        catalogTreeRows(options, ['a']).map(x => x.id),
        ['a', 'd', 'e']
    );
    assert.deepEqual(
        catalogTreeRows(options, ['a', 'b'], 'c').map(x => x.id),
        ['a', 'b', 'c', 'd', 'e']
    );
    assert.equal(catalogTreeRows(options).find(x => x.id === 'e').missingParent, true);
});
