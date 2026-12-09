const entities = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const escapeBlockText = value => String(value).replace(/[&<>"']/g, char => entities[char]);
export const decodeBlockText = value =>
    value.replace(/&(amp|lt|gt|quot|#39);/g, entity =>
        Object.keys(entities).find(char => entities[char] === entity)
    );
const text = value => escapeBlockText(value.replace(/\s+/g, ' ').trim());
const rowHtml = (row, tag) =>
    '<tr>' + row.map(value => '<' + tag + '>' + text(value) + '</' + tag + '>').join('') + '</tr>';

const draftImageId = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const draftImageMarkup = /<img data-logos-editor-image="([0-9a-f-]+)" alt="([^"]*)">/g;

// Keep this editor limit in sync with the draft save contract (logos-backend #1).
export const DRAFT_IMAGE_PLACEMENT_LIMIT = 48;
export const DRAFT_IMAGE_CAPTION_LIMIT = 500;

const plainCaption = /^<figcaption>([^<>]{0,3000})<\/figcaption><\/figure>/;
const imageReference = /<img\b[^<>]*?\sdata-logos-editor-image\s*=\s*["']([0-9a-f-]+)["'][^<>]*>/gi;
const imageReferenceCount = (value, id) =>
    [...value.matchAll(imageReference)].filter(([, uid]) => uid.toLowerCase() === id).length;

export const draftImageCount = value =>
    [...value.matchAll(/<img\b[^<>]*\sdata-logos-editor-image\s*=/gi)].length;

export const draftImageLimitReached = value =>
    draftImageCount(value) >= DRAFT_IMAGE_PLACEMENT_LIMIT;

export function draftImageBlock(id, alt, caption = '') {
    if (
        !draftImageId.test(id) ||
        typeof alt !== 'string' ||
        alt.includes('\0') ||
        [...alt].length > 300 ||
        typeof caption !== 'string' ||
        /[\0\r\n]/.test(caption) ||
        [...caption].length > DRAFT_IMAGE_CAPTION_LIMIT
    )
        return null;
    const image = `<img data-logos-editor-image="${id}" alt="${escapeBlockText(alt)}">`;
    const label = caption.trim();
    return label
        ? `<figure>${image}<figcaption>${escapeBlockText(label)}</figcaption></figure>`
        : image;
}

export const hasDraftImage = (value, id) => imageReferenceCount(value, id) > 0;

function captionPlacement(value, id) {
    if (imageReferenceCount(value, id) !== 1) return null;
    const image = [...value.matchAll(draftImageMarkup)].find(([, uid]) => uid === id);
    if (!image) return null;
    const start = image.index;
    const end = start + image[0].length;
    const prefix = value.slice(0, start);
    const open = prefix.toLowerCase().lastIndexOf('<figure');
    if (open < 0 || prefix.toLowerCase().lastIndexOf('</figure') > open) {
        return { start, end, caption: '', alt: decodeBlockText(image[2]) };
    }
    const suffix = value.slice(end).match(plainCaption);
    if (prefix.slice(open) !== '<figure>' || !suffix) return null;
    return {
        start: open,
        end: end + suffix[0].length,
        caption: decodeBlockText(suffix[1]),
        alt: decodeBlockText(image[2])
    };
}

export const draftImageCaption = (value, id) => captionPlacement(value, id)?.caption ?? null;

export function updateDraftImageCaption(value, id, caption) {
    const placement = captionPlacement(value, id);
    if (!placement || caption === placement.caption) return value;
    const replacement = draftImageBlock(id, placement.alt, caption);
    return replacement
        ? value.slice(0, placement.start) + replacement + value.slice(placement.end)
        : value;
}

export function draftImageAlt(value, id) {
    const match = [...value.matchAll(draftImageMarkup)].find(([, uid]) => uid === id);
    return match ? decodeBlockText(match[2]) : null;
}

export function updateDraftImageAlt(value, id, alt) {
    const replacement = draftImageBlock(id, alt);
    if (!replacement) return value;
    let changed = false;
    return value.replace(draftImageMarkup, (block, uid) => {
        if (changed || uid !== id) return block;
        changed = true;
        return replacement;
    });
}

export function removeDraftImage(value, id) {
    const editorFigure = new RegExp(
        '<figure>' +
            draftImageMarkup.source +
            '<figcaption>[^<>]{0,3000}<\\/figcaption><\\/figure>',
        'g'
    );
    return value
        .replace(editorFigure, (block, uid) => (uid === id ? '' : block))
        .replace(draftImageMarkup, (block, uid) => (uid === id ? '' : block));
}

const sectionAnchor = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
const articlePath = /^\/catalog\/[a-z0-9]+(?:-[a-z0-9]+)*\/[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function draftArticleOptions(items) {
    const options = new Map();
    if (!Array.isArray(items)) return [];
    for (const item of items) {
        const title = typeof item?.title === 'string' ? item.title.trim() : '';
        const category = item?.category;
        if (!title || typeof item.slug !== 'string' || typeof category?.slug !== 'string') continue;
        const path = '/catalog/' + category.slug + '/' + item.slug;
        if (path.length > 250 || !articlePath.test(path) || options.has(path)) continue;
        options.set(path, {
            path,
            title,
            category: typeof category.title === 'string' ? category.title : category.slug
        });
    }
    return [...options.values()];
}

export function draftSectionOptions(value) {
    const sections = new Map();
    for (const [, id, title] of value.matchAll(/<h[2-6] id="([a-z0-9-]+)">([^<>]+)<\/h[2-6]>/g)) {
        if (!sections.has(id) && id.length <= 64 && sectionAnchor.test(id))
            sections.set(id, decodeBlockText(title));
    }
    return [...sections].map(([id, title]) => ({ id, title }));
}

export function draftNavigationBlock(kind, title, target, content) {
    if (kind !== 'heading' && kind !== 'link') return null;
    title = title.trim();
    target = target.trim();
    if (!title || title.length > 200) return null;
    const sections = draftSectionOptions(content);
    if (kind === 'heading') {
        if (
            target.length > 64 ||
            !sectionAnchor.test(target) ||
            sections.some(({ id }) => id === target)
        )
            return null;
        return '<h2 id="' + target + '">' + text(title) + '</h2>';
    }
    if (kind === 'link') {
        if (
            !(target.startsWith('#')
                ? sections.some(({ id }) => '#' + id === target)
                : target.length <= 250 && articlePath.test(target))
        )
            return null;
        return '<p><a href="' + target + '">' + text(title) + '</a></p>';
    }
    return null;
}

export function editableBlockHtml(block) {
    if (block.kind === 'table') {
        return (
            '<table data-logos-block="table">\n<thead>' +
            rowHtml(block.rows[0], 'th') +
            '</thead>\n<tbody>\n' +
            block.rows
                .slice(1)
                .map(row => rowHtml(row, 'td'))
                .join('\n') +
            '\n</tbody>\n</table>'
        );
    }
    if (block.kind === 'callout') {
        return (
            '<blockquote data-logos-block="callout"><strong>' +
            text(block.title) +
            '</strong><p>' +
            text(block.value) +
            '</p></blockquote>'
        );
    }
    return (
        '<ol data-logos-block="flow">\n' +
        block.steps.map(({ title }) => '<li><strong>' + text(title) + '</strong></li>').join('\n') +
        '\n</ol>'
    );
}

const cells = (row, tag) =>
    Array.from(row.matchAll(new RegExp('<' + tag + '>([^<>]*)</' + tag + '>', 'g')), match =>
        decodeBlockText(match[1])
    );

export function findEditableBlocks(value) {
    const result = [];
    for (const match of value.matchAll(
        /<table data-logos-block="table">\n<thead>(<tr>(?:<th>[^<>]*<\/th>)+<\/tr>)<\/thead>\n<tbody>\n((?:<tr>(?:<td>[^<>]*<\/td>)+<\/tr>\n)+)<\/tbody>\n<\/table>|<blockquote data-logos-block="callout"><strong>([^<>]*)<\/strong><p>([^<>]*)<\/p><\/blockquote>/g
    )) {
        const [source, header, body, title, detail] = match;
        const block = header
            ? {
                  kind: 'table',
                  rows: [
                      cells(header, 'th'),
                      ...body
                          .trim()
                          .split('\n')
                          .map(row => cells(row, 'td'))
                  ]
              }
            : { kind: 'callout', title: decodeBlockText(title), value: decodeBlockText(detail) };
        if (block.kind === 'table' && !validTable(block.rows)) continue;
        result.push({ ...block, source, start: match.index });
    }
    return result;
}

function validTable(rows) {
    return (
        rows.length >= 2 &&
        rows.length <= 21 &&
        rows[0].length >= 1 &&
        rows[0].length <= 8 &&
        rows[0].every(cell => cell.trim()) &&
        rows.every(row => row.length === rows[0].length && row.every(cell => cell.length <= 200))
    );
}

function pipeRow(line) {
    if (!line.includes('|')) return null;
    const raw = line
        .trim()
        .replace(/^\|/, '')
        .replace(/(?<!\\)\|$/, '');
    return raw.split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, '|'));
}

function parseLinearMermaid(lines) {
    const declaration = lines.shift();
    if (!/^(flowchart|graph)\s+(TD|TB)$/i.test(declaration || '')) return null;
    const nodes = new Map(),
        next = new Map(),
        incoming = new Set();
    for (const line of lines) {
        const ids = [];
        for (const part of line.replace(/;$/, '').split(/\s*-->\s*/)) {
            const match = part.match(
                /^([A-Za-z][A-Za-z0-9_]*)(?:\[\s*"?([^\x5b\x5d"\n]+?)"?\s*\])?$/
            );
            if (!match) return null;
            const [, id, label] = match;
            const title = label?.trim();
            if (
                label &&
                (!title ||
                    title.length > 100 ||
                    (nodes.has(id) && nodes.get(id) && nodes.get(id) !== title))
            )
                return null;
            if (title || !nodes.has(id)) nodes.set(id, title);
            ids.push(id);
        }
        for (let i = 1; i < ids.length; i++) {
            if (next.has(ids[i - 1]) || incoming.has(ids[i])) return null;
            next.set(ids[i - 1], ids[i]);
            incoming.add(ids[i]);
        }
    }
    const starts = [...nodes.keys()].filter(id => !incoming.has(id));
    if (nodes.size < 2 || nodes.size > 12 || starts.length !== 1) return null;
    const steps = [];
    let current = starts[0];
    while (current && steps.length <= nodes.size) {
        steps.push({ title: nodes.get(current) || current });
        current = next.get(current);
    }
    if (steps.length !== nodes.size || current) return null;
    return { kind: 'flow', steps };
}

export function readBlockSource(source) {
    const lines = source
        .trim()
        .split(/\r?\n/)
        .map(line => line.trim());
    if (source.length > 40000 || !lines[0]) return null;
    if (lines[0] === '```mermaid' && lines[lines.length - 1] === '```')
        return parseLinearMermaid(lines.slice(1, -1).filter(Boolean));
    const callout = lines[0].match(/^>\s*\[!NOTE\](?:\s+(.+))?$/i);
    if (callout && lines.slice(1).every(line => line.startsWith('>'))) {
        const value = lines
            .slice(1)
            .map(line => line.replace(/^>\s?/, ''))
            .join(' ')
            .trim();
        if (value && value.length <= 600 && (callout[1]?.length || 0) <= 100)
            return { kind: 'callout', title: callout[1] || 'Примечание', value };
        return null;
    }
    const rows = lines.map(pipeRow);
    if (
        rows.length >= 3 &&
        rows.every(Boolean) &&
        rows[1].length === rows[0].length &&
        rows[1].every(cell => /^:?-{3,}:?$/.test(cell))
    ) {
        rows.splice(1, 1);
        if (validTable(rows)) return { kind: 'table', rows };
    }
    return null;
}
