const VERIFICATION_FIELDS = [
    'book',
    'chapter',
    'verse_start',
    'verse_end',
    'translation',
    'source_id',
    'excerpt'
];

// A confirmed excerpt belongs to one exact reference, translation and source.
// Changing any of these requires an explicit separate re-verification.
export function changeScripture(row, fields) {
    const changed = VERIFICATION_FIELDS.some(
        key => Object.hasOwn(fields, key) && fields[key] !== row[key]
    );
    return { ...row, ...fields, ...(changed ? { verified: false } : {}) };
}
