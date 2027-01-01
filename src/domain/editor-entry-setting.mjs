import { resolveEditorEntryPath } from './editor-entry-path.mjs';

export function parseEditorEntrySetting(value) {
    if (
        !value ||
        typeof value.enabled !== 'boolean' ||
        typeof value.path !== 'string' ||
        resolveEditorEntryPath(value.path) !== value.path ||
        (value.enabled
            ? !Number.isSafeInteger(value.version) || value.version < 1
            : value.version !== null)
    ) {
        throw new Error('Сервер не подтвердил редакционный адрес.');
    }
    return { enabled: value.enabled, path: value.path, version: value.version };
}

export function editorEntryTarget(value) {
    return parseEditorEntrySetting(value).path + '/settings';
}

export function confirmedEditorEntryTarget(value, submitted) {
    const result = parseEditorEntrySetting(value);
    if (
        !result.enabled ||
        result.path !== submitted.path ||
        result.version !== submitted.expected_version + 1
    ) {
        throw new Error('Сервер не подтвердил смену адреса. Повторно запросите текущий адрес.');
    }
    return editorEntryTarget(result);
}
