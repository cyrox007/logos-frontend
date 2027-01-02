// A 2xx is not a save confirmation. Check identity, version and all fields
// before replacing private working data (shared by research and note views).
export const canonicalUUID = value =>
    typeof value === 'string' &&
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(value);
export const snapshotVersion = value =>
    Number.isInteger(value) && value >= 1 && value <= 2147483647;
export const snapshotTime = value =>
    typeof value === 'string' &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value) &&
    Number.isFinite(Date.parse(value));
export const baseSnapshot = (row, id) =>
    !!row &&
    !Array.isArray(row) &&
    canonicalUUID(row.id) &&
    (!id || row.id === id) &&
    snapshotVersion(row.version) &&
    snapshotTime(row.created_at) &&
    snapshotTime(row.updated_at);
export const sameSnapshotFields = (row, fields) =>
    !!row && !!fields && Object.keys(fields).every(key => row[key] === fields[key]);
const researchStates = [
    'idea',
    'collecting',
    'researching',
    'structuring',
    'writing',
    'proofreading',
    'source_checking',
    'completed',
    'deferred',
    'archived'
];
const textFields = {
    title: 255,
    initial_intent: 8000,
    subject: 2000,
    motivation: 8000,
    overview: 16000,
    next_action: 4000,
    readiness: 4000
};
export function validResearchSnapshot(row, id) {
    return (
        baseSnapshot(row, id) &&
        Object.entries(textFields).every(
            ([key, limit]) => typeof row[key] === 'string' && [...row[key]].length <= limit
        ) &&
        !!(row.title.trim() || row.initial_intent.trim()) &&
        (row.type_id === null || canonicalUUID(row.type_id)) &&
        (row.priority === null ||
            (Number.isInteger(row.priority) && row.priority >= 0 && row.priority <= 100)) &&
        researchStates.includes(row.status) &&
        (row.status === 'archived'
            ? researchStates.slice(0, -1).includes(row.previous_status)
            : row.previous_status === null)
    );
}
export function researchMutationMatches(row, current, attempt) {
    if (
        !current ||
        !validResearchSnapshot(row, current.id) ||
        row.version !== attempt.expected_version + 1 ||
        row.initial_intent !== current.initial_intent ||
        row.created_at !== current.created_at
    )
        return false;
    if (attempt.operation === 'revise')
        return sameSnapshotFields(row, attempt.fields) && row.previous_status === null;
    const unchanged = Object.keys(textFields)
        .concat(['type_id', 'priority'])
        .every(k => row[k] === current[k]);
    if (!unchanged) return false;
    if (attempt.operation === 'archive')
        return row.status === 'archived' && row.previous_status === current.status;
    if (attempt.operation === 'restore')
        return row.status === current.previous_status && row.previous_status === null;
    return false;
}
