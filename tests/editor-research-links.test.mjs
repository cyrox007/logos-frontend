import { test } from 'node:test';
import assert from 'node:assert/strict';
import { validLinkSet, confirmsLinkMutation } from '../src/domain/editor-research-links.mjs';
const id = '11111111-1111-4111-8111-111111111111',
    target = '22222222-2222-4222-8222-222222222222',
    edge = '33333333-3333-4333-8333-333333333333';
const item = {
    id: edge,
    target_id: target,
    kind: 'note',
    role: 'evidence',
    label: 'Заметка',
    position: 1,
    locator: 'Глава I'
};
const linked = {
    research_id: id,
    version: 1,
    items: [item],
    last_change: { operation: 'link', link_id: edge, version: 1 }
};
const attempt = {
    operation: 'link',
    expected_version: 0,
    kind: 'note',
    target_id: target,
    role: 'evidence',
    position: 1,
    locator: 'Глава I'
};
test('Private link result validates exact target, identity, version and last event', () => {
    assert.equal(validLinkSet(linked, id), true);
    assert.equal(confirmsLinkMutation(linked, id, attempt), true);
    for (const bad of [
        {},
        { ...linked, version: 0 },
        { ...linked, items: [{ ...item, locator: 'different' }] },
        { ...linked, last_change: null },
        { ...linked, last_change: { operation: 'link', link_id: target, version: 1 } }
    ])
        assert.equal(confirmsLinkMutation(bad, id, attempt), false);
});
test('An absent link alone never confirms unlink (e.g. stale target ACL)', () => {
    const request = { operation: 'unlink', expected_version: 1, link_id: edge };
    const removed = {
        research_id: id,
        version: 2,
        items: [],
        last_change: { operation: 'unlink', link_id: edge, version: 2 }
    };
    assert.equal(confirmsLinkMutation(removed, id, request), true);
    assert.equal(confirmsLinkMutation({ ...removed, last_change: null }, id, request), false);
    assert.equal(
        confirmsLinkMutation(
            { ...removed, last_change: { operation: 'unlink', link_id: target, version: 2 } },
            id,
            request
        ),
        false
    );
});
