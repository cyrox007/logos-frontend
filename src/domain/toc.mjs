/**
 * Создание оглавления из H2–H6: повторяющиеся заголовки получают уникальные ID.
 * Авторский якорь сохраняется у первого заголовка; данные публикации в CMS не меняются.
 */
const ARTICLE_HEADINGS = 'h2, h3, h4, h5, h6';
const MEDIA = 'img, picture, svg, video, audio, canvas';
const DECORATION =
    MEDIA + ', button, [role="button"], .article-image-zoom, [hidden], [aria-hidden="true"]';
const NON_OUTLINE =
    'figure, figcaption, table, caption, nav, button, [role="button"], [role="img"], [role="caption"], .article-footnotes, .article-footnotes__inline, [hidden], [aria-hidden="true"]';
const NUMBERED_CAPTION =
    /^(?:рис(?:унок)?\.?|ил(?:люстрация)?\.?|фото(?:графия)?\.?|fig(?:ure)?\.?)\s*(?:№\s*)?\d+(?:[.\s:—–-]|$)/iu;

function outlineText(element) {
    // Never edit the published body. The image zoom button is injected into
    // imported image-only headings; its label must not become a chapter.
    const parts = [];
    function visit(node) {
        if (node.nodeType === 3) parts.push(node.nodeValue);
        else if (node.nodeType === 1 && !node.matches(DECORATION)) {
            for (const child of node.childNodes) visit(child);
        }
    }
    // Walk text nodes without cloning media elements or mutating the DOM.
    for (const child of element.childNodes) visit(child);
    return parts.join('').trim();
}

function followsMedia(heading) {
    const previous = heading.previousElementSibling;
    if (!previous) return false;
    if (previous.matches(MEDIA)) return true;
    if (previous.matches('figure')) return !previous.querySelector('figcaption');
    // Legacy Word HTML can encode the image and the numbered italic caption
    // as adjacent H3s. Require actual immediately preceding media-only block.
    return !!previous.querySelector(MEDIA) && !outlineText(previous);
}

export function articleHeadingEntries(root) {
    if (!root) return [];
    return Array.from(root.querySelectorAll(ARTICLE_HEADINGS)).flatMap(heading => {
        if (heading.closest(NON_OUTLINE)) return [];
        const title = outlineText(heading);
        if (!title || (NUMBERED_CAPTION.test(title) && followsMedia(heading))) return [];
        return [{ heading, title }];
    });
}

export function buildArticleToc(root) {
    if (!root) return [];

    const occupied = new Set(Array.from(root.querySelectorAll('[id]')).map(el => el.id));
    const used = new Set();
    return articleHeadingEntries(root).map(({ heading, title }) => {
        let id = heading.id;
        if (!id || used.has(id)) {
            const stem =
                id ||
                title
                    .toLocaleLowerCase('ru-RU')
                    .replace(/[^a-zа-яё0-9]+/gi, '-')
                    .replace(/^-|-$/g, '') ||
                'razdel';

            id = stem;
            let suffix = 2;
            while (occupied.has(id)) id = `${stem}-${suffix++}`;

            heading.id = id;
            occupied.add(id);
        }

        used.add(id);
        return { id, title, level: Number(heading.tagName.slice(1)) };
    });
}
