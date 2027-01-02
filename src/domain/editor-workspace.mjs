import { canonicalUUID } from './editor-private-snapshot.mjs';
export const workspacePanes = Object.freeze({
    overview: 'Замысел',
    claims: 'Мысли',
    sources: 'Источники',
    materials: 'Материалы и заметки',
    methodology: 'Методология',
    history: 'История'
});
export function workspaceQuery(query) {
    const research = canonicalUUID(query?.research) ? query.research : null;
    const pane =
        research &&
        typeof query?.pane === 'string' &&
        Object.prototype.hasOwnProperty.call(workspacePanes, query.pane)
            ? query.pane
            : 'overview';
    return { research, pane };
}
export function workspaceRoute(query, research, pane) {
    const result = { ...query, section: 'research' };
    delete result.research;
    delete result.pane;
    delete result.claim;
    delete result.witness;
    delete result.note;
    delete result.source;
    if (canonicalUUID(research)) {
        result.research = research;
        result.pane = Object.prototype.hasOwnProperty.call(workspacePanes, pane)
            ? pane
            : 'overview';
    }
    return result;
}
export function sameWorkspaceResearch(to, from) {
    const a = workspaceQuery(to?.query),
        b = workspaceQuery(from?.query);
    return (
        to?.path === from?.path &&
        to?.query?.section === 'research' &&
        from?.query?.section === 'research' &&
        a.research !== null &&
        a.research === b.research
    );
}
