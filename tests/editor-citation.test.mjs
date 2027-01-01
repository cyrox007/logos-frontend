import test from 'node:test';
import assert from 'node:assert/strict';
import { safeCitationHref, safeEditorHref } from '../src/domain/editor-html.mjs';

test('Явные цитаты допускают только безопасные абсолютные HTTPS-адреса', () => {
    for (const value of [
        'https://example.test/a?x=1&y=2#source',
        'https://example.test/a@b?x=c@d#source@e',
        'https://example.test:443/citation',
        'https://example.test/источник',
        'https://[::1]/source',
        'https://example.test/' + 'a'.repeat(2048 - 'https://example.test/'.length)
    ]) {
        assert.equal(safeCitationHref(value), true, value);
        assert.equal(safeEditorHref(value), false, value);
    }
    for (const value of [
        '',
        null,
        '#chapter',
        '/catalog/articles/source',
        'HTTPS://example.test/',
        'http://example.test/',
        '//example.test/',
        'javascript:alert(1)',
        'data:text/html,bad',
        'https://user:pass@example.test/',
        'https://@example.test/',
        'https://:@example.test/',
        'https://example.test:wrong/',
        'https://example.test:65536/',
        'https://example.test/a%0d%0a',
        'https://example.test/a%7F',
        'https://exa%6dple.test/',
        'https://example.test/a\\b',
        'https://example.test/a\x7f',
        'https://example.test/\u200bghost',
        'https://example.test/\u202enote',
        'https://example.test/a b',
        'https://',
        'https:////example.test/',
        'https://example.test/' + 'a'.repeat(2048)
    ])
        assert.equal(safeCitationHref(value), false, String(value).slice(0, 60));
    assert.equal(safeEditorHref('#chapter'), true);
    assert.equal(safeEditorHref('/catalog/articles/source'), true);
});
