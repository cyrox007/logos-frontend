// A first-save attempt is immutable until a definitive rejection or a confirmed
// atomic create response. Replaying a lost response must use the exact same UID
// and payload; never fall back to the legacy empty-draft POST.
export function initialDraftPayload({ uid, title, slug, content, categoryId, metadata }) {
    return JSON.parse(
        JSON.stringify({
            uid,
            title: title.trim(),
            slug,
            content,
            ...(categoryId ? { category_id: categoryId } : {}),
            ...(metadata ? { metadata } : {})
        })
    );
}

export function confirmedInitialDraft(status, item, submitted) {
    return (
        [200, 201].includes(status) &&
        item?.publication_id === submitted.uid &&
        item.version === 1 &&
        item.state_version === 0 &&
        item.status === 'draft' &&
        item.published_version === null &&
        item.cover_asset_id === null &&
        item.title === submitted.title &&
        item.content === submitted.content &&
        (item.category_id || null) === (submitted.category_id || null) &&
        (submitted.metadata
            ? item.metadata !== null &&
              typeof item.metadata === 'object' &&
              !Array.isArray(item.metadata)
            : item.metadata === null)
    );
}
