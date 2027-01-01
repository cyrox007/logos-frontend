import test from 'node:test';
import assert from 'node:assert/strict';
import {
    BOOKMARK_COOKIE,
    BOOKMARK_LIMIT,
    publicationKey,
    decodeBookmarks,
    encodeBookmarks,
    bookmarkCookie,
    readBookmarks,
    readingProgress,
    captureBookmark,
    locateBookmark
} from '../src/domain/reading-bookmarks.mjs';
const article = '00000000-0000-4000-8000-000000000003';
const entry = { article, anchor: 'abcdef00', offset: 2000, fraction: 3400 };

test('Cookie хранит ограниченные идентификаторы и позиции без текста, с ограниченным сроком и областью', () => {
    const value = bookmarkCookie([entry]);
    assert.match(
        value,
        /^__Secure-logos-bookmarks=1~[a-f0-9.~-]+; Path=\/catalog; Max-Age=15552000; Secure; SameSite=Lax$/
    );
    assert.deepEqual(readBookmarks('other=1; ' + value.split(';')[0]), [entry]);
    assert.match(bookmarkCookie([]), /Max-Age=0/);
    assert.equal(publicationKey('slug'), '');
    assert.equal(encodeBookmarks(Array(BOOKMARK_LIMIT + 1).fill(entry)), '');
    assert.ok(
        bookmarkCookie(
            Array.from({ length: BOOKMARK_LIMIT }, (_, n) => ({ ...entry, fraction: n }))
        ).length < 1000
    );
});
test('Повреждённые, слишком большие и повторные записи не восстанавливаются', () => {
    const good = encodeBookmarks([entry]);
    assert.deepEqual(decodeBookmarks('2~' + good), []);
    assert.deepEqual(decodeBookmarks('1~' + 'x'.repeat(3100)), []);
    assert.deepEqual(decodeBookmarks(good + '~bad~' + good.slice(2)), [entry]);
    assert.deepEqual(decodeBookmarks(good.replace('.2000.', '.20000.')), []);
    assert.deepEqual(readBookmarks(BOOKMARK_COOKIE + '=javascript:alert(1)'), []);
});
test('Прогресс рассчитывается по видимой части текста, а не всей странице', () => {
    assert.equal(readingProgress({ top: 150, height: 3000 }, 100, 800), 0);
    assert.equal(readingProgress({ top: -1050, height: 3000 }, 100, 800), 50);
    assert.equal(readingProgress({ top: -2500, height: 3000 }, 100, 800), 100);
    assert.equal(readingProgress({ top: 105, height: 100 }, 100, 800), 0);
    assert.equal(readingProgress({ top: 100, height: 100 }, 100, 800), 100);
});
function fakeRoot(blocks, offset = 0) {
    const rect = (top, height) => ({ top, height, bottom: top + height });
    return {
        getBoundingClientRect: () => rect(offset, 1000),
        querySelectorAll: () =>
            blocks.map(([text, top, height]) => ({
                tagName: 'P',
                id: '',
                textContent: text,
                getBoundingClientRect: () => rect(top + offset, height)
            }))
    };
}
test('Якорь абзаца восстанавливается после сдвига, исчезнувший якорь использует долю текста', () => {
    const root = fakeRoot([
        ['первый', 0, 100],
        ['второй', 100, 300]
    ]);
    const saved = captureBookmark(root, article, 250);
    assert.equal(saved.offset, 5000);
    assert.equal(saved.fraction, 2500);
    const moved = fakeRoot(
        [
            ['первый', 0, 400],
            ['второй', 400, 200]
        ],
        -100
    );
    assert.equal(locateBookmark(moved, saved).y, 400);
    const absent = fakeRoot([['заменённый', 0, 100]], -100);
    assert.equal(locateBookmark(absent, saved).y, 150);
});
