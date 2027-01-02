import test from 'node:test';
import assert from 'node:assert/strict';
import {
    upgradeSections,
    sectionDepths,
    siblingIndex,
    moveSubtree,
    parentOptions,
    setParent,
    removeSubtree
} from '../src/domain/collection-sections.mjs';
import { cycleBookmarkCookie, readCycleBookmarks } from '../src/domain/reading-bookmarks.mjs';

test('Explicit collection upgrade preserves titles, IDs across subtree moves and bounded parent selection', () => {
    let n = 0;
    const rows = upgradeSections(
        ['A', 'B', 'C', 'D'].map(title => ({ title, publication_ids: [title] })),
        () => String(++n)
    );
    assert.deepEqual(
        rows.map(x => x.id),
        ['1', '2', '3', '4']
    );
    assert.equal(setParent(rows, 1, '1'), true);
    assert.equal(setParent(rows, 2, '2'), true);
    assert.deepEqual([...sectionDepths(rows).values()], [0, 1, 2, 0]);
    assert.equal(
        parentOptions(rows, 3).some(x => x.id === '3'),
        false
    );
    assert.equal(setParent(rows, 0, '3'), false);
    assert.equal(siblingIndex(rows, 0, 1), 3);
    assert.equal(moveSubtree(rows, 0, 1), true);
    assert.deepEqual(
        rows.map(x => x.id),
        ['4', '1', '2', '3']
    );
    assert.deepEqual(
        rows.map(x => x.publication_ids[0]),
        ['D', 'A', 'B', 'C']
    );
    removeSubtree(rows, 1);
    assert.deepEqual(
        rows.map(x => x.id),
        ['4']
    );
});
test('Cycle place functional cookie is bounded, /projects-only and stores only validated public identity', () => {
    const article = '00000000-0000-4000-8000-000000000011';
    const rows = [{ slug: 'cycle-1', article }];
    const cookie = cycleBookmarkCookie(rows);
    assert.match(cookie, /Path=\/projects; Max-Age=15552000; Secure; SameSite=Lax/);
    assert.deepEqual(readCycleBookmarks(cookie), rows);
    assert.match(cycleBookmarkCookie([]), /Max-Age=0/);
    assert.equal(cycleBookmarkCookie([{ slug: '<script>', article }]), '');
    assert.equal(cycleBookmarkCookie([{ slug: 'cycle', article: 'private' }]), '');
    assert.equal(cycleBookmarkCookie([...rows, ...rows]), '');
});
