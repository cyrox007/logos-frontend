import test from 'node:test';
import assert from 'node:assert/strict';
import {
    importFileName,
    importImageReference,
    matchImportFiles,
    importMarkupShape,
    plainImportHtml,
    importDigest,
    buildImportPayload,
    verifyImportStatus,
    IMPORT_FILE_LIMIT
} from '../src/domain/editor-article-import.mjs';

const uid = '00000000-0000-4000-8000-000000000001';
const asset = '00000000-0000-4000-8000-000000000002';
const hash = 'a'.repeat(64);
const file = (name, size = 10, type = 'image/png') => ({ name, size, type });

test('Только точные локальные имена без внешних адресов и обхода каталогов', () => {
    assert.equal(importImageReference('media/Рисунок%201.png'), 'Рисунок 1.png');
    assert.equal(importImageReference('./images/abc.webp'), 'abc.webp');
    assert.equal(importImageReference('photo.jpg'), 'photo.jpg');
    assert.equal(importFileName('e\u0301.png'), 'é.png');
    for (const value of [
        'https://other.test/x.png',
        '//other.test/x.png',
        'data:image/png;base64,abc',
        '../x.png',
        'media/../x.png',
        'media/a%2Fb.png',
        'media/a%5Cb.png',
        'media/a.png?x=1',
        'x.png#fragment',
        '%00.png',
        'C:\\x.png'
    ])
        assert.equal(importImageReference(value), null, value);
});
test('Сопоставление строго один к одному, лимиты и типы', () => {
    const result = matchImportFiles(
        ['A.png', 'b.jpg'],
        [file('b.jpg', 10, 'image/jpeg'), file('A.png')]
    );
    assert.deepEqual(result.errors, []);
    assert.deepEqual(
        result.matches.map(x => [x.key, x.file.name]),
        [
            ['image-01', 'A.png'],
            ['image-02', 'b.jpg']
        ]
    );
    assert.equal(matchImportFiles(['A.png'], [file('a.png')]).errors.length, 2);
    assert.ok(
        matchImportFiles(['a.png', 'a.png'], [file('a.png')]).errors.some(x =>
            x.includes('повторяется')
        )
    );
    assert.ok(
        matchImportFiles(['a.png'], [file('a.png'), file('a.png')]).errors.some(x =>
            x.includes('Два')
        )
    );
    assert.ok(matchImportFiles(['a.png'], [file('a.png', IMPORT_FILE_LIMIT + 1)]).errors.length);
    assert.ok(matchImportFiles(['a.gif'], [file('a.gif', 10, 'image/gif')]).errors.length);
    const many = Array.from({ length: 17 }, (_, i) => file(`${i}.png`, IMPORT_FILE_LIMIT));
    assert.ok(
        matchImportFiles(
            many.map(f => f.name),
            many
        ).errors.some(x => x.includes('64'))
    );
});
test('Проверка сырых тегов не теряет дубли атрибутов и неправильную вложенность', () => {
    assert.deepEqual(
        importMarkupShape(
            '<figure><img src="a.png" alt="a"><figcaption>Подпись</figcaption></figure>'
        ),
        ['figure', 'img', 'figcaption', '/figcaption', '/figure']
    );
    for (const value of [
        '<script>x</script>',
        '<p>нет закрытия',
        '<p><b>x</p></b>',
        '<img src="a.png" src="b.png">',
        '<img src=a.png>',
        '<a href="https://x.test" href="https://y.test">x</a>',
        '<p>1 < 2</p>',
        '<p/>'
    ])
        assert.throws(() => importMarkupShape(value), undefined, value);
    assert.equal(plainImportHtml('<script>\n&'), '<p>&lt;script&gt;</p><p>&amp;</p>');
});
test('Хешируем выбранный файл браузерным SHA256, стабильный UID и ключи', async () => {
    const data = new TextEncoder().encode('abc');
    assert.equal(
        await importDigest(data),
        'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
    );
    const f = { ...file('a.png', 3), arrayBuffer: async () => data.buffer };
    const payload = await buildImportPayload({
        uid,
        title: ' Статья ',
        slug: 'article',
        categoryId: asset,
        plan: {
            content: '<img src="/api/editor/import-media/image-01" alt="">',
            errors: [],
            matches: [{ key: 'image-01', name: 'a.png', file: f }]
        }
    });
    assert.equal(payload.uid, uid);
    assert.equal(payload.title, 'Статья');
    assert.equal(payload.category_id, asset);
    await assert.rejects(() =>
        buildImportPayload({
            uid,
            title: 'Статья',
            slug: 'article',
            categoryId: '',
            plan: { content: '<p>Текст</p>', errors: [], matches: [] }
        })
    );
    assert.equal(payload.images[0].sha256, await importDigest(data));
});
test('Статус привязан к UID, точным ключам и завершённым снимкам', () => {
    const pending = { uid, status: 'uploading', images: [{ key: 'image-01', status: 'pending' }] };
    const uploaded = {
        key: 'image-01',
        status: 'uploaded',
        normalized_sha256: hash,
        normalized_bytes: 10,
        asset_id: asset
    };
    const done = { uid, status: 'completed', publication_id: uid, version: 1, images: [uploaded] };
    assert.equal(verifyImportStatus(pending, uid, ['image-01']), true);
    assert.equal(verifyImportStatus(done, uid, ['image-01']), true);
    assert.equal(verifyImportStatus({ ...done, publication_id: asset }, uid, ['image-01']), false);
    assert.equal(verifyImportStatus({ ...done, version: 2 }, uid, ['image-01']), false);
    assert.equal(
        verifyImportStatus({ ...done, images: [{ ...uploaded, asset_id: null }] }, uid, [
            'image-01'
        ]),
        false
    );
    assert.equal(
        verifyImportStatus({ ...done, images: [uploaded, uploaded] }, uid, ['image-01']),
        false
    );
    assert.equal(verifyImportStatus(pending, uid, ['image-02']), false);
});
