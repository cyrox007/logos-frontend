import { escapeBlockText } from './editor-blocks.mjs';

// Keep this allowlist aligned with _ReadingHtml in logos-backend. Raw source is
// never mounted into the live DOM: template is inert, then every node is rebuilt.
const tags = new Set(
    'p h2 h3 h4 h5 h6 strong b em i u s sub sup blockquote pre code ul ol li table thead tbody tr th td figure figcaption br a img'.split(
        ' '
    )
);
const blocked = new Set(
    'script style iframe object svg math template noscript form input button select textarea video audio embed link meta base'.split(
        ' '
    )
);
const voidTags = new Set(['img', 'br']);
const anchor = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const path = /^\/catalog\/[a-z0-9]+(?:-[a-z0-9]+)*\/[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const safeEditorHref = value =>
    typeof value === 'string' &&
    ((value.startsWith('#') && value.length <= 65 && anchor.test(value.slice(1))) ||
        (value.length <= 250 && path.test(value)));

// Mirrors backend _ReadingHtml._citation_href; a citation is an explicit,
// passive source link, not a general external-link or embed permission.
export function safeCitationHref(value) {
    if (
        typeof value !== 'string' ||
        !value.startsWith('https://') ||
        [...value].length > 2048 ||
        /[\p{White_Space}\p{Cc}\p{Cf}\\]/u.test(value) ||
        /%(?:0[0-9a-f]|1[0-9a-f]|7f)/i.test(value)
    )
        return false;
    const authority = value.slice(8).split(/[/?#]/, 1)[0];
    if (!authority || /[%@]/.test(authority)) return false;
    try {
        const url = new URL(value);
        return url.protocol === 'https:' && !!url.hostname && !url.username && !url.password;
    } catch {
        return false;
    }
}

const isCitation = (node, allowCitations = true) =>
    allowCitations &&
    node.localName === 'a' &&
    node.getAttribute('data-logos-citation') === 'true' &&
    safeCitationHref(node.getAttribute('href'));

// The HTML parser silently collapses duplicate attributes. Do not convert an
// ambiguous imported citation into a sanctioned single-marker link. A raw
// source is invalid, and paste conservatively strips citation attrs if any
// marked anchor in that paste is syntactically ambiguous.
function ambiguousCitationAttributes(source) {
    for (const [markup] of tokens(source)) {
        if (!/^<a(?=[\s/>])/i.test(markup) || !/data-logos-citation/i.test(markup)) continue;
        const body = markup.slice(2, -1),
            attribute =
                /[\t\n\f\r ]*([^\t\n\f\r />="'<>]+)(?:[\t\n\f\r ]*=[\t\n\f\r ]*(?:"[^"]*"|'[^']*'|[^\t\n\f\r >]+))?/gy;
        let position = 0;
        const counts = new Map();
        while (position < body.length) {
            if (/^[\t\n\f\r ]*\/?$/.test(body.slice(position))) break;
            attribute.lastIndex = position;
            const match = attribute.exec(body);
            if (!match) return true;
            const name = match[1].toLowerCase();
            counts.set(name, (counts.get(name) || 0) + 1);
            position = attribute.lastIndex;
        }
        if (
            counts.has('data-logos-citation') &&
            (counts.get('data-logos-citation') !== 1 || counts.get('href') !== 1)
        )
            return true;
    }
    return false;
}

function allowedAttribute(node, name, value, allowCitations = true) {
    const tag = node.localName;
    if (name === 'id')
        return /^(p|h[2-6]|li)$/.test(tag) && value.length <= 64 && anchor.test(value);
    if (name === 'href')
        return tag === 'a' && (safeEditorHref(value) || isCitation(node, allowCitations));
    if (name === 'data-logos-citation') return isCitation(node, allowCitations);
    if (name === 'rel') return isCitation(node, allowCitations) && value === 'noopener noreferrer';
    if (name === 'data-logos-editor-image') return tag === 'img' && uuid.test(value);
    if (name === 'alt') return tag === 'img' && [...value].length <= 300 && !value.includes('\0');
    if (name === 'data-logos-block')
        return (
            (tag === 'table' && value === 'table') ||
            (tag === 'blockquote' && value === 'callout') ||
            (tag === 'ol' && ['flow', 'flow-graph'].includes(value))
        );
    if (name === 'data-logos-edges') return tag === 'ol' && /^[0-9:,]{1,143}$/.test(value);
    return false;
}

function allowedAttrs(node, allowCitations = true) {
    return [...node.attributes].filter(({ name, value }) =>
        allowedAttribute(node, name, value, allowCitations)
    );
}

export function prepareEditorHtml(source, { paste = false, allowImages = true } = {}) {
    const template = document.createElement('template');
    template.innerHTML = source;
    const fragment = document.createDocumentFragment();
    const allowCitations = !ambiguousCitationAttributes(source);
    let changed = !allowCitations;
    function copy(node, parent) {
        if (node.nodeType === Node.TEXT_NODE) {
            parent.append(document.createTextNode(node.data));
            return;
        }
        if (
            node.nodeType !== Node.ELEMENT_NODE ||
            node.namespaceURI !== 'http://www.w3.org/1999/xhtml'
        ) {
            changed = true;
            return;
        }
        let tag = node.localName;
        if (blocked.has(tag) || (!allowImages && tag === 'img')) {
            changed = true;
            return;
        }
        // Chromium's native command produces <strike>; the backend allows <s>.
        if (paste && ['strike', 'del'].includes(tag)) {
            tag = 's';
            changed = true;
        }
        if (tag === 'div' && paste) {
            tag = 'p';
            changed = true;
        }
        if (!tags.has(tag)) {
            changed = true;
            for (const child of node.childNodes) copy(child, parent);
            return;
        }
        const element = document.createElement(tag);
        const attrs = allowedAttrs(node, allowCitations);
        if (attrs.length !== node.attributes.length) changed = true;
        for (const { name, value } of attrs) element.setAttribute(name, value);
        if (
            tag === 'img' &&
            (!element.hasAttribute('data-logos-editor-image') || !element.hasAttribute('alt'))
        ) {
            changed = true;
            return;
        }
        parent.append(element);
        for (const child of node.childNodes) copy(child, element);
    }
    for (const child of template.content.childNodes) copy(child, fragment);
    return { fragment, changed };
}

// A normal keystroke must not parse and clone an entire 512 KiB article.
// Only normalize browser-created wrappers/attributes or a new inline-only body.
export function editorNeedsNormalization(root) {
    const inline = /^(a|b|strong|i|em|u|s|sub|sup|code|br)$/;
    if (
        root.textContent.trim() &&
        [...root.childNodes].every(
            node => node.nodeType === Node.TEXT_NODE || inline.test(node.localName)
        )
    )
        return true;
    const walker = document.createTreeWalker(
        root,
        NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_COMMENT
    );
    let node;
    while ((node = walker.nextNode())) {
        if (
            node.nodeType !== Node.ELEMENT_NODE ||
            node.namespaceURI !== 'http://www.w3.org/1999/xhtml' ||
            !tags.has(node.localName)
        )
            return true;
        for (const { name, value } of node.attributes) {
            if (name === 'contenteditable' && value === 'false') continue;
            if (
                name === 'src' &&
                node.localName === 'img' &&
                uuid.test(node.getAttribute('data-logos-editor-image') || '') &&
                value ===
                    '/api/editor/media/' + node.getAttribute('data-logos-editor-image') + '/preview'
            )
                continue;
            if (!allowedAttribute(node, name, value)) return true;
        }
    }
    return false;
}

export function decorateEditor(root, images = true) {
    // Existing block editors require these exact canonical structures; protect
    // them from browser formatting mutations and use the established controls.
    for (const node of root.querySelectorAll(
        '[data-logos-block], figure, img, p[id^="note-"], sup:has(a[href^="#note-"])'
    ))
        node.setAttribute('contenteditable', 'false');
    if (images)
        for (const image of root.querySelectorAll('img[data-logos-editor-image]')) {
            const id = image.getAttribute('data-logos-editor-image');
            if (uuid.test(id)) image.setAttribute('src', '/api/editor/media/' + id + '/preview');
        }
}

function openTag(node) {
    return (
        '<' +
        node.localName +
        allowedAttrs(node)
            .map(({ name, value }) => ' ' + name + '="' + escapeBlockText(value) + '"')
            .join('') +
        '>'
    );
}

export function serializeEditor(root, boundary = null) {
    let source = '',
        offset = null;
    const walk = node => {
        if (node.nodeType === Node.TEXT_NODE) {
            if (node === boundary?.node)
                offset =
                    source.length + escapeBlockText(node.data.slice(0, boundary.offset)).length;
            source += escapeBlockText(node.data);
            return;
        }
        if (node !== root && (node.nodeType !== Node.ELEMENT_NODE || !tags.has(node.localName)))
            return;
        if (node !== root) source += openTag(node);
        if (boundary?.node === node && boundary.offset === 0) offset = source.length;
        if (node === root || !voidTags.has(node.localName)) {
            [...node.childNodes].forEach((child, index) => {
                walk(child);
                if (boundary?.node === node && boundary.offset === index + 1)
                    offset = source.length;
            });
            if (node !== root) source += '</' + node.localName + '>';
        }
    };
    walk(root);
    return { source, offset };
}

export function editorBoundary(root, offset) {
    let position = 0,
        nearest = { node: root, offset: 0 },
        best = Infinity;
    const candidate = (node, index, length) => {
        const distance = Math.abs(offset - length);
        if (distance < best || (distance === best && node.nodeType === Node.TEXT_NODE)) {
            best = distance;
            nearest = { node, offset: index };
        }
    };
    const walk = node => {
        if (node.nodeType === Node.TEXT_NODE) {
            let count = position;
            candidate(node, 0, count);
            for (let index = 0; index < node.data.length; index++) {
                count += escapeBlockText(node.data[index]).length;
                candidate(node, index + 1, count);
            }
            position = count;
            return;
        }
        if (node !== root && (node.nodeType !== Node.ELEMENT_NODE || !tags.has(node.localName)))
            return;
        if (node !== root) position += openTag(node).length;
        if (node !== root && node.getAttribute('contenteditable') === 'false') {
            const size = serializeEditor(node).source.length;
            position += size;
            if (!voidTags.has(node.localName)) position += node.localName.length + 3;
            return;
        }
        candidate(node, 0, position);
        if (node === root || !voidTags.has(node.localName)) {
            [...node.childNodes].forEach((child, index) => {
                walk(child);
                candidate(node, index + 1, position);
            });
            if (node !== root) position += node.localName.length + 3;
        }
    };
    walk(root);
    return nearest;
}

const tokens = source => [
    ...source.matchAll(/<\/?[a-z][a-z0-9-]*(?=[\s/>])(?:[^>"']|"[^"]*"|'[^']*')*>|[^<]+|</gi)
];
function decoded(value) {
    const node = document.createElement('textarea');
    node.innerHTML = value.replace(/</g, '&lt;');
    return node.value;
}
function tokenKey(value) {
    return /^<\/?[a-z]/i.test(value)
        ? value.match(/^<\/?[a-z][a-z0-9-]*/i)[0].toLowerCase()
        : decoded(value);
}

// Preserve exact stored source until a user edit. Map canonical DOM ranges
// back to that source when equivalent HTML differs only in entities/quoting.
export function translateEditorOffset(from, to, offset) {
    if (offset === null || !Number.isInteger(offset)) return null;
    if (from === to) return offset;
    const a = tokens(from),
        b = tokens(to);
    if (
        a.length !== b.length ||
        a.some((token, index) => tokenKey(token[0]) !== tokenKey(b[index][0]))
    )
        return null;
    for (let i = 0; i < a.length; i++) {
        const x = a[i],
            y = b[i],
            local = offset - x.index;
        if (local < 0 || local > x[0].length) continue;
        if (local === 0) return y.index;
        if (local === x[0].length) return y.index + y[0].length;
        if (/^<\/?[a-z]/i.test(x[0])) return null;
        const prefix = decoded(x[0].slice(0, local));
        // Do not put a source caret inside an entity.
        const parts = [
            ...y[0].matchAll(/&(?:#[xX][0-9a-fA-F]+|#\d+|[a-zA-Z][a-zA-Z0-9]*);|[\s\S]/g)
        ];
        let text = '';
        for (const part of parts) {
            text += decoded(part[0]);
            if (text === prefix) return y.index + part.index + part[0].length;
            if (text.length > prefix.length) return null;
        }
        return null;
    }
    return offset === from.length ? to.length : null;
}
