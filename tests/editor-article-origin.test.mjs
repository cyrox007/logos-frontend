import test from 'node:test';
import assert from 'node:assert/strict';
import {
    expectedOriginFingerprint,
    verifyOriginPlan,
    verifyOriginOriginal,
    importDigest
} from '../src/domain/editor-article-import.mjs';
const uid = '00000000-0000-4000-8000-000000000001';
const other = '00000000-0000-4000-8000-000000000002';
const raw = '<p>Точный исходник</p>';
const sourceSha = await importDigest(raw);
const payload = {
    uid,
    slug: 'test',
    title: 'Title',
    category_id: other,
    content: raw,
    images: [],
    origin: {
        provider: 'local',
        document_key: 'doc',
        tab_key: 'tab',
        logical_role: 'article',
        source_revision: 'r1',
        format: 'html',
        original: raw,
        source_sha256: sourceSha,
        canonical_sha256: sourceSha
    }
};
const fingerprint = await expectedOriginFingerprint(payload);
const common = {
    state: 'new',
    reason: null,
    publication_id: null,
    target_version: null,
    current_version: null,
    current_state_version: null,
    published_version: null,
    archived: null,
    source_sha256: sourceSha,
    canonical_sha256: sourceSha,
    source_revision: 'r1',
    source_format: 'html',
    original_size: new TextEncoder().encode(raw).length,
    policy_version: 1,
    request_fingerprint: fingerprint,
    preview_token: 'b'.repeat(64)
};
test('Origin fingerprint is stable across a new UUID and preview token, but not changed title or source', async () => {
    assert.equal(
        await expectedOriginFingerprint({
            ...payload,
            uid: other,
            origin_preview_token: 'a'.repeat(64)
        }),
        fingerprint
    );
    assert.notEqual(await expectedOriginFingerprint({ ...payload, title: 'Changed' }), fingerprint);
    assert.notEqual(
        await expectedOriginFingerprint({
            ...payload,
            origin: { ...payload.origin, source_revision: 'r2' }
        }),
        fingerprint
    );
});
test('Origin preview validates exact source and historical vs current lifecycle; no foreign details', () => {
    assert(verifyOriginPlan(common, payload, fingerprint));
    for (const bad of [
        { request_fingerprint: '0'.repeat(64) },
        { source_revision: 'r2' },
        { original_size: 10 },
        { publication_id: uid },
        { policy_version: 2 },
        { preview_token: 'x' },
        { reason: 'changed' }
    ])
        assert(!verifyOriginPlan({ ...common, ...bad }, payload, fingerprint));
    const known = {
        ...common,
        state: 'already_imported',
        publication_id: uid,
        target_version: 1,
        current_version: 5,
        current_state_version: 3,
        published_version: 4,
        archived: false
    };
    assert(verifyOriginPlan(known, payload, fingerprint));
    for (const bad of [
        { publication_id: null },
        { target_version: 2 },
        { current_version: 0 },
        { published_version: 6 },
        { archived: 'false' },
        { reason: 'different_revision_or_payload' }
    ])
        assert(!verifyOriginPlan({ ...known, ...bad }, payload, fingerprint));
    assert(
        verifyOriginPlan(
            { ...common, state: 'origin_conflict', reason: 'current_owner_changed' },
            payload,
            fingerprint
        )
    );
    assert(
        !verifyOriginPlan(
            { ...known, state: 'origin_conflict', reason: 'current_owner_changed' },
            payload,
            fingerprint
        )
    );
});
test('A durable original must verify the exact historical receipt before opening a draft', () => {
    const receipt = {
        publication_id: uid,
        target_version: 1,
        request_fingerprint: fingerprint,
        original: raw,
        original_size: common.original_size,
        source_sha256: sourceSha,
        canonical_sha256: sourceSha,
        source_revision: 'r1',
        source_format: 'html'
    };
    assert(verifyOriginOriginal(receipt, payload, fingerprint, uid));
    for (const bad of [
        { publication_id: other },
        { target_version: 2 },
        { request_fingerprint: '0'.repeat(64) },
        { original: raw + ' ' },
        { source_sha256: '1'.repeat(64) },
        { source_format: 'text' }
    ])
        assert(!verifyOriginOriginal({ ...receipt, ...bad }, payload, fingerprint, uid));
});

test('DOCX manifest digest uses Python lexical Unicode key order including numeric names', async () => {
    const { importFingerprint } = await import('../src/domain/editor-article-import.mjs');
    const value = {
        bookmarks: { 2: 'b', 10: 'a', '😀': 'astral', '\ue000': 'bmp' },
        list: [1, null, true]
    };
    const exact =
        '{"bookmarks":{"10":"a","2":"b","\ue000":"bmp","😀":"astral"},"list":[1,null,true]}';
    assert.equal(await importFingerprint(value), await importDigest(exact));
});

test('DOCX preview and stage require exact native conversion, original size/hash and readiness', async () => {
    const { importFingerprint, verifyDocxPreview, verifyDocxStage } = await import(
        '../src/domain/editor-article-import.mjs'
    );
    const manifest = {
        parser: 'logos-offline-docx/1',
        target: 'publication-draft',
        counts: { headings: 1 },
        bookmarks: { 10: 'block', 2: 'block' }
    };
    const conversion_sha256 = await importFingerprint(manifest);
    const binary = {
        ...payload,
        origin: { ...payload.origin, format: 'docx', original_size: 8088, conversion_sha256 }
    };
    delete binary.origin.original;
    const nativeFingerprint = await expectedOriginFingerprint(binary);
    const preview = {
        ...common,
        source_format: 'docx',
        original_size: 8088,
        policy_version: 3,
        conversion_sha256,
        request_fingerprint: nativeFingerprint
    };
    assert(verifyOriginPlan(preview, binary, nativeFingerprint));
    assert(
        !verifyOriginPlan(
            { ...preview, conversion_sha256: 'a'.repeat(64) },
            binary,
            nativeFingerprint
        )
    );
    const native = {
        source_sha256: sourceSha,
        canonical_sha256: sourceSha,
        canonical_html: raw,
        original_size: 8088,
        conversion_sha256,
        manifest
    };
    assert(await verifyDocxPreview(native, binary));
    assert(!(await verifyDocxPreview({ ...native, canonical_html: raw + ' ' }, binary)));
    assert(
        !(await verifyDocxPreview(
            { ...native, manifest: { ...manifest, bookmarks: { 10: 'other' } } },
            binary
        ))
    );
    assert(
        verifyDocxStage(
            { status: 'uploading', docx_ready: false, docx_sha256: null },
            binary.origin
        )
    );
    assert(
        !verifyDocxStage(
            { status: 'completed', docx_ready: false, docx_sha256: null },
            binary.origin
        )
    );
    assert(!verifyDocxStage({ status: 'uploading' }, binary.origin));
    assert(
        verifyDocxStage(
            { status: 'completed', docx_ready: true, docx_sha256: sourceSha },
            binary.origin
        )
    );
    const receipt = {
        publication_id: uid,
        target_version: 1,
        request_fingerprint: nativeFingerprint,
        original: null,
        original_size: 8088,
        source_sha256: sourceSha,
        canonical_sha256: sourceSha,
        source_revision: 'r1',
        source_format: 'docx',
        conversion_sha256
    };
    assert(verifyOriginOriginal(receipt, binary, nativeFingerprint, uid));
    assert(!verifyOriginOriginal({ ...receipt, original: raw }, binary, nativeFingerprint, uid));
    assert(
        !verifyOriginOriginal(
            { ...receipt, conversion_sha256: 'c'.repeat(64) },
            binary,
            nativeFingerprint,
            uid
        )
    );
});
test('Binary download stream rejects wrong expected size, type and overlong chunks before click', async () => {
    const { boundedDocxBytes, DOCX_MIME, DOCX_SOURCE_LIMIT } = await import(
        '../src/domain/editor-article-import.mjs'
    );
    const rawBytes = new Uint8Array([0x50, 0x4b, 1, 2]);
    const response = () => new Response(rawBytes, { headers: { 'Content-Type': DOCX_MIME } });
    assert.deepEqual(
        new Uint8Array(await (await boundedDocxBytes(response(), 4)).arrayBuffer()),
        rawBytes
    );
    await assert.rejects(boundedDocxBytes(response(), 3));
    await assert.rejects(boundedDocxBytes(response(), 5));
    await assert.rejects(boundedDocxBytes(response(), DOCX_SOURCE_LIMIT + 1));
    await assert.rejects(
        boundedDocxBytes(new Response(rawBytes, { headers: { 'Content-Type': 'text/html' } }), 4)
    );
});
