import test from 'node:test';
import assert from 'node:assert/strict';
import {
    MAX_METADATA_BYTES,
    metadataLifecyclePayload,
    metadataRequestBytes
} from '../src/domain/editor-metadata-budget.mjs';
test('Полный кириллический словарь помещается в общий лимит UTF-8', () => {
    const metadata = {
        author_ids: [],
        source_ids: [],
        abstract: 'я'.repeat(2000),
        keywords: Array.from({ length: 24 }, (_, i) => String(i) + 'я'.repeat(78)),
        relationships: {
            related_ids: [],
            cycle_title: '',
            cycle_ids: [],
            genealogy: [],
            terms: Array.from({ length: 24 }, (_, i) => ({
                term: String(i),
                definition: 'я'.repeat(2000)
            }))
        }
    };
    const size = metadataRequestBytes(4, 1, metadata);
    assert.ok(size > 32768 && size < MAX_METADATA_BYTES);
    assert.equal(
        size,
        Buffer.byteLength(JSON.stringify(metadataLifecyclePayload(4, 1, metadata)), 'utf8')
    );
});
test('Размер включает байты многобайтового текста, экранирование и весь JSON', () => {
    const data = { abstract: ('я' + String.fromCharCode(34, 92, 10) + '😀').repeat(40000) };
    const payload = JSON.stringify(metadataLifecyclePayload(1000, 1000, data));
    assert.equal(metadataRequestBytes(1000, 1000, data), Buffer.byteLength(payload, 'utf8'));
    assert.ok(metadataRequestBytes(1000, 1000, data) > MAX_METADATA_BYTES);
});
