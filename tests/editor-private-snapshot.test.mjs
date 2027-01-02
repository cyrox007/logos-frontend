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
