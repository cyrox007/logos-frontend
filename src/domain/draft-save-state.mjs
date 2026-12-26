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
