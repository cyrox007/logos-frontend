import { escapeBlockText } from './editor-blocks.mjs';
import { prepareEditorHtml, serializeEditor } from './editor-html.mjs';

export const IMPORT_BODY_LIMIT = 512 * 1024;
export const IMPORT_IMAGE_LIMIT = 48;
export const IMPORT_FILE_LIMIT = 4 * 1024 * 1024;
export const IMPORT_TOTAL_LIMIT = 64 * 1024 * 1024;
export const IMPORT_MIMES = ['image/jpeg', 'image/png', 'image/webp'];
const tags = new Set(
    'p h2 h3 h4 h5 h6 strong b em i u s sub sup blockquote pre code ul ol li table thead tbody tr th td figure figcaption br a img'.split(
        ' '
    )
);
const voidTags = new Set(['img', 'br']);
const encoder = new TextEncoder();
const uuidPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const shaPattern = /^[a-f0-9]{64}$/;
export const IMPORT_SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function importFileName(value) {
    if (typeof value !== 'string') return null;
    const name = value.normalize('NFC');
    if (
        !name ||
        name !== name.trim() ||
        name === '.' ||
        name === '..' ||
        /[\\/\p{C}]/u.test(name) ||
        [...name].length > 150
    )
        return null;
    return name;
}

export function importImageReference(value) {
    // Only an explicit local basename (or known export folder) may match a
    // selected file. Nothing is fetched, and arbitrary paths are never shortened.
    if (typeof value !== 'string' || /[?#:]/.test(value)) return null;
    const relative = value.replace(/^(?:\.\/)?(?:media|images)\//, '');
    if (relative.includes('/') || relative.includes('\\')) return null;
    try {
        return importFileName(decodeURIComponent(relative));
    } catch {
        return null;
    }
}

export function importKey(index) {
    return 'image-' + String(index + 1).padStart(2, '0');
}

const temporaryUuid = index => '00000000-0000-4000-8000-' + String(index + 1).padStart(12, '0');

export function matchImportFiles(names, files) {
    const selected = new Map(),
        errors = [];
    for (const file of files) {
        const name = importFileName(file.name);
        if (!name) {
            errors.push('Недопустимое имя файла изображения.');
            continue;
        }
        if (selected.has(name)) errors.push(`Два выбранных файла имеют одно имя: ${name}`);
        else selected.set(name, file);
        if (!IMPORT_MIMES.includes(file.type)) errors.push(`Неподдерживаемый тип: ${name}`);
        if (!Number.isSafeInteger(file.size) || file.size < 1 || file.size > IMPORT_FILE_LIMIT)
            errors.push(`Файл пуст или больше 4 МиБ: ${name}`);
    }
    if (names.length > IMPORT_IMAGE_LIMIT || files.length > IMPORT_IMAGE_LIMIT)
        errors.push('Допускается не больше 48 изображений.');
    if (
        files.reduce((sum, file) => sum + (Number.isSafeInteger(file.size) ? file.size : 0), 0) >
        IMPORT_TOTAL_LIMIT
    )
        errors.push('Суммарный размер исходных файлов больше 64 МиБ.');
    const used = new Set();
    const matches = names.map((name, index) => {
        if (used.has(name)) errors.push(`Ссылка на изображение повторяется: ${name}`);
        used.add(name);
        const file = selected.get(name);
        if (!file) errors.push(`Не выбран файл: ${name}`);
        return { key: importKey(index), name, file: file || null };
    });
    for (const name of selected.keys()) if (!used.has(name)) errors.push(`Лишний файл: ${name}`);
    return { matches, errors };
}

// Check the source before parsing: duplicate attributes and unbalanced tags
// must not be silently repaired by the browser or lost before validation.
export function importMarkupShape(source) {
    const stack = [],
        shape = [];
    const pattern = /<\/?[a-z][a-z0-9-]*(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>/gi;
    let position = 0;
    for (const found of source.matchAll(pattern)) {
        if (source.slice(position, found.index).includes('<'))
            throw Error('Некорректная HTML-разметка.');
        const token = found[0],
            closing = token.startsWith('</');
        const name = token.match(/^<\/?([a-z][a-z0-9-]*)/i)[1].toLowerCase();
        if (!tags.has(name)) throw Error(`HTML содержит неподдерживаемый элемент: ${name}`);
        const remainder = token.slice(name.length + (closing ? 2 : 1), -1);
        if (closing) {
            if (remainder.trim() || stack.pop() !== name) throw Error('Нарушена вложенность HTML.');
            shape.push('/' + name);
        } else {
            const attrs = new Set();
            const attribute = /\s+([^\s/=>"'<]+)\s*=\s*(?:"[^"]*"|'[^']*')/gy;
            let end = 0;
            while (end < remainder.length && !/^\s*\/?\s*$/.test(remainder.slice(end))) {
                attribute.lastIndex = end;
                const match = attribute.exec(remainder);
                if (!match) throw Error('Атрибуты HTML должны иметь однозначные кавычки.');
                const attr = match[1].toLowerCase();
                if (attrs.has(attr)) throw Error(`Повторяющийся атрибут HTML: ${attr}`);
                attrs.add(attr);
                end = attribute.lastIndex;
            }
            shape.push(name);
            if (!voidTags.has(name)) {
                if (remainder.slice(end).includes('/')) throw Error('Нарушена вложенность HTML.');
                stack.push(name);
            }
        }
        position = found.index + token.length;
    }
    if (stack.length || source.slice(position).includes('<'))
        throw Error('Нарушена вложенность HTML.');
    return shape;
}

function domShape(root) {
    const shape = [];
    for (const child of root.children) {
        shape.push(child.localName);
        if (!voidTags.has(child.localName)) shape.push(...domShape(child), '/' + child.localName);
    }
    return shape;
}

export function plainImportHtml(source) {
    return source
        .split(/\r\n|\r|\n/)
        .map(line => `<p>${escapeBlockText(line)}</p>`)
        .join('');
}

export function prepareArticleImport(source, mode, files) {
    const empty = { content: '', matches: [], errors: [], summary: null };
    if (typeof source !== 'string' || !source.trim())
        return { ...empty, errors: ['Добавьте текст статьи.'] };
    let html = mode === 'text' ? plainImportHtml(source) : source;
    if (encoder.encode(html).length > IMPORT_BODY_LIMIT)
        return { ...empty, errors: ['HTML статьи превышает 512 КиБ.'] };
    try {
        const expectedShape = importMarkupShape(html);
        // Template content is inert; never insert imported markup into the page.
        const template = document.createElement('template');
        template.innerHTML = html;
        if (domShape(template.content).join('|') !== expectedShape.join('|'))
            throw Error('Исправьте вложенность HTML: браузер автоматически меняет его структуру.');
        const images = [...template.content.querySelectorAll('img')];
        const names = images.map(image => {
            for (const attr of image.attributes)
                if (!['src', 'alt', 'data-logos-import-image', 'loading'].includes(attr.name))
                    throw Error('У изображения есть неподдерживаемый атрибут: ' + attr.name);
            if (image.hasAttribute('loading') && image.getAttribute('loading') !== 'lazy')
                throw Error('У изображения недопустимый атрибут loading.');
            const sourceName = image.hasAttribute('src')
                ? importImageReference(image.getAttribute('src'))
                : null;
            const marker = image.hasAttribute('data-logos-import-image')
                ? importFileName(image.getAttribute('data-logos-import-image'))
                : null;
            if (
                (image.hasAttribute('src') && !sourceName) ||
                (image.hasAttribute('data-logos-import-image') && !marker) ||
                (!sourceName && !marker) ||
                (sourceName && marker && sourceName !== marker)
            )
                throw Error(
                    'Каждому изображению требуется однозначное локальное имя файла, без URL или внешнего пути.'
                );
            const alt = image.getAttribute('alt') || '';
            if ([...alt].length > 300 || alt.includes('\0'))
                throw Error('ALT изображения превышает 300 символов или недопустим.');
            return sourceName || marker;
        });
        const { matches, errors } = matchImportFiles(names, files);
        // Existing editor validator accepts only canonical media UUIDs. Use
        // temporary UUIDs purely for source validation, then replace exact tags
        // with generated server import keys. Never display/resolve these UUIDs.
        images.forEach((image, index) => {
            const alt = image.getAttribute('alt') || '';
            for (const attr of [...image.attributes]) image.removeAttribute(attr.name);
            image.setAttribute('data-logos-editor-image', temporaryUuid(index));
            image.setAttribute('alt', alt);
        });
        const validated = prepareEditorHtml(template.innerHTML);
        if (validated.changed)
            throw Error(
                'HTML содержит неподдерживаемую разметку или ссылки. Исправьте источник; данные не будут удалены автоматически.'
            );
        const raw = serializeEditor(validated.fragment).source;
        let count = 0;
        html = raw.replace(
            /<img data-logos-editor-image="([0-9a-f-]+)" alt="([^"<>]*)">/g,
            (tag, uid, alt) => {
                if (uid !== temporaryUuid(count)) throw Error('Нарушен порядок изображений.');
                const key = importKey(count++);
                return `<img src="/api/editor/import-media/${key}" alt="${alt}">`;
            }
        );
        if (count !== images.length || encoder.encode(html).length > IMPORT_BODY_LIMIT)
            throw Error('Проверьте изображения и лимит 512 КиБ.');
        const ids = [...template.content.querySelectorAll('[id]')].map(e => e.id);
        if (new Set(ids).size !== ids.length) errors.push('HTML содержит повторяющиеся якоря.');
        for (const link of template.content.querySelectorAll('a[href^="#"]'))
            if (!ids.includes(link.getAttribute('href').slice(1)))
                errors.push('В HTML есть ссылка на отсутствующий якорь.');
        const privateLinks = [...template.content.querySelectorAll('a[href^="https://"]')].filter(
            a => {
                try {
                    return ['docs.google.com', 'drive.google.com'].includes(
                        new URL(a.getAttribute('href')).hostname
                    );
                } catch {
                    return false;
                }
            }
        ).length;
        if (!images.length && !(template.content.textContent || '').trim())
            errors.push('Статья не содержит текста или изображений.');
        return {
            content: html,
            matches,
            errors: [...new Set(errors)],
            summary: {
                bytes: encoder.encode(html).length,
                images: images.length,
                figures: template.content.querySelectorAll('figure').length,
                tables: template.content.querySelectorAll('table').length,
                headings: template.content.querySelectorAll('h2,h3,h4,h5,h6').length,
                anchors: ids.length,
                citations: template.content.querySelectorAll('a[data-logos-citation="true"]')
                    .length,
                privateLinks,
                excerpt: (template.content.textContent || '').trim().slice(0, 500)
            }
        };
    } catch (failure) {
        return { ...empty, errors: [failure.message || 'Не удалось прочитать HTML.'] };
    }
}

export async function importDigest(value) {
    const data = typeof value === 'string' ? encoder.encode(value) : value;
    const hash = await crypto.subtle.digest('SHA-256', data);
    return [...new Uint8Array(hash)].map(byte => byte.toString(16).padStart(2, '0')).join('');
}

// The manifest uses ASCII property names, integers, strings and arrays only.
// This mirrors the server's UTF-8 sorted-key, no-whitespace JSON digest.
export async function importFingerprint(payload) {
    function ordered(value) {
        if (Array.isArray(value)) return value.map(ordered);
        if (value && typeof value === 'object')
            return Object.fromEntries(
                Object.keys(value)
                    .sort()
                    .map(key => [key, ordered(value[key])])
            );
        return value;
    }
    return importDigest(JSON.stringify(ordered(payload)));
}

export async function buildImportPayload({ uid, title, slug, categoryId, plan }) {
    if (
        !uuidPattern.test(uid) ||
        !title.trim() ||
        [...title.trim()].length > 255 ||
        slug.length > 255 ||
        !IMPORT_SLUG.test(slug) ||
        !uuidPattern.test(categoryId || '') ||
        plan.errors.length ||
        !plan.content
    )
        throw Error('Проверьте заголовок, адрес, рубрику и файлы.');
    const images = [];
    for (const { key, name, file } of plan.matches)
        images.push({
            key,
            name,
            mime_type: file.type,
            size_bytes: file.size,
            sha256: await importDigest(await file.arrayBuffer())
        });
    return {
        uid,
        slug,
        title: title.trim(),
        category_id: categoryId,
        content: plan.content,
        images
    };
}

export function verifyImportStatus(value, uid, keys = null) {
    if (
        !value ||
        value.uid !== uid ||
        !uuidPattern.test(uid) ||
        !['uploading', 'completed'].includes(value.status) ||
        !Array.isArray(value.images) ||
        value.images.length > IMPORT_IMAGE_LIMIT
    )
        return false;
    const found = new Set();
    for (const item of value.images) {
        if (
            !item ||
            !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(item.key) ||
            found.has(item.key) ||
            !['pending', 'uploaded'].includes(item.status)
        )
            return false;
        found.add(item.key);
        if (
            item.status === 'uploaded' &&
            (!shaPattern.test(item.normalized_sha256) ||
                !Number.isSafeInteger(item.normalized_bytes) ||
                item.normalized_bytes < 1 ||
                item.normalized_bytes > IMPORT_FILE_LIMIT)
        )
            return false;
    }
    if (keys && (found.size !== keys.length || keys.some(key => !found.has(key)))) return false;
    return (
        value.status !== 'completed' ||
        (value.publication_id === uid &&
            value.version === 1 &&
            value.images.every(
                item => item.status === 'uploaded' && uuidPattern.test(item.asset_id)
            ) &&
            new Set(value.images.map(item => item.asset_id)).size === value.images.length)
    );
}
