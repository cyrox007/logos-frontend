import test from 'node:test';
import assert from 'node:assert/strict';
import { scriptureQuotationRanges } from '../src/domain/reading-quotes.mjs';
const quotations = text =>
    scriptureQuotationRanges(text).map(({ start, end }) => text.slice(start, end));

test('marks only balanced inline quotes immediately followed by a recognized Scripture citation', () => {
    assert.deepEqual(
        quotations('Автор: «Учебное высказывание» (Мф. 23:23). «Второе» (2 Кор. 5:1–3).'),
        ['«Учебное высказывание»', '«Второе»']
    );
    assert.deepEqual(quotations('«Слово» (Матфей 1:1). «Текст» (Прем. 2:1—3:2).'), [
        '«Слово»',
        '«Текст»'
    ]);
    assert.deepEqual(quotations('«Внешняя «внутренняя» фраза» (Иез. 2:1).'), [
        '«Внешняя «внутренняя» фраза»'
    ]);
});
test('leaves titles, terms, generic sources, ambiguous references and malformed quotes alone', () => {
    for (const text of [
        '«Название»',
        '«Термин» [1]',
        '«Название» (издание 2:3)',
        '«Текст» (Фам. 3:4)',
        '«Текст» (Мф. 0:1)',
        '«Текст» (Мф. 1:0)',
        '«Текст» — комментарий (Мф. 1:1)',
        '«Незакрытая «цитата» (Мф. 1:1)',
        '«» (Мф. 1:1)',
        '«' + 'а'.repeat(1001) + '» (Мф. 1:1)'
    ])
        assert.deepEqual(quotations(text), [], text.slice(0, 100));
});
