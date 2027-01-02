import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    workspaceQuery,
    workspaceRoute,
    sameWorkspaceResearch,
    workspacePanes
} from '../src/domain/editor-workspace.mjs';
const a = '11111111-1111-4111-8111-111111111111',
    b = '22222222-2222-4222-8222-222222222222';
test('workspace deep links only use canonical research IDs and known panes', () => {
    assert.deepEqual(workspaceQuery({ research: a, pane: 'claims' }), {
        research: a,
        pane: 'claims'
    });
    for (const q of [
        { research: [a], pane: 'history' },
        { research: 'secret<script>', pane: 'history' },
        { research: a, pane: '__proto__' }
    ]) {
        assert.equal(workspaceQuery(q).pane, 'overview');
    }
    assert.deepEqual(
        workspaceRoute(
            { section: 'notes', status: 'draft', research: b, pane: 'history' },
            a,
            'sources'
        ),
        { section: 'research', status: 'draft', research: a, pane: 'sources' }
    );
    assert.deepEqual(
        workspaceRoute({ section: 'research', research: a, pane: 'claims' }, null, 'overview'),
        { section: 'research' }
    );
    assert.equal(Object.keys(workspacePanes).length, 6);
});
test('only same research pane transition avoids destructive navigation guard', () => {
    const route = (id, pane, section = 'research', path = '/staff') => ({
        path,
        query: { section, research: id, pane }
    });
    assert.equal(sameWorkspaceResearch(route(a, 'claims'), route(a, 'overview')), true);
    assert.equal(sameWorkspaceResearch(route(a, 'claims'), route(b, 'overview')), false);
    assert.equal(sameWorkspaceResearch(route(a, 'claims', 'notes'), route(a, 'overview')), false);
    assert.equal(
        sameWorkspaceResearch(route(a, 'claims', 'research', '/other'), route(a, 'overview')),
        false
    );
});
