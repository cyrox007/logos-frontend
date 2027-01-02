// One bounded, host-only functional cookie, scoped to public catalogue routes.
// Entries contain only publication UUID, block fingerprint and quantized positions.
export const BOOKMARK_COOKIE = '__Secure-logos-bookmarks';
export const BOOKMARK_LIMIT = 12;
const MAX_BYTES = 3000;
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/;
const ENTRY = /^([a-f0-9-]{36})\.([a-f0-9]{8})\.(\d{1,5})\.(\d{1,5})$/;
const SCALE = 10000;
const BLOCKS = 'h2,h3,h4,h5,h6,p,li,blockquote,pre,figure,table';
export const clamp = value => Math.max(0, Math.min(1, value));
export const publicationKey = id => (typeof id === 'string' && UUID.test(id) ? id : '');

export function decodeBookmarks(value) {
    if (typeof value !== 'string' || value.length > MAX_BYTES || !value.startsWith('1~')) return [];
    const entries = value.slice(2).split('~');
    if (entries.length > BOOKMARK_LIMIT) return [];
    const unique = new Set();
    const result = [];
    for (const entry of entries) {
        const match = ENTRY.exec(entry);
        if (!match || !publicationKey(match[1])) continue;
        const offset = Number(match[3]);
        const fraction = Number(match[4]);
        if (offset > SCALE || fraction > SCALE || unique.has(entry)) continue;
        unique.add(entry);
        result.push({ article: match[1], anchor: match[2], offset, fraction });
    }
    return result;
}

export function encodeBookmarks(entries) {
    const value =
        '1~' + entries.map(e => `${e.article}.${e.anchor}.${e.offset}.${e.fraction}`).join('~');
    if (value.length > MAX_BYTES || entries.length > BOOKMARK_LIMIT) return '';
    return value;
}

export function readBookmarks(cookie) {
    const prefix = BOOKMARK_COOKIE + '=';
    const value = cookie
        .split(';')
        .map(part => part.trim())
        .find(part => part.startsWith(prefix));
    return decodeBookmarks(value?.slice(prefix.length));
}

export function bookmarkCookie(entries) {
    const payload = encodeBookmarks(entries);
    if (!payload) return '';
    return `${BOOKMARK_COOKIE}=${payload}; Path=/catalog; Max-Age=${
        entries.length ? 15552000 : 0
    }; Secure; SameSite=Lax`;
}

// A reader's position is the line just under the sticky site header. A short
// text reaches 100 only when its beginning has been reached and end is visible.
export function readingProgress(rect, readingLine, viewportHeight) {
    if (rect.height <= 0 || rect.top > readingLine) return 0;
    const distance = rect.height - Math.max(0, viewportHeight - readingLine);
    return Math.round(100 * clamp(distance <= 0 ? 1 : (readingLine - rect.top) / distance));
}

function fingerprint(node) {
    // Avoid placing actual heading IDs, titles or text into a cookie: generated
    // TOC IDs can contain the heading itself. Fingerprint is for relocation only.
    const source = node.tagName + ':' + (node.id || node.textContent.trim().replace(/\s+/g, ' '));
    let hash = 2166136261;
    for (let i = 0; i < source.length; i++) hash = Math.imul(hash ^ source.charCodeAt(i), 16777619);
    return (hash >>> 0).toString(16).padStart(8, '0');
}

function blockBounds(root) {
    return Array.from(root.querySelectorAll(BLOCKS))
        .map(node => ({ node, rect: node.getBoundingClientRect() }))
        .filter(({ rect }) => rect.height > 0);
}

export function captureBookmark(root, article, readingLine) {
    const rect = root.getBoundingClientRect();
    const y = Math.max(rect.top, Math.min(readingLine, rect.bottom));
    let selected;
    for (const block of blockBounds(root)) {
        if (block.rect.top <= y && (!selected || block.rect.top >= selected.rect.top))
            selected = block;
    }
    return {
        article,
        anchor: selected ? fingerprint(selected.node) : '00000000',
        offset: selected
            ? Math.round(SCALE * clamp((y - selected.rect.top) / selected.rect.height))
            : 0,
        fraction: Math.round(SCALE * clamp((y - rect.top) / Math.max(1, rect.height)))
    };
}

export function locateBookmark(root, entry) {
    const rect = root.getBoundingClientRect();
    const fallback = rect.top + (rect.height * entry.fraction) / SCALE;
    let target;
    let y = fallback;
    for (const block of blockBounds(root)) {
        if (fingerprint(block.node) !== entry.anchor) continue;
        const candidate = block.rect.top + (block.rect.height * entry.offset) / SCALE;
        if (!target || Math.abs(candidate - fallback) < Math.abs(y - fallback)) {
            target = block.node;
            y = candidate;
        }
    }
    return { target: target || root, y };
}

export function fractionLabel(entry) {
    return Math.round(entry.fraction / 100) + '% текста';
}

// Explicit guest cycle position, same bounded host-only functional cookie
// policy as article bookmarks, but restricted to /projects.
export const CYCLE_BOOKMARK_COOKIE = '__Secure-logos-cycle-bookmarks';
const CYCLE_SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const validCycle = slug => typeof slug === 'string' && slug.length <= 100 && CYCLE_SLUG.test(slug);
export function readCycleBookmarks(cookie) {
    const prefix = CYCLE_BOOKMARK_COOKIE + '=';
    const value = cookie
        .split(';')
        .map(part => part.trim())
        .find(part => part.startsWith(prefix))
        ?.slice(prefix.length);
    if (!value || value.length > MAX_BYTES || !value.startsWith('1~')) return [];
    const rows = value.slice(2).split('~');
    if (rows.length > BOOKMARK_LIMIT) return [];
    const seen = new Set(),
        result = [];
    for (const row of rows) {
        const [slug, article, ...rest] = row.split('.');
        if (rest.length || !validCycle(slug) || !publicationKey(article) || seen.has(slug))
            continue;
        seen.add(slug);
        result.push({ slug, article });
    }
    return result;
}
export function cycleBookmarkCookie(entries) {
    if (
        entries.length > BOOKMARK_LIMIT ||
        entries.some(e => !validCycle(e.slug) || !publicationKey(e.article)) ||
        new Set(entries.map(e => e.slug)).size !== entries.length
    )
        return '';
    const payload = '1~' + entries.map(e => e.slug + '.' + e.article).join('~');
    if (payload.length > MAX_BYTES) return '';
    return (
        CYCLE_BOOKMARK_COOKIE +
        '=' +
        payload +
        '; Path=/projects; Max-Age=' +
        (entries.length ? 15552000 : 0) +
        '; Secure; SameSite=Lax'
    );
}
