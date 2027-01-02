import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    validResearchSnapshot,
    researchMutationMatches
} from '../src/domain/editor-private-snapshot.mjs';
const id = '11111111-1111-4111-8111-111111111111';
const created_at = '2027-01-02T10:00:00+00:00';
const row = {
    id,
    version: 1,
    title: '',
    initial_intent: 'Замысел',
    subject: '',
    motivation: '',
    overview: '',
    next_action: '',
    readiness: '',
    type_id: null,
    priority: 0,
    status: 'idea',
    previous_status: null,
    created_at,
    updated_at: created_at
};
test('Private research response requires complete fields, correct identity and optional title with intent', () => {
    assert.equal(validResearchSnapshot(row, id), true);
    for (const bad of [
        {},
        { ...row, id: 'foreign' },
        { ...row, version: 0 },
        { ...row, initial_intent: '' },
        { ...row, title: undefined },
        { ...row, priority: true },
        { ...row, status: 'archived' },
        { ...row, updated_at: 'yesterday' }
    ])
        assert.equal(validResearchSnapshot(bad, id), false);
});
test('A stale or mismatched 2xx cannot confirm a private write', () => {
    const {
        initial_intent: ignored,
        id: ignoredId,
        version: ignoredVersion,
        created_at: ignoredCreated,
        updated_at: ignoredUpdated,
        previous_status: ignoredPrevious,
        ...fields
    } = row;
    void ignored;
    void ignoredId;
    void ignoredVersion;
    void ignoredCreated;
    void ignoredUpdated;
    void ignoredPrevious;
    fields.next_action = 'Ручная правка';
    const attempt = { operation: 'revise', expected_version: 1, fields };
    const confirmed = { ...row, ...fields, version: 2 };
    assert.equal(researchMutationMatches(confirmed, row, attempt), true);
    for (const bad of [
        row,
        {},
        { ...confirmed, version: 3 },
        { ...confirmed, initial_intent: 'Подмена' },
        { ...confirmed, next_action: 'Другое' }
    ])
        assert.equal(researchMutationMatches(bad, row, attempt), false);
    assert.equal(
        researchMutationMatches(
            { ...row, version: 2, status: 'archived', previous_status: 'idea' },
            row,
            { operation: 'archive', expected_version: 1 }
        ),
        true
    );
    assert.equal(
        researchMutationMatches(
            {
                ...row,
                version: 2,
                status: 'archived',
                previous_status: 'idea',
                overview: 'Подмена'
            },
            row,
            { operation: 'archive', expected_version: 1 }
        ),
        false
    );
});

import { validNoteSnapshot, noteMutationMatches } from '../src/domain/editor-private-snapshot.mjs';
const note = {
    id,
    version: 1,
    title: '',
    content: 'Первоначальная мысль',
    content_format: 'text',
    provenance_kind: 'dictation',
    provenance_detail: 'Исходная диктовка',
    observed_at: '2027-01-02T10:00:00+03:00',
    status: 'active',
    previous_status: null,
    created_at,
    updated_at: created_at
};
test('Private note confirms exact expected persisted snapshot, not any 2xx', () => {
    assert.equal(validNoteSnapshot(note, id), true);
    for (const bad of [
        {},
        { ...note, content: undefined },
        { ...note, version: 0 },
        { ...note, observed_at: 'yesterday' },
        { ...note, status: 'trashed', previous_status: null }
    ])
        assert.equal(validNoteSnapshot(bad, id), false);
    const fields = {
        title: '',
        content: 'Новая ручная редакция',
        content_format: 'text',
        provenance_kind: 'author',
        provenance_detail: '',
        observed_at: '2027-01-02T07:00:00.000Z'
    };
    const expected = { operation: 'revise', expected_version: 1, fields };
    const confirmed = { ...note, ...fields, version: 2, observed_at: '2027-01-02T07:00:00+00:00' };
    assert.equal(noteMutationMatches(confirmed, note, expected), true);
    for (const bad of [
        note,
        {},
        { ...confirmed, version: 3 },
        { ...confirmed, content: 'Подмена' },
        { ...confirmed, observed_at: null }
    ])
        assert.equal(noteMutationMatches(bad, note, expected), false);
    assert.equal(
        noteMutationMatches(
            { ...note, version: 2, status: 'trashed', previous_status: 'active' },
            note,
            { operation: 'trash', expected_version: 1 }
        ),
        true
    );
    assert.equal(
        noteMutationMatches(
            {
                ...note,
                version: 2,
                status: 'trashed',
                previous_status: 'active',
                content: 'Подмена'
            },
            note,
            { operation: 'trash', expected_version: 1 }
        ),
        false
    );
});
