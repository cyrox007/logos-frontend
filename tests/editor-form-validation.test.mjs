import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    firstInvalidField,
    editorValidationMessage
} from '../src/domain/editor-form-validation.mjs';

test('Native validation finds first eligible invalid field, including hidden mounted tab fields', () => {
    const disabled = { willValidate: false, validity: { valid: false } };
    const valid = { willValidate: true, validity: { valid: true } };
    const hidden = { willValidate: true, validity: { valid: false, valueMissing: true } };
    assert.equal(firstInvalidField({ elements: [disabled, valid, hidden] }), hidden);
    assert.equal(firstInvalidField({ elements: [disabled, valid] }), undefined);
});
test('Editor validation explains the constraint and field in Russian', () => {
    assert.equal(
        editorValidationMessage({
            labels: [{ textContent: ' Название ' }],
            validity: { valueMissing: true }
        }),
        'Название: Заполните обязательное поле.'
    );
    assert.match(editorValidationMessage({ validity: { rangeOverflow: true } }), /диапазона/);
    assert.match(editorValidationMessage({ validity: { tooLong: true } }), /длину/);
    assert.match(editorValidationMessage({ validity: { patternMismatch: true } }), /формат/);
});
