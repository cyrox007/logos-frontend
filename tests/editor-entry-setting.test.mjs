import test from 'node:test';
import assert from 'node:assert/strict';
import {
    parseEditorEntrySetting,
    editorEntryTarget,
    confirmedEditorEntryTarget
} from '../src/domain/editor-entry-setting.mjs';

test('Адрес редакции проверяется до перехода, статический режим явно отключён', () => {
    assert.deepEqual(parseEditorEntrySetting({ enabled: false, path: '/editor', version: null }), {
        enabled: false,
        path: '/editor',
        version: null
    });
    assert.equal(
        editorEntryTarget({ enabled: true, path: '/workspace-test', version: 2 }),
        '/workspace-test/settings'
    );
    for (const bad of [
        null,
        {},
        { enabled: true, version: 1 },
        { enabled: true, path: '//outside.invalid', version: 1 },
        { enabled: true, path: '/catalog', version: 1 },
        { enabled: true, path: '/logos-editor-assets', version: 1 },
        { enabled: false, path: '/editor', version: 1 },
        { enabled: true, path: '/workspace-test', version: 0 }
    ]) {
        assert.throws(() => parseEditorEntrySetting(bad));
    }
});

test('Только подтверждённая новая версия и отправленный путь разрешают загрузку нового адреса', () => {
    const payload = { path: '/workspace-test', expected_version: 3, confirm: true };
    assert.equal(
        confirmedEditorEntryTarget({ enabled: true, path: payload.path, version: 4 }, payload),
        '/workspace-test/settings'
    );
    for (const value of [
        { enabled: false, path: payload.path, version: null },
        { enabled: true, path: '/another-route', version: 4 },
        { enabled: true, path: payload.path, version: 3 },
        { enabled: true, path: payload.path, version: 5 }
    ]) {
        assert.throws(() => confirmedEditorEntryTarget(value, payload));
    }
});
