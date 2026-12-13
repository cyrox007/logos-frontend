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

const draftHtmlTags =
    /<!--[\s\S]*?-->|<(\/?)([a-z][a-z0-9-]*)(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>/gi;
const plainCaption = /^<figcaption>([^<>]{0,3000})<\/figcaption><\/figure>/;
const imageReference = /<img\b[^<>]*?\sdata-logos-editor-image\s*=\s*["']([0-9a-f-]+)["'][^<>]*>/gi;
const imageReferenceCount = (value, id) =>
    [...value.matchAll(imageReference)].filter(([, uid]) => uid.toLowerCase() === id).length;

export const draftImageCount = value =>
    [...value.matchAll(/<img\b[^<>]*\sdata-logos-editor-image\s*=/gi)].length;

export const draftImageLimitReached = value =>
    draftImageCount(value) >= DRAFT_IMAGE_PLACEMENT_LIMIT;

export function draftImageBlock(id, alt, caption = '', figure = false) {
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
    return label || figure
        ? `<figure>${image}<figcaption>${escapeBlockText(label)}</figcaption></figure>`
        : image;
}

// Keep source boundaries shared by the image and note controls.
export const draftImageParagraphEnd = (value, offset) => draftParagraph(value, offset)?.end ?? null;

function draftParagraph(value, offset) {
    if (!Number.isInteger(offset) || offset < 0 || offset > value.length) return null;
    if (/(?:^|\n)[ \t]{0,3}(?:```|~~~)/.test(value)) return null;
    if (!/<(?:!|\/?[a-z])/i.test(value)) {
        let start = 0;
        for (const separator of value.matchAll(/\r?\n[ \t]*\r?\n/g)) {
            if (offset <= separator.index)
                return value.slice(start, separator.index).trim()
                    ? { start, end: separator.index, plain: true }
                    : null;
            start = separator.index + separator[0].length;
            if (offset < start) return null;
        }
        return value.slice(start).trim() ? { start, end: value.length, plain: true } : null;
    }

    const containers = [];
    for (const match of value.matchAll(draftHtmlTags)) {
        const [token, close, name] = match;
        if (!name) continue;
        const tag = name.toLowerCase();
        const end = match.index + token.length;
        if (tag === 'img' || tag === 'br' || tag === 'hr') continue;
        if (!close) {
            if (!token.endsWith('/>')) containers.push({ tag, start: end });
            continue;
        }
        const opened = containers.pop();
        if (opened?.tag !== tag) return null;
        if (tag === 'p' && !containers.length && offset >= opened.start && offset <= match.index)
            return { start: opened.start, end, bodyEnd: match.index };
    }
    return null;
}

const footnoteId = /^note-[0-9a-f]{32}$/;

export function footnoteSourceUrl(value) {
    if (!/^https:\/\//i.test(value) || value.length > 500 || /[\s\\]/.test(value)) return null;
    try {
        const url = new URL(value);
        if (
            url.protocol === 'https:' &&
            url.hostname &&
            !url.username &&
            !url.password &&
            url.href.length <= 500
        )
            return url.href;
    } catch {
        // Source is optional but malformed links must never become interactive.
    }
    return null;
}

function footnoteDefinition(id, detail, source) {
    detail = detail.trim();
    source = source.trim();
    const sourceUrl = source ? footnoteSourceUrl(source) : null;
    return footnoteId.test(id) &&
        detail &&
        detail.length <= 1000 &&
        !detail.includes('\0') &&
        (!source || sourceUrl)
        ? '<p id="' +
              id +
              '">' +
              text(detail) +
              (sourceUrl ? '<br>' + escapeBlockText(sourceUrl) : '') +
              '</p>'
        : null;
}

function locateDraftFootnotes(value) {
    const definitions = new Map();
    const references = new Map();
    const stack = [];
    for (const tag of value.matchAll(draftHtmlTags)) {
        const [markup, close, name] = tag;
        if (!name) continue;
        const kind = name.toLowerCase(),
            start = tag.index;
        if (close) {
            if (stack.at(-1) === kind) stack.pop();
            else return [];
            continue;
        }
        if (!stack.length && kind === 'p') {
            const id = /^<p id="(note-[a-f0-9]{32})">$/.exec(markup)?.[1];
            const body =
                id &&
                /^([^<>]{1,6000})(?:<br>([^<>]{1,3000}))?<\/p>/.exec(
                    value.slice(start + markup.length, start + markup.length + 9008)
                );
            const duplicate = definitions.has(id);
            if (id) definitions.set(id, null);
            if (body && !duplicate) {
                const detail = decodeBlockText(body[1]);
                const source = body[2] ? decodeBlockText(body[2]) : '';
                const definition = footnoteDefinition(id, detail, source);
                const end = start + markup.length + body[0].length;
                if (definition === value.slice(start, end)) {
                    definitions.set(id, { id, detail, source, start, end });
                }
            }
        }
        if (stack.length === 1 && stack[0] === 'p' && markup === '<sup>') {
            const next = /^<a href="#(note-[a-f0-9]{32})">\[\*\]<\/a><\/sup>/.exec(
                value.slice(start + markup.length, start + markup.length + 90)
            );
            if (next) {
                const id = next[1];
                if (!references.has(id)) references.set(id, []);
                references.get(id).push({ start, end: start + markup.length + next[0].length });
            }
        }
        if (!['img', 'br', 'hr'].includes(kind) && !markup.endsWith('/>')) stack.push(kind);
    }
    if (stack.length) return [];
    return [...references].flatMap(([id, refs]) => {
        const definition = definitions.get(id);
        return definition &&
            refs.every(ref => ref.end <= definition.start || ref.start >= definition.end)
            ? [{ ...definition, refs }]
            : [];
    });
}

export const draftFootnotes = value =>
    locateDraftFootnotes(value).map(({ id, detail, source }, index) => ({
        id,
        detail,
        source,
        number: index + 1
    }));

export function changeDraftFootnote(value, id, detail, source = '', remove = false) {
    const selected = locateDraftFootnotes(value).find(note => note.id === id);
    if (!selected) return null;
    const body = remove ? '' : footnoteDefinition(id, detail, source);
    if (body === null) return null;
    const ranges = [{ start: selected.start, end: selected.end, body }];
    if (remove) ranges.push(...selected.refs.map(ref => ({ ...ref, body: '' })));
    ranges.sort((a, b) => b.start - a.start);
    const caret =
        selected.refs[0].start -
        (remove && selected.end <= selected.refs[0].start ? selected.end - selected.start : 0);
    for (const range of ranges)
        value = value.slice(0, range.start) + range.body + value.slice(range.end);
    return { content: value, caret };
}

export function insertDraftFootnote(value, offset, id, detail, source = '') {
    const definition = footnoteDefinition(id, detail, source);
    if (!definition || hasDraftNavigationAnchor(value, id)) return null;
    const paragraph = draftParagraph(value, offset);
    if (!paragraph) return null;

    // Insert in paragraph text, never into an HTML tag, entity, link or code span.
    if (!paragraph.plain) {
        const body = value.slice(paragraph.start, paragraph.bodyEnd);
        const local = offset - paragraph.start;
        let depth = 0;
        for (const match of body.matchAll(draftHtmlTags)) {
            if (match.index >= local) break;
            if (match.index + match[0].length > local) return null;
            if (
                !match[2] ||
                ['img', 'br', 'hr'].includes(match[2].toLowerCase()) ||
                match[0].endsWith('/>')
            )
                continue;
            depth += match[1] ? -1 : 1;
        }
        if (
            depth !== 0 ||
            (/&(?:#?[a-z0-9]*)$/i.test(body.slice(0, local)) &&
                /^[a-z0-9]*;/i.test(body.slice(local)))
        )
            return null;
    }

    const marker = '<sup><a href="#' + id + '">[*]</a></sup>';
    const prefix = paragraph.plain
        ? value.slice(0, paragraph.start) +
          '<p>' +
          escapeBlockText(value.slice(paragraph.start, offset))
        : value.slice(0, offset);
    const suffix = paragraph.plain
        ? escapeBlockText(value.slice(offset, paragraph.end)) + '</p>' + value.slice(paragraph.end)
        : value.slice(offset);
    return {
        content: prefix + marker + suffix + '\n\n' + definition,
        caret: prefix.length + marker.length
    };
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

// A pair consists only of two canonical editor figures. The API already accepts
// nesting figure/figcaption and resolves every image through the same asset path.
const pairItem =
    '<figure>' + draftImageMarkup.source + '<figcaption>([^<>]{0,3000})<\\/figcaption><\\/figure>';
const pairPattern = new RegExp('<figure>\n' + pairItem + '\n' + pairItem + '\n<\\/figure>', 'g');

function topLevelOffset(value, index) {
    if (/(?:^|\n)[ \t]{0,3}(?:`{3}|~{3})/.test(value)) return false;
    const tags = [];
    for (const token of value.matchAll(draftHtmlTags)) {
        const [markup, closing, name] = token;
        if (token.index === index) return tags.length === 0;
        if (token.index > index || token.index + markup.length > index) return false;
        if (!name) continue;
        const tag = name.toLowerCase();
        if (['img', 'br', 'hr'].includes(tag)) continue;
        if (closing) {
            if (tags.pop() !== tag) return false;
        } else if (!markup.endsWith('/>')) tags.push(tag);
    }
    return false;
}

function findImagePair(value, id) {
    for (const match of value.matchAll(pairPattern)) {
        const [source, left, leftAlt, leftCaption, right, rightAlt, rightCaption] = match;
        if (left !== id && right !== id) continue;
        if (
            left === right ||
            imageReferenceCount(value, left) !== 1 ||
            imageReferenceCount(value, right) !== 1 ||
            !topLevelOffset(value, match.index)
        )
            return null;
        const images = [
            [left, leftAlt, leftCaption],
            [right, rightAlt, rightCaption]
        ].map(([uid, alt, caption]) =>
            draftImageBlock(uid, decodeBlockText(alt), decodeBlockText(caption))
        );
        if (images.some(block => block === null)) return null;
        return { start: match.index, end: match.index + source.length, images };
    }
    return null;
}

function nextImagePlacement(value, id) {
    const first = captionPlacement(value, id);
    if (!first || !topLevelOffset(value, first.start)) return null;
    const startOfNext = first.end + (value.slice(first.end).match(/^\s*/)?.[0].length ?? 0);
    const match = [...value.matchAll(draftImageMarkup)].find(image => image.index >= startOfNext);
    if (!match || match[1] === id) return null;
    const next = captionPlacement(value, match[1]);
    if (!next || next.start !== startOfNext || !topLevelOffset(value, next.start)) return null;
    return { first, next, nextId: match[1] };
}

export function draftImagePairAction(value, id) {
    if (findImagePair(value, id)) return 'split';
    return nextImagePlacement(value, id) ? 'pair' : null;
}

export function toggleDraftImagePair(value, id) {
    const pair = findImagePair(value, id);
    if (pair) return value.slice(0, pair.start) + pair.images.join('\n\n') + value.slice(pair.end);
    const adjacent = nextImagePlacement(value, id);
    if (!adjacent) return value;
    const { first, next, nextId } = adjacent;
    const left = draftImageBlock(id, first.alt, first.caption, true);
    const right = draftImageBlock(nextId, next.alt, next.caption, true);
    if (!left || !right) return value;
    return (
        value.slice(0, first.start) +
        '<figure>\n' +
        left +
        '\n' +
        right +
        '\n</figure>' +
        value.slice(next.end)
    );
}

export const draftImageCaption = (value, id) => captionPlacement(value, id)?.caption ?? null;

export function updateDraftImageCaption(value, id, caption) {
    const placement = captionPlacement(value, id);
    if (!placement || caption === placement.caption) return value;
    const replacement = draftImageBlock(
        id,
        placement.alt,
        caption,
        Boolean(findImagePair(value, id))
    );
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
    const pair = findImagePair(value, id);
    if (pair) value = value.slice(0, pair.start) + pair.images.join('') + value.slice(pair.end);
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

// These are the same target elements accepted by the reading API.
const anchorTag = /<!--[\s\S]*?-->|<(?:h[2-6]|p|li)(?=[\s/>])((?:[^>"']|"[^"]*"|'[^']*')*)>/gi;
const htmlAttribute = /([^\s=/<>"']+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;

export function hasDraftNavigationAnchor(value, target) {
    for (const [, attributes] of value.matchAll(anchorTag)) {
        if (!attributes) continue;
        const ids = [...attributes.matchAll(htmlAttribute)].filter(
            ([, name]) => name.toLowerCase() === 'id'
        );
        if (ids.length !== 1) continue;
        const [, , doubleQuoted, singleQuoted, unquoted] = ids[0];
        if (decodeBlockText(doubleQuoted ?? singleQuoted ?? unquoted ?? '') === target) return true;
    }
    return false;
}

export function draftNavigationBlock(kind, title, target, content) {
    if (kind !== 'heading' && kind !== 'link') return null;
    title = title.trim();
    target = target.trim();
    if (!title || title.length > 200) return null;
    if (kind === 'heading') {
        if (
            target.length > 64 ||
            !sectionAnchor.test(target) ||
            hasDraftNavigationAnchor(content, target)
        )
            return null;
        return '<h2 id="' + target + '">' + text(title) + '</h2>';
    }
    if (kind === 'link') {
        if (
            !(target.startsWith('#')
                ? draftSectionOptions(content).some(({ id }) => '#' + id === target)
                : target.length <= 250 && articlePath.test(target))
        )
            return null;
        return '<p><a href="' + target + '">' + text(title) + '</a></p>';
    }
    return null;
}

export function flowGraphTargets(raw, count) {
    if (
        count < 2 ||
        count > 12 ||
        !/^[1-9][0-9]?:[1-9][0-9]?(?:,[1-9][0-9]?:[1-9][0-9]?){0,23}(?![\s\S])/.test(raw)
    )
        return null;
    const targets = Array.from({ length: count }, () => []);
    const reached = new Set([1]);
    for (const pair of raw.split(',')) {
        const [from, to] = pair.split(':').map(Number);
        if (from >= to || to > count || targets[from - 1].includes(to)) return null;
        targets[from - 1].push(to);
        reached.add(to);
    }
    return reached.size === count ? targets : null;
}

export function editableBlockHtml(block) {
    if (block.kind === 'flowGraph') {
        const positions = new Map(block.nodes.map(({ id }, index) => [id, index + 1]));
        const edges = block.edges
            .map(({ from, to }) => [positions.get(from), positions.get(to)])
            .sort(([a, b], [c, d]) => a - c || b - d)
            .map(edge => edge.join(':'))
            .join(',');
        if (!flowGraphTargets(edges, block.nodes.length)) return null;
        return (
            '<ol data-logos-block="flow-graph" data-logos-edges="' +
            edges +
            '">\n' +
            block.nodes
                .map(({ title }) => '<li><strong>' + text(title) + '</strong></li>')
                .join('\n') +
            '\n</ol>'
        );
    }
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
    for (const match of value.matchAll(
        /<ol data-logos-block="flow-graph" data-logos-edges="([0-9:,]{1,143})">\n((?:<li><strong>[^<>]+<\/strong><\/li>\n){2,12})<\/ol>/g
    )) {
        const [source, rawEdges, rawNodes] = match;
        const nodes = cells(rawNodes, 'strong').map((title, index) => ({
            id: index + 1,
            title
        }));
        const targets = flowGraphTargets(rawEdges, nodes.length);
        if (!targets || !nodes.every(({ title }) => title.trim() && title.length <= 200)) continue;
        const edges = targets.flatMap((destinations, index) =>
            destinations.map(to => ({ from: index + 1, to }))
        );
        result.push({ kind: 'flowGraph', nodes, edges, source, start: match.index });
    }
    return result.sort((left, right) => left.start - right.start);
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

function parseMermaid(lines, allowBranching) {
    const declaration = lines.shift();
    if (!/^(flowchart|graph)\s+(TD|TB)$/i.test(declaration || '')) return null;
    const nodes = new Map(),
        next = new Map(),
        incoming = new Map(),
        edges = [];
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
        if (nodes.size > 12) return null;
        for (let i = 1; i < ids.length; i++) {
            const from = ids[i - 1],
                to = ids[i];
            const destinations = next.get(from) || [];
            if (from === to || destinations.includes(to) || edges.length >= 24) return null;
            destinations.push(to);
            next.set(from, destinations);
            incoming.set(to, (incoming.get(to) || 0) + 1);
            edges.push({ from, to });
        }
    }
    const starts = [...nodes.keys()].filter(id => !incoming.has(id));
    if (nodes.size < 2 || starts.length !== 1) return null;
    // A single root and complete topological traversal also reject disconnected cycles.
    const queued = [...starts],
        order = [],
        remaining = new Map(incoming);
    for (let i = 0; i < queued.length; i++) {
        const id = queued[i];
        order.push(id);
        for (const to of next.get(id) || []) {
            remaining.set(to, remaining.get(to) - 1);
            if (!remaining.get(to)) queued.push(to);
        }
    }
    if (order.length !== nodes.size) return null;
    if (
        [...next.values()].every(xs => xs.length === 1) &&
        [...incoming.values()].every(n => n === 1)
    )
        return { kind: 'flow', steps: order.map(id => ({ title: nodes.get(id) || id })) };
    if (!allowBranching) return null;
    return {
        kind: 'flowGraph',
        nodes: order.map(id => ({ id, title: nodes.get(id) || id })),
        edges
    };
}

export function readBlockSource(source, { allowBranching = false } = {}) {
    const lines = source
        .trim()
        .split(/\r?\n/)
        .map(line => line.trim());
    if (source.length > 40000 || !lines[0]) return null;
    if (lines[0] === '```mermaid' && lines[lines.length - 1] === '```')
        return parseMermaid(lines.slice(1, -1).filter(Boolean), allowBranching);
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
