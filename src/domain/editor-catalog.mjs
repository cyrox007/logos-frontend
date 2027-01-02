// Same transliteration rules used in Genealogy's article form; Logos still
// verifies grammar/uniqueness on its existing create endpoint.
const ruToEn = {
    а: 'a',
    б: 'b',
    в: 'v',
    г: 'g',
    д: 'd',
    е: 'e',
    ё: 'e',
    ж: 'zh',
    з: 'z',
    и: 'i',
    й: 'y',
    к: 'k',
    л: 'l',
    м: 'm',
    н: 'n',
    о: 'o',
    п: 'p',
    р: 'r',
    с: 's',
    т: 't',
    у: 'u',
    ф: 'f',
    х: 'kh',
    ц: 'ts',
    ч: 'ch',
    ш: 'sh',
    щ: 'shch',
    ъ: '',
    ы: 'y',
    ь: '',
    э: 'e',
    ю: 'yu',
    я: 'ya'
};
export function suggestedEditorSlug(title) {
    return [...title.trim().toLowerCase()]
        .map(char => ruToEn[char] ?? char)
        .join('')
        .replace(/[\s\u00a0]+/g, '-')
        .replace(/[^a-z0-9-]/g, '')
        .replace(/-+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 255)
        .replace(/-+$/g, '');
}
export function catalogCategoryOptions(items) {
    const byId = new Map(items.map(row => [row.id, row]));
    if (byId.size !== items.length) throw new Error('Duplicate category');
    return items
        .map(row => {
            const seen = new Set([row.id]);
            const parts = [row.title];
            let parent = byId.get(row.parent_id);
            while (parent && !seen.has(parent.id)) {
                seen.add(parent.id);
                parts.push(parent.title);
                parent = byId.get(parent.parent_id);
            }
            return {
                id: row.id,
                title: row.title,
                parentId: row.parent_id ?? null,
                visible: row.is_visible !== false,
                depth: parts.length - 1,
                label: parts.reverse().join(' › ')
            };
        })
        .sort((a, b) => a.label.localeCompare(b.label, 'ru'));
}
export function catalogChildren(options, selected) {
    return options.filter(row => row.parentId === (selected || null));
}

// Ordered depth-first navigation, not a second article listing. Keep known
// children with their own parent; missing parent (e.g. filtered category ACL)
// remains separately identifiable instead of becoming a real root folder.
export function catalogTreeRows(options, collapsed = [], selected = '') {
    const byId = new Map(options.map(row => [row.id, row]));
    const children = new Map();
    for (const row of options) {
        const parent = byId.has(row.parentId) ? row.parentId : null;
        if (!children.has(parent)) children.set(parent, []);
        children.get(parent).push(row);
    }
    const selectedPath = new Set(
        catalogBreadcrumb(options, selected)
            .filter(row => row.id !== selected)
            .map(row => row.id)
    );
    const closed = new Set(collapsed);
    const visited = new Set();
    const rows = [];
    function walk(parent, depth) {
        for (const row of children.get(parent) || []) {
            if (visited.has(row.id)) continue;
            visited.add(row.id);
            const branch = (children.get(row.id) || []).length > 0;
            const expanded = branch && (!closed.has(row.id) || selectedPath.has(row.id));
            rows.push({
                ...row,
                depth,
                branch,
                expanded,
                missingParent: row.parentId !== null && !byId.has(row.parentId)
            });
            if (expanded) walk(row.id, depth + 1);
        }
    }
    walk(null, 0);
    return rows;
}
export function catalogBreadcrumb(options, selected) {
    const byId = new Map(options.map(row => [row.id, row]));
    const seen = new Set();
    const path = [];
    let row = byId.get(selected);
    while (row && !seen.has(row.id)) {
        seen.add(row.id);
        path.unshift(row);
        row = byId.get(row.parentId);
    }
    return path;
}
