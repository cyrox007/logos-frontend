// Existing flat section list becomes a stable, bounded preorder only on
// explicit editor upgrade. Preserve whole subtrees when moving sections.
export const structuredSections = rows => rows.some(row => typeof row.id === 'string');
export function upgradeSections(rows, uid = () => crypto.randomUUID()) {
    return rows.map(row => ({
        title: row.title,
        publication_ids: [...row.publication_ids],
        id: uid(),
        parent_id: null,
        spoiler_warning: false
    }));
}
export function sectionDepths(rows) {
    const depths = new Map();
    for (const row of rows)
        depths.set(row.id, row.parent_id === null ? 0 : (depths.get(row.parent_id) ?? 99) + 1);
    return depths;
}
function endOf(rows, index) {
    const depths = sectionDepths(rows),
        d = depths.get(rows[index].id);
    let end = index + 1;
    while (end < rows.length && depths.get(rows[end].id) > d) end++;
    return end;
}
export function siblingIndex(rows, index, delta) {
    const row = rows[index];
    if (delta > 0) {
        const next = endOf(rows, index);
        return next < rows.length && rows[next].parent_id === row.parent_id ? next : -1;
    }
    for (let i = index - 1; i >= 0; i--)
        if (rows[i].parent_id === row.parent_id && endOf(rows, i) === index) return i;
    return -1;
}
export function moveSubtree(rows, index, delta) {
    const sibling = siblingIndex(rows, index, delta);
    if (sibling < 0) return false;
    const a = Math.min(index, sibling),
        b = Math.max(index, sibling),
        end = endOf(rows, b);
    rows.splice(a, end - a, ...rows.slice(b, end), ...rows.slice(a, b));
    return true;
}
export function parentOptions(rows, index) {
    const depths = sectionDepths(rows),
        end = endOf(rows, index),
        base = depths.get(rows[index].id);
    const height = Math.max(...rows.slice(index, end).map(row => depths.get(row.id) - base));
    return rows.filter((row, i) => (i < index || i >= end) && depths.get(row.id) + 1 + height < 3);
}
export function setParent(rows, index, parent) {
    const current = rows[index];
    if (current.parent_id === parent) return true;
    if (parent !== null && !parentOptions(rows, index).some(row => row.id === parent)) return false;
    const moved = rows.splice(index, endOf(rows, index) - index);
    moved[0].parent_id = parent;
    const target =
        parent === null
            ? rows.length
            : endOf(
                  rows,
                  rows.findIndex(row => row.id === parent)
              );
    rows.splice(target, 0, ...moved);
    return true;
}
export function removeSubtree(rows, index) {
    rows.splice(index, endOf(rows, index) - index);
}
export function newSection(structured, uid = () => crypto.randomUUID()) {
    return structured
        ? { title: '', publication_ids: [], id: uid(), parent_id: null, spoiler_warning: false }
        : { title: '', publication_ids: [] };
}
