// A resolved request may still leave an unresolved editor conflict.
export function draftNeedsExitWarning({
    dirty,
    saving,
    uncertainSave,
    conflict,
    flowEditing,
    articleBlockEditing
}) {
    return (
        dirty ||
        saving ||
        uncertainSave !== null ||
        conflict !== null ||
        flowEditing ||
        articleBlockEditing
    );
}

export function draftDiffersFromServer(title, content, serverDraft) {
    return serverDraft === null || title !== serverDraft.title || content !== serverDraft.content;
}

// Match Python str.strip() on the server, including its non-JS whitespace.
export function canonicalDraftTitle(value) {
    const padding = code =>
        (code >= 9 && code <= 13) ||
        (code >= 28 && code <= 32) ||
        code === 0x85 ||
        code === 0xa0 ||
        code === 0x1680 ||
        (code >= 0x2000 && code <= 0x200a) ||
        code === 0x2028 ||
        code === 0x2029 ||
        code === 0x202f ||
        code === 0x205f ||
        code === 0x3000;
    let start = 0;
    let end = value.length;
    while (start < end && padding(value.charCodeAt(start))) start++;
    while (end > start && padding(value.charCodeAt(end - 1))) end--;
    return value.slice(start, end);
}

// A successful response must identify the precise write, including a real normalized no-op.
export function draftWriteMatches(current, submitted, previous) {
    if (
        current.title !== canonicalDraftTitle(submitted.title) ||
        current.content !== submitted.content ||
        (Object.hasOwn(submitted, 'cover_asset_id') &&
            (current.cover_asset_id || null) !== submitted.cover_asset_id)
    )
        return false;
    return (
        current.version === submitted.expected_version + 1 ||
        (current.version === submitted.expected_version &&
            previous?.version === submitted.expected_version &&
            previous.title === current.title &&
            previous.content === current.content)
    );
}
