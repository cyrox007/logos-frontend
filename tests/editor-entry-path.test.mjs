import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveEditorEntryPath } from '../src/domain/editor-entry-path.mjs';

test('legacy fallback and a validated configured editor entry', () => {
    assert.equal(resolveEditorEntryPath(undefined), '/editor');
    assert.equal(resolveEditorEntryPath('/workspace-fixture'), '/workspace-fixture');
    assert.equal(resolveEditorEntryPath('/' + 'a'.repeat(64)), '/' + 'a'.repeat(64));
});

test('explicit disabled marker and unsafe, ambiguous or reserved values fail closed', () => {
    for (const value of [
        '',
        null,
        '/',
        '/ab',
        '/editor/',
        '/nested/path',
        '/EDITOR',
        '/a%2fb',
        '//example.invalid',
        'https://example.invalid',
        '/workspace?q=x',
        '/workspace#qr',
        '/workspace\n',
        '/workspace\\',
        '/' + 'a'.repeat(65),
        '/catalog',
        '/api',
        '/static',
        '/assets',
        '/auth',
        '/docs',
        '/materials',
        '/lecture',
        '/authors',
        '/projects',
        '/works',
        '/sources',
        '/info',
        '/dictionary',
        '/robots',
        '/sitemap'
    ]) {
        assert.equal(resolveEditorEntryPath(value), null, String(value));
    }
});
