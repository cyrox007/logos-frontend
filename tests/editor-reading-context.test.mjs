import test from 'node:test';
import assert from 'node:assert/strict';
import { changeScripture } from '../src/domain/editor-reading-context.mjs';

const reference = {
    book: 'Матфей',
    chapter: 6,
    verse_start: 9,
    verse_end: 13,
    translation: 'Стендовый перевод',
    source_id: 'test-source',
    excerpt: 'Синтетический текст, не цитата',
    verified: true
};

test('changing any verified Scripture input revokes the old confirmation', () => {
    for (const [key, value] of Object.entries({
        book: 'Лука',
        chapter: 7,
        verse_start: 10,
        verse_end: 12,
        translation: 'Другой перевод',
        source_id: null,
        excerpt: 'Другой текст'
    })) {
        const result = changeScripture(reference, { [key]: value, verified: true });
        assert.equal(result[key], value);
        assert.equal(result.verified, false, key);
    }
});

test('a new explicit confirmation works only for unchanged reference inputs', () => {
    assert.equal(changeScripture(reference, { chapter: reference.chapter }).verified, true);
    const changed = changeScripture(reference, { chapter: 7 });
    assert.equal(changed.verified, false);
    assert.equal(changeScripture(changed, { verified: true }).verified, true);
    assert.equal(reference.verified, true);
    assert.equal(reference.chapter, 6);
});
