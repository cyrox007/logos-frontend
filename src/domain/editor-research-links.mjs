import { canonicalUUID } from './editor-private-snapshot.mjs';
export const linkKinds = {
    work: 'Произведение',
    publication: 'Материал редакции',
    note: 'Личная заметка',
    research: 'Другое исследование'
};
export const linkRoles = {
    work: { primary: 'Основное', reference: 'Справочное', part: 'Часть' },
    publication: {
        candidate: 'Кандидат',
        primary: 'Основной материал',
        part: 'Часть',
        reference: 'Справочный'
    },
    note: { reference: 'Ссылка', evidence: 'Свидетельство', question: 'Вопрос' },
    research: {
        related: 'Связано',
        continues: 'Продолжает',
        supports: 'Поддерживает',
        contrasts: 'Сопоставляется'
    }
};
const own = (object, key) =>
    typeof key === 'string' && Object.prototype.hasOwnProperty.call(object, key);
const validItem = row =>
    !!row &&
    canonicalUUID(row.id) &&
    canonicalUUID(row.target_id) &&
    own(linkKinds, row.kind) &&
    own(linkRoles[row.kind], row.role) &&
    typeof row.label === 'string' &&
    Number.isInteger(row.position) &&
    row.position >= 0 &&
    row.position <= 10000 &&
    typeof row.locator === 'string' &&
    [...row.locator].length <= 1000;
export function validLinkSet(row, id) {
    return (
        !!row &&
        row.research_id === id &&
        canonicalUUID(id) &&
        Number.isInteger(row.version) &&
        row.version >= 0 &&
        row.version <= 2147483647 &&
        Array.isArray(row.items) &&
        row.items.length <= 100 &&
        row.items.every(validItem) &&
        (row.last_change === null ||
            (row.last_change &&
                ['link', 'unlink'].includes(row.last_change.operation) &&
                canonicalUUID(row.last_change.link_id) &&
                row.last_change.version === row.version)) &&
        new Set(row.items.map(x => x.id)).size === row.items.length &&
        new Set(row.items.map(x => x.kind + ':' + x.target_id)).size === row.items.length
    );
}
export function validLinkOptions(row) {
    return (
        !!row &&
        Array.isArray(row.items) &&
        row.items.length <= 30 &&
        row.items.every(x => canonicalUUID(x.id) && typeof x.label === 'string') &&
        (row.before === null || canonicalUUID(row.before))
    );
}
export function confirmsLinkMutation(row, id, attempt) {
    if (
        !validLinkSet(row, id) ||
        row.version !== attempt.expected_version + 1 ||
        !row.last_change ||
        row.last_change.operation !== attempt.operation
    )
        return false;
    if (attempt.operation === 'unlink')
        return (
            row.last_change.link_id === attempt.link_id &&
            !row.items.some(x => x.id === attempt.link_id)
        );
    if (attempt.operation === 'link')
        return row.items.some(
            x =>
                x.id === row.last_change.link_id &&
                x.kind === attempt.kind &&
                x.target_id === attempt.target_id &&
                x.role === attempt.role &&
                x.position === attempt.position &&
                x.locator === attempt.locator
        );
    return false;
}
