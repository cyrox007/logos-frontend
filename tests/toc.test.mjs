import test from 'node:test';
import assert from 'node:assert/strict';
import { buildArticleToc } from '../src/domain/toc.mjs';

function heading(tagName, textContent, id = '') {
    return {
        tagName,
        textContent,
        id,
        closest: () => null,
        childNodes: [{ nodeType: 3, nodeValue: textContent }]
    };
}

function fixture(headings, otherIds = []) {
    return {
        querySelectorAll(selector) {
            return selector === '[id]'
                ? [...headings, ...otherIds].filter(node => node.id)
                : headings;
        }
    };
}

test('Оглавление формируется по H2 и H3 и сохраняет порядок', () => {
    const nodes = [heading('H2', 'История'), heading('H3', 'Источники')];
    assert.deepEqual(buildArticleToc(fixture(nodes)), [
        { id: 'история', title: 'История', level: 2 },
        { id: 'источники', title: 'Источники', level: 3 }
    ]);
});

test('Повторяющиеся заголовки получают уникальные ID', () => {
    const nodes = [heading('H2', 'История'), heading('H2', 'История'), heading('H3', 'История')];
    assert.deepEqual(
        buildArticleToc(fixture(nodes)).map(item => item.id),
        ['история', 'история-2', 'история-3']
    );
});

test('Готовые якоря остаются, занятые ID пропускаются', () => {
    const nodes = [heading('H2', 'Заголовок', 'original'), heading('H3', 'Заголовок')];
    assert.deepEqual(
        buildArticleToc(fixture(nodes, [heading('P', '', 'заголовок')])).map(item => item.id),
        ['original', 'заголовок-2']
    );
});

test('Нет DOM или текста — нет пунктов оглавления', () => {
    assert.deepEqual(buildArticleToc(null), []);
    assert.deepEqual(buildArticleToc(fixture([heading('H2', '   ')])), []);
});

test('Глубокие разделы и повторяющиеся готовые якоря остаются адресуемыми', () => {
    const nodes = [
        heading('H2', 'Глава', 'part'),
        heading('H4', 'Вставка', 'part'),
        heading('H6', 'Сноски')
    ];
    for (let i = 0; i < 2; i++) {
        assert.deepEqual(buildArticleToc(fixture(nodes)), [
            { id: 'part', title: 'Глава', level: 2 },
            { id: 'part-2', title: 'Вставка', level: 4 },
            { id: 'сноски', title: 'Сноски', level: 6 }
        ]);
    }
});

test('Импортированные подписи после изображения и элементы управления не входят в оглавление', () => {
    const chapter = heading('H2', 'Глава', 'chapter');
    const media = heading('H3', 'Увеличить изображение', 'image-anchor');
    media.childNodes = [
        { nodeType: 1, matches: () => true, childNodes: [] },
        {
            nodeType: 1,
            matches: () => true,
            childNodes: [{ nodeType: 3, nodeValue: 'Увеличить изображение' }]
        }
    ];
    media.matches = () => false;
    media.querySelector = () => ({});
    const caption = heading('H3', 'Рис. 5. Подпись иллюстрации', 'caption-anchor');
    caption.previousElementSibling = media;
    const genuine = heading('H3', 'Рис. 5. История рисунка', 'genuine');
    genuine.previousElementSibling = caption;
    caption.matches = () => false;
    caption.querySelector = () => null;
    const nestedCaption = heading('H4', 'Подпись внутри фигуры', 'nested');
    nestedCaption.closest = () => ({});
    assert.deepEqual(buildArticleToc(fixture([chapter, media, caption, nestedCaption, genuine])), [
        { id: 'chapter', title: 'Глава', level: 2 },
        { id: 'genuine', title: 'Рис. 5. История рисунка', level: 3 }
    ]);
    assert.equal(media.id, 'image-anchor');
    assert.equal(caption.id, 'caption-anchor');
    assert.equal(nestedCaption.id, 'nested');
});
