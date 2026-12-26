import test from 'node:test';
import assert from 'node:assert/strict';
import { publicCover, safePublicImage } from '../src/domain/public-media.mjs';
import { draftWriteMatches } from '../src/domain/draft-save-state.mjs';

const uid = '00000000-0000-4000-8000-000000000001';
const image = '00000000-0000-4000-8000-000000000002';
const url = '/api/public/v1/sites/logos/publications/' + uid + '/images/' + image;

test('only explicit public snapshots are accepted for covers and gallery', () => {
    assert.equal(safePublicImage(url), true);
    assert.equal(
        safePublicImage('/api/public/v1/sites/logos/categories/' + uid + '/cover/' + image),
        true
    );
    for (const bad of [
        url + '?x=1',
        'https://other.invalid' + url,
        '/api/editor/media/' + image + '/preview',
        '//other.invalid' + url
    ]) {
        assert.equal(safePublicImage(bad), false);
    }
    assert.deepEqual(publicCover({ cover_image: { url, alt: 'Обложка' } }), {
        url,
        alt: 'Обложка'
    });
    assert.equal(
        publicCover({
            cover_image: { url: '/api/editor/media/' + image + '/preview', alt: 'Закрытый' }
        }),
        null
    );
});

test('cover-only draft write confirms the precise saved cover, not just unchanged title and text', () => {
    const submitted = {
        expected_version: 1,
        title: 'Материал',
        content: 'Текст',
        cover_asset_id: image
    };
    const current = { version: 2, title: 'Материал', content: 'Текст', cover_asset_id: image };
    assert.equal(draftWriteMatches(current, submitted, {}), true);
    assert.equal(draftWriteMatches({ ...current, cover_asset_id: null }, submitted, {}), false);
});
