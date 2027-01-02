import {
    baseSnapshot,
    canonicalUUID,
    snapshotVersion,
    snapshotTime
} from './editor-private-snapshot.mjs';
export const methodKinds = {
    general: 'Общая методология',
    direction: 'Методология направления',
    template: 'Шаблон',
    criteria: 'Критерии готовности',
    position: 'Авторская позиция',
    instruction: 'Указание'
};
const own = (o, k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(o, k);
export const entryFields = {
    direction: ['name', 'description'],
    methodology: ['kind', 'title', 'body', 'checklist', 'direction_id', 'direction_version']
};
export function validMethodEntry(row, id, kind) {
    if (
        !baseSnapshot(row, id) ||
        typeof row.is_default !== 'boolean' ||
        !['active', 'archived'].includes(row.status)
    )
        return false;
    if (kind === 'direction')
        return (
            typeof row.name === 'string' &&
            !!row.name.trim() &&
            [...row.name].length <= 150 &&
            typeof row.description === 'string' &&
            [...row.description].length <= 8000 &&
            (!row.is_default || (row.version === 1 && row.status === 'active'))
        );
    return (
        kind === 'methodology' &&
        !row.is_default &&
        own(methodKinds, row.kind) &&
        typeof row.title === 'string' &&
        !!row.title.trim() &&
        [...row.title].length <= 255 &&
        typeof row.body === 'string' &&
        new TextEncoder().encode(row.body).length <= 32768 &&
        Array.isArray(row.checklist) &&
        row.checklist.length <= 50 &&
        row.checklist.every(x => typeof x === 'string' && !!x.trim() && [...x].length <= 500) &&
        !!(row.body.trim() || row.checklist.length) &&
        ((row.direction_id === null &&
            row.direction_version === null &&
            row.direction_reference === null) ||
            (canonicalUUID(row.direction_id) &&
                snapshotVersion(row.direction_version) &&
                row.direction_reference &&
                typeof row.direction_reference.pinned_name === 'string' &&
                !!row.direction_reference.pinned_name.trim() &&
                row.direction_reference.pinned_version === row.direction_version &&
                typeof row.direction_reference.current_name === 'string' &&
                !!row.direction_reference.current_name.trim() &&
                snapshotVersion(row.direction_reference.current_version) &&
                row.direction_reference.current_version >= row.direction_version &&
                ['active', 'archived'].includes(row.direction_reference.current_status)))
    );
}
export function sameEntryFields(row, request, kind) {
    return (
        !!row &&
        !!request &&
        entryFields[kind].every(k =>
            k === 'checklist'
                ? JSON.stringify(row[k]) === JSON.stringify(request[k])
                : row[k] === request[k]
        )
    );
}
export function confirmsEntryChange(row, current, request, kind) {
    if (
        !current ||
        !validMethodEntry(row, current.id, kind) ||
        row.version !== request.expected_version + 1 ||
        row.created_at !== current.created_at ||
        row.is_default
    )
        return false;
    if (request.operation === 'revise')
        return row.status === 'active' && sameEntryFields(row, request.fields, kind);
    return (
        sameEntryFields(row, current, kind) &&
        row.status ===
            (request.operation === 'archive'
                ? 'archived'
                : request.operation === 'restore'
                ? 'active'
                : 'invalid')
    );
}
export function validEntryList(result, kind) {
    return (
        !!result &&
        Array.isArray(result.items) &&
        result.items.length <= 30 &&
        result.items.every(
            r =>
                canonicalUUID(r.id) &&
                typeof r.label === 'string' &&
                snapshotVersion(r.version) &&
                ['active', 'archived'].includes(r.status) &&
                typeof r.is_default === 'boolean' &&
                (kind === 'direction' || own(methodKinds, r.kind))
        ) &&
        (result.before === null || canonicalUUID(result.before))
    );
}
export function validEntryHistory(result) {
    return (
        !!result &&
        Array.isArray(result.items) &&
        result.items.length <= 30 &&
        result.items.every(
            r =>
                snapshotVersion(r.version) &&
                snapshotTime(r.created_at) &&
                ['active', 'archived'].includes(r.status)
        ) &&
        (result.before === null ||
            (typeof result.before === 'string' && /^\d+$/.test(result.before)))
    );
}
export function validPinSet(row, id) {
    return (
        !!row &&
        row.research_id === id &&
        canonicalUUID(id) &&
        Number.isInteger(row.version) &&
        row.version >= 0 &&
        row.version <= 2147483647 &&
        Array.isArray(row.items) &&
        row.items.length <= 50 &&
        row.items.every(
            r =>
                canonicalUUID(r.id) &&
                ['direction', 'methodology'].includes(r.kind) &&
                canonicalUUID(r.target_id) &&
                snapshotVersion(r.target_version) &&
                typeof r.label === 'string'
        ) &&
        new Set(row.items.map(x => x.kind + ':' + x.target_id)).size === row.items.length &&
        (row.last_change === null ||
            (row.last_change &&
                ['pin', 'unpin'].includes(row.last_change.operation) &&
                canonicalUUID(row.last_change.pin_id) &&
                row.last_change.version === row.version))
    );
}
export function confirmsPinChange(row, id, request) {
    if (
        !validPinSet(row, id) ||
        row.version !== request.expected_version + 1 ||
        !row.last_change ||
        row.last_change.operation !== request.operation
    )
        return false;
    if (request.operation === 'unpin')
        return (
            row.last_change.pin_id === request.pin_id &&
            !row.items.some(r => r.id === request.pin_id)
        );
    return (
        request.operation === 'pin' &&
        row.items.some(
            r =>
                r.id === row.last_change.pin_id &&
                r.kind === request.kind &&
                r.target_id === request.target_id &&
                r.target_version === request.target_version
        )
    );
}
