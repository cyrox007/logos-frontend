import { escapeBlockText } from './editor-blocks.mjs';
import { prepareEditorHtml, serializeEditor } from './editor-html.mjs';

export const IMPORT_BODY_LIMIT = 512 * 1024;
export const DOCX_SOURCE_LIMIT = 8 * 1024 * 1024;
export const DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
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

export function prepareArticleImport(source, mode, files, preparedMatches = null) {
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
        const preparedKeys = new Set();
        const names = images.map(image => {
            for (const attr of image.attributes)
                if (!['src', 'alt', 'data-logos-import-image', 'loading'].includes(attr.name))
                    throw Error('У изображения есть неподдерживаемый атрибут: ' + attr.name);
            if (image.hasAttribute('loading') && image.getAttribute('loading') !== 'lazy')
                throw Error('У изображения недопустимый атрибут loading.');
            if (preparedMatches) {
                // A verified offline package already has L07 keys. Keep the
                // exact canonical source, not a second serialization.
                const src = image.getAttribute('src') || '';
                const key = src.match(
                    /^\/api\/editor\/import-media\/([a-z0-9][a-z0-9_-]{0,63})$/
                )?.[1];
                const item = preparedMatches.find(match => match.key === key);
                if (
                    !item ||
                    preparedKeys.has(key) ||
                    image.hasAttribute('data-logos-import-image') ||
                    !image.hasAttribute('alt') ||
                    image.getAttribute('alt') !== item.alt ||
                    importFileName(item.name) !== item.name
                )
                    throw Error('Ключ или ALT изображения не совпадает с подготовленным пакетом.');
                preparedKeys.add(key);
                return key;
            }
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
        const { matches, errors } = preparedMatches
            ? {
                  matches: names.map(key => preparedMatches.find(match => match.key === key)),
                  errors: []
              }
            : matchImportFiles(names, files);
        if (
            preparedMatches &&
            (preparedKeys.size !== preparedMatches.length ||
                preparedMatches.length > IMPORT_IMAGE_LIMIT ||
                matches.some(
                    item =>
                        !IMPORT_MIMES.includes(item.file.type) ||
                        item.file.size < 1 ||
                        item.file.size > IMPORT_FILE_LIMIT
                ) ||
                matches.reduce((sum, item) => sum + item.file.size, 0) > IMPORT_TOTAL_LIMIT)
        )
            throw Error('Сопоставление или размер изображений пакета не подтверждены.');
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
                const key = preparedMatches ? matches[count++].key : importKey(count++);
                return `<img src="/api/editor/import-media/${key}" alt="${alt}">`;
            }
        );
        if (count !== images.length || encoder.encode(html).length > IMPORT_BODY_LIMIT)
            throw Error('Проверьте изображения и лимит 512 КиБ.');
        if (preparedMatches) html = source;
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

// Match Python sorted-key UTF-8 JSON literally. Native DOCX bookmark names
// can be Unicode or integer-like keys; rebuilding an object then stringify
// would reorder numeric keys in JS and change an otherwise exact manifest SHA.
export async function importFingerprint(payload) {
    function compare(a, b) {
        const aa = [...a],
            bb = [...b];
        for (let i = 0; i < Math.min(aa.length, bb.length); i++) {
            const diff = aa[i].codePointAt(0) - bb[i].codePointAt(0);
            if (diff) return diff;
        }
        return aa.length - bb.length;
    }
    function ordered(value) {
        if (Array.isArray(value)) return '[' + value.map(ordered).join(',') + ']';
        if (value && typeof value === 'object')
            return (
                '{' +
                Object.keys(value)
                    .sort(compare)
                    .map(key => JSON.stringify(key) + ':' + ordered(value[key]))
                    .join(',') +
                '}'
            );
        const raw = JSON.stringify(value);
        if (raw === undefined || (typeof value === 'number' && !Number.isSafeInteger(value)))
            throw Error('Manifest value is not canonical.');
        return raw;
    }
    return importDigest(ordered(payload));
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
    for (const { key, name, file, sha256: expected } of plan.matches) {
        const sha256 = await importDigest(await file.arrayBuffer());
        if (expected && sha256 !== expected) throw Error('Исходные байты изображения изменились.');
        images.push({ key, name, mime_type: file.type, size_bytes: file.size, sha256 });
    }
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

/** Strict confirmation for the new durable origin preview, not any 2xx. */
export async function expectedOriginFingerprint(payload) {
    const stable = { ...payload };
    delete stable.uid;
    delete stable.origin_preview_token;
    return importFingerprint(stable);
}
export function verifyOriginPlan(value, payload, fingerprint) {
    const src = payload.origin;
    if (
        !value ||
        !src ||
        !['new', 'already_imported', 'origin_conflict'].includes(value.state) ||
        value.request_fingerprint !== fingerprint ||
        !shaPattern.test(value.preview_token || '') ||
        value.source_sha256 !== src.source_sha256 ||
        value.canonical_sha256 !== src.canonical_sha256 ||
        value.source_revision !== src.source_revision ||
        value.source_format !== src.format ||
        value.original_size !==
            (src.format === 'docx' ? src.original_size : encoder.encode(src.original).length) ||
        value.policy_version !== (src.format === 'docx' ? 3 : src.format === 'markdown' ? 2 : 1) ||
        (src.format === 'docx' && value.conversion_sha256 !== src.conversion_sha256)
    )
        return false;
    const noPublication = ['new'].includes(value.state) || value.reason === 'current_owner_changed';
    if (noPublication)
        return (
            (value.state === 'new' ? value.reason === null : value.state === 'origin_conflict') &&
            [
                'publication_id',
                'target_version',
                'current_version',
                'current_state_version',
                'published_version',
                'archived'
            ].every(k => value[k] === null)
        );
    return (
        uuidPattern.test(value.publication_id || '') &&
        value.target_version === 1 &&
        Number.isSafeInteger(value.current_version) &&
        value.current_version >= 1 &&
        Number.isSafeInteger(value.current_state_version) &&
        value.current_state_version >= 0 &&
        (value.published_version === null ||
            (Number.isSafeInteger(value.published_version) &&
                value.published_version >= 1 &&
                value.published_version <= value.current_version)) &&
        typeof value.archived === 'boolean' &&
        (value.state === 'already_imported'
            ? value.reason === null
            : value.state === 'origin_conflict' && value.reason === 'different_revision_or_payload')
    );
}
export function verifyOriginOriginal(value, payload, fingerprint, publicationId) {
    const src = payload.origin;
    return (
        value &&
        src &&
        value.publication_id === publicationId &&
        value.target_version === 1 &&
        value.request_fingerprint === fingerprint &&
        (src.format === 'docx'
            ? value.original === null &&
              value.conversion_sha256 === src.conversion_sha256 &&
              value.original_size === src.original_size
            : value.original === src.original &&
              value.original_size === encoder.encode(src.original).length) &&
        value.source_sha256 === src.source_sha256 &&
        value.canonical_sha256 === src.canonical_sha256 &&
        value.source_revision === src.source_revision &&
        value.source_format === src.format
    );
}

export async function verifyDocxPreview(value, payload) {
    const src = payload.origin;
    return !!(
        value &&
        src?.format === 'docx' &&
        value.source_sha256 === src.source_sha256 &&
        value.original_size === src.original_size &&
        value.canonical_sha256 === src.canonical_sha256 &&
        value.canonical_html === payload.content &&
        value.conversion_sha256 === src.conversion_sha256 &&
        value.manifest?.parser === 'logos-offline-docx/1' &&
        value.manifest.target === 'publication-draft' &&
        (await importFingerprint(value.manifest)) === src.conversion_sha256
    );
}
export function verifyDocxStage(value, origin = null) {
    if (
        origin?.format !== 'docx' &&
        !Object.prototype.hasOwnProperty.call(value || {}, 'docx_ready')
    )
        return true;
    if (typeof value?.docx_ready !== 'boolean') return false;
    return value.docx_ready
        ? shaPattern.test(value.docx_sha256 || '') &&
              (origin?.format !== 'docx' || value.docx_sha256 === origin.source_sha256)
        : value.docx_sha256 === null && value.status !== 'completed';
}
export async function boundedDocxBytes(response, expectedSize) {
    if (!Number.isSafeInteger(expectedSize) || expectedSize < 1 || expectedSize > DOCX_SOURCE_LIMIT)
        throw Error('Размер DOCX недопустим.');
    if (response.headers.get('Content-Type')?.toLowerCase() !== DOCX_MIME)
        throw Error('Формат DOCX не подтверждён.');
    const length = response.headers.get('Content-Length');
    if (length !== null && Number(length) !== expectedSize) throw Error('Размер DOCX не совпал.');
    if (!response.body?.getReader) throw Error('Браузер не поддерживает ограниченное чтение DOCX.');
    const reader = response.body.getReader(),
        chunks = [];
    let size = 0;
    try {
        let finished = false;
        while (!finished) {
            const { done, value } = await reader.read();
            finished = done;
            if (finished) break;
            size += value.byteLength;
            if (size > expectedSize || size > DOCX_SOURCE_LIMIT) {
                await reader.cancel();
                throw Error('Размер DOCX превышен.');
            }
            chunks.push(value);
        }
    } finally {
        reader.releaseLock();
    }
    if (size !== expectedSize) throw Error('Размер DOCX не совпал.');
    return new Blob(chunks, { type: DOCX_MIME });
}
