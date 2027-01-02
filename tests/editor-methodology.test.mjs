import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    validMethodEntry,
    confirmsEntryChange,
    confirmsPinChange
} from '../src/domain/editor-methodology.mjs';
const id = '11111111-1111-4111-8111-111111111111',
    research = '22222222-2222-4222-8222-222222222222',
    edge = '33333333-3333-4333-8333-333333333333';
const stamp = '2027-01-02T10:00:00+00:00';
const fields = {
    kind: 'template',
    title: 'Методика',
    body: 'Оригинал',
    checklist: ['Проверка'],
    direction_id: null,
    direction_version: null
};
const original = {
    ...fields,
    direction_reference: null,
    id,
    version: 1,
    is_default: false,
    status: 'active',
    created_at: stamp,
    updated_at: stamp
};
test('Methodology acknowledgement must match exact typed checklist, identity and version', () => {
    assert.equal(validMethodEntry(original, id, 'methodology'), true);
    const request = {
        operation: 'revise',
        expected_version: 1,
        fields: { ...fields, checklist: ['Новая проверка'] }
    };
    const confirmed = { ...original, ...request.fields, version: 2 };
    assert.equal(confirmsEntryChange(confirmed, original, request, 'methodology'), true);
    for (const bad of [
        {},
        original,
        { ...confirmed, checklist: ['Подмена'] },
        { ...confirmed, version: 3 },
        { ...confirmed, direction_version: 2 }
    ])
        assert.equal(confirmsEntryChange(bad, original, request, 'methodology'), false);
});
test('Pinned exact revision cannot be silently replaced by newer current methodology', () => {
    const request = {
        operation: 'pin',
        expected_version: 0,
        kind: 'methodology',
        target_id: id,
        target_version: 1
    };
    const item = {
        id: edge,
        kind: 'methodology',
        target_id: id,
        target_version: 1,
        label: 'Методика'
    };
    const state = {
        research_id: research,
        version: 1,
        items: [item],
        last_change: { operation: 'pin', pin_id: edge, version: 1 }
    };
    assert.equal(confirmsPinChange(state, research, request), true);
    assert.equal(
        confirmsPinChange({ ...state, items: [{ ...item, target_version: 2 }] }, research, request),
        false
    );
    assert.equal(confirmsPinChange({ ...state, last_change: null }, research, request), false);
    assert.equal(
        confirmsPinChange(
            {
                research_id: research,
                version: 2,
                items: [],
                last_change: { operation: 'unpin', pin_id: edge, version: 2 }
            },
            research,
            { operation: 'unpin', expected_version: 1, pin_id: edge }
        ),
        true
    );
});

test('Historical direction label and multiline checklist remain exact', () => {
    const row = {
        ...original,
        checklist: ['Один пункт\nпродолжение', 'Второй пункт'],
        direction_id: research,
        direction_version: 1,
        direction_reference: {
            pinned_name: 'Старое',
            pinned_version: 1,
            current_name: 'Новое',
            current_version: 3,
            current_status: 'archived'
        }
    };
    assert.equal(validMethodEntry(row, id, 'methodology'), true);
    assert.equal(
        validMethodEntry(
            { ...row, direction_reference: { ...row.direction_reference, pinned_version: 3 } },
            id,
            'methodology'
        ),
        false
    );
    const request = {
        operation: 'revise',
        expected_version: 1,
        fields: {
            ...fields,
            checklist: row.checklist,
            direction_id: research,
            direction_version: 1
        }
    };
    assert.equal(confirmsEntryChange({ ...row, version: 2 }, row, request, 'methodology'), true);
    assert.equal(
        confirmsEntryChange(
            { ...row, version: 2, checklist: ['Один пункт', 'продолжение', 'Второй пункт'] },
            row,
            request,
            'methodology'
        ),
        false
    );
});
