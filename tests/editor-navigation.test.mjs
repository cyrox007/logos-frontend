import { test } from 'node:test';
import assert from 'node:assert/strict';
import { editorNavigation, editorSection } from '../src/domain/editor-navigation.mjs';

const all = ['read', 'write', 'create', 'publish', 'category', 'media_read', 'media_write'];
const roles = {
    admin: [...all, 'users', 'audit', 'review'],
    chief: [...all, 'review'],
    editor: all,
    author: ['read', 'write', 'create'],
    corrector: ['read', 'write', 'media_read']
};
const keys = permission =>
    editorNavigation({
        permissions: permission,
        routeName: 'editor-drafts',
        section: 'materials',
        query: {},
        hasRoute: () => true
    }).map(x => x.key);
test('Navigation uses actual backend role permissions, never a role name guess', () => {
    assert.deepEqual(keys(roles.admin), [
        'materials',
        'research',
        'notes',
        'methodology',
        'sources',
        'media',
        'users',
        'settings',
        'audit'
    ]);
    assert.deepEqual(keys(roles.chief), [
        'materials',
        'research',
        'notes',
        'methodology',
        'sources',
        'media'
    ]);
    assert.deepEqual(keys(roles.editor), [
        'materials',
        'research',
        'notes',
        'methodology',
        'sources',
        'media'
    ]);
    assert.deepEqual(keys(roles.author), [
        'materials',
        'research',
        'notes',
        'methodology',
        'sources'
    ]);
    assert.deepEqual(keys(roles.corrector), [
        'materials',
        'research',
        'notes',
        'methodology',
        'sources',
        'media'
    ]);
    assert.deepEqual(keys(undefined), []);
    assert.deepEqual(keys(['users', 'audit']), []);
});
test('Unknown, disallowed, and repeated query sections fail closed', () => {
    for (const section of ['users', 'audit', 'media', '__proto__', ['media'], null])
        assert.equal(editorSection(section, roles.author), 'materials');
    assert.equal(editorSection('media', roles.corrector), 'media');
    assert.equal(editorSection('research', roles.author), 'research');
    assert.equal(editorSection('research', []), 'materials');
    assert.equal(editorSection('sources', roles.author), 'sources');
    assert.equal(editorSection('sources', []), 'materials');
    assert.equal(editorSection('audit', roles.admin), 'audit');
});
test('Named routes preserve configured entry and material filters without raw URLs', () => {
    const items = editorNavigation({
        permissions: roles.admin,
        routeName: 'editor-draft',
        section: 'materials',
        query: { status: 'draft', category: 'category-id' },
        hasRoute: () => true
    });
    assert.equal(items[0].active, true);
    assert.deepEqual(items.find(x => x.key === 'media').to, {
        name: 'editor-drafts',
        query: { status: 'draft', category: 'category-id', section: 'media' }
    });
    assert.deepEqual(items.find(x => x.key === 'settings').to, { name: 'editor-settings' });
    const absent = editorNavigation({
        permissions: roles.admin,
        routeName: 'editor-drafts',
        section: 'media',
        query: {},
        hasRoute: () => false
    });
    assert.deepEqual(
        absent.map(x => x.key),
        ['materials', 'research', 'notes', 'methodology', 'sources', 'media', 'users', 'audit']
    );
    assert.equal(absent.find(x => x.key === 'media').active, true);
});
