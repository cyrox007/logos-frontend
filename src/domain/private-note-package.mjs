/** M13.5.1: verify an offline prepared kit, never unzip or upload automatically. */
import { importFingerprint, DOCX_MIME, DOCX_SOURCE_LIMIT } from './editor-article-import.mjs';
const MiB = 1024 * 1024;
const hash = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
const unitKey = value => typeof value === 'string' && /^[a-z0-9][a-z0-9_-]{0,63}$/.test(value);
const originKey = (value, limit) =>
    typeof value === 'string' && value.length <= limit && /^[A-Za-z0-9_.:-]+$/.test(value);
const size = (value, max) => Number.isSafeInteger(value) && value > 0 && value <= max;
const fields = (obj, expected) =>
    !!obj &&
    typeof obj === 'object' &&
    !Array.isArray(obj) &&
    JSON.stringify(Object.keys(obj).sort()) === JSON.stringify([...expected].sort());
const require = condition => {
    if (!condition) throw Error('private_package_invalid');
};
const decode = bytes => new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
export async function checksum(bytes) {
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), b =>
        b.toString(16).padStart(2, '0')
    ).join('');
}
async function readFile(file, limit, expectedSize = null, expectedSha = null) {
    require(file &&
        size(file.size, limit) &&
        (expectedSize === null || file.size === expectedSize));
    const data = await file.arrayBuffer();
    require(data.byteLength === file.size &&
        (expectedSha === null || (await checksum(data)) === expectedSha));
    return data;
}
function identity(value) {
    return (
        fields(value, ['provider', 'document_key', 'tab_key', 'logical_role', 'source_revision']) &&
        ['local', 'google_docs_export'].includes(value.provider) &&
        originKey(value.document_key, 160) &&
        originKey(value.tab_key, 160) &&
        originKey(value.logical_role, 80) &&
        originKey(value.source_revision, 160)
    );
}
function sameIdentity(a, b) {
    return identity(a) && identity(b) && Object.keys(a).every(field => a[field] === b[field]);
}
function pathFiles(list) {
    const files = new Map(),
        folded = new Set();
    let directory = null,
        total = 0;
    require(list.length > 0 && list.length <= 384);
    for (const file of list) {
        const path = file.webkitRelativePath;
        require(typeof path === 'string' && path.includes('/') && path.length <= 512);
        const first = path.indexOf('/'),
            root = path.slice(0, first),
            name = path.slice(first + 1);
        require(root && (directory === null || root === directory));
        directory = root;
        require(/^[A-Za-z0-9][A-Za-z0-9_.-]*(?:\/[A-Za-z0-9][A-Za-z0-9_.-]*)*$/.test(name) &&
            !folded.has(name.toLowerCase()) &&
            size(file.size, 24 * MiB));
        folded.add(name.toLowerCase());
        files.set(name, file);
        total += file.size;
        require(total <= 90 * MiB);
    }
    return files;
}
function readJson(data) {
    return JSON.parse(decode(data));
}
const INDEX_KEYS = [
    'parser',
    'archive_size',
    'archive_sha256',
    'archive_file',
    'source_manifest_sha256',
    'units',
    'not_uploaded'
];
const ROW_KEYS = ['key', 'manifest_file', 'manifest_sha256', 'original_sha256', 'canonical_sha256'];
const UNIT_KEYS = [
    'key',
    'identity',
    'target',
    'title',
    'source_format',
    'original_file',
    'original_path',
    'original_sha256',
    'original_size',
    'canonical_format',
    'canonical_file',
    'canonical_sha256',
    'canonical_size',
    'conversion',
    'media',
    'image_refs',
    'not_uploaded'
];
const SOURCE_KEYS = ['key', 'identity', 'target', 'title', 'format', 'source', 'images'];
const FORMATS = ['txt', 'html', 'markdown', 'docx'];
const suffix = { txt: 'txt', html: 'html', markdown: 'md', docx: 'docx' };
const validTitle = value =>
    typeof value === 'string' &&
    [...value].length <= 255 &&
    ![...value].some(char => char.charCodeAt(0) < 32);

export async function openNoteKit(list) {
    const files = pathFiles(list);
    const index = readJson(await readFile(files.get('manifest.json'), 256 * 1024));
    require(fields(index, INDEX_KEYS) &&
        index.parser === 'logos-offline-package/1' &&
        index.not_uploaded === true &&
        index.archive_file === 'original.zip' &&
        size(index.archive_size, 24 * MiB) &&
        hash(index.archive_sha256) &&
        hash(index.source_manifest_sha256) &&
        Array.isArray(index.units) &&
        index.units.length > 0 &&
        index.units.length <= 32);
    await readFile(
        files.get(index.archive_file),
        24 * MiB,
        index.archive_size,
        index.archive_sha256
    );
    const source = readJson(
        await readFile(
            files.get('source-manifest.json'),
            256 * 1024,
            null,
            index.source_manifest_sha256
        )
    );
    require(fields(source, ['format', 'units']) &&
        source.format === 'logos-research-package-v1' &&
        Array.isArray(source.units) &&
        source.units.length === index.units.length);
    const units = [],
        keys = new Set(),
        origins = new Set();
    const allowed = new Set(['manifest.json', 'source-manifest.json', 'original.zip']);
    for (const [i, row] of index.units.entries()) {
        require(fields(row, ROW_KEYS) &&
            unitKey(row.key) &&
            !keys.has(row.key) &&
            row.manifest_file === 'units/' + row.key + '/manifest.json' &&
            hash(row.manifest_sha256) &&
            hash(row.original_sha256) &&
            hash(row.canonical_sha256));
        keys.add(row.key);
        const meta = readJson(
            await readFile(files.get(row.manifest_file), 2 * MiB, null, row.manifest_sha256)
        );
        const declared = source.units[i];
        require(fields(meta, UNIT_KEYS) &&
            fields(declared, SOURCE_KEYS) &&
            meta.key === row.key &&
            declared.key === row.key &&
            sameIdentity(meta.identity, declared.identity) &&
            ['note', 'publication-draft'].includes(meta.target) &&
            meta.target === declared.target &&
            validTitle(meta.title) &&
            meta.title === declared.title &&
            FORMATS.includes(meta.source_format) &&
            meta.source_format === declared.format &&
            meta.not_uploaded === true &&
            fields(declared.source, ['path', 'size', 'sha256']) &&
            meta.original_path === declared.source.path &&
            typeof meta.original_path === 'string' &&
            /^(?:[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\/){1,4}[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$/.test(
                meta.original_path
            ) &&
            meta.original_file.toLowerCase() === 'original.' + suffix[meta.source_format] &&
            meta.original_sha256 === row.original_sha256 &&
            meta.original_sha256 === declared.source.sha256 &&
            size(meta.original_size, meta.source_format === 'docx' ? 16 * MiB : 512 * 1024) &&
            meta.original_size === declared.source.size &&
            meta.canonical_sha256 === row.canonical_sha256 &&
            size(meta.canonical_size, 512 * 1024) &&
            ['text', 'html'].includes(meta.canonical_format) &&
            meta.canonical_file ===
                (meta.canonical_format === 'html' ? 'canonical.html' : 'canonical.txt') &&
            Array.isArray(meta.media) &&
            meta.media.length <= 256 &&
            Array.isArray(meta.image_refs) &&
            meta.image_refs.length <= 48 &&
            Array.isArray(declared.images) &&
            declared.images.length <= 48);
        const origin = JSON.stringify(
            ['provider', 'document_key', 'tab_key', 'logical_role'].map(k => meta.identity[k])
        );
        require(!origins.has(origin));
        origins.add(origin);
        const prefix = 'units/' + row.key + '/';
        const originalPath = prefix + meta.original_file,
            canonicalPath = prefix + meta.canonical_file;
        allowed.add(row.manifest_file);
        allowed.add(originalPath);
        allowed.add(canonicalPath);
        require(files.get(originalPath)?.size === meta.original_size &&
            files.get(canonicalPath)?.size === meta.canonical_size);
        for (const image of meta.media) {
            require(image &&
                typeof image.file === 'string' &&
                /^media\/[0-9a-f]{64}\.(png|jpg|webp)$/.test(image.file) &&
                hash(image.sha256) &&
                image.file.slice(6, 70) === image.sha256 &&
                size(image.size, 4 * MiB) &&
                files.get(prefix + image.file)?.size === image.size);
            allowed.add(prefix + image.file);
        }
        const supported =
            meta.target === 'note' &&
            FORMATS.includes(meta.source_format) &&
            (meta.source_format !== 'docx' ||
                (meta.canonical_format === 'html' &&
                    meta.conversion?.parser === 'logos-offline-docx/1' &&
                    meta.conversion.target === 'note')) &&
            meta.media.length === 0 &&
            meta.image_refs.length === 0 &&
            declared.images.length === 0 &&
            size(meta.original_size, meta.source_format === 'docx' ? DOCX_SOURCE_LIMIT : 131072) &&
            size(meta.canonical_size, 131072);
        const articleSupported =
            meta.target === 'publication-draft' &&
            meta.canonical_format === 'html' &&
            (meta.source_format === 'docx'
                ? size(meta.original_size, DOCX_SOURCE_LIMIT) &&
                  declared.images.length === 0 &&
                  meta.conversion?.parser === 'logos-offline-docx/1' &&
                  meta.conversion.target === 'publication-draft'
                : ['txt', 'html', 'markdown'].includes(meta.source_format) &&
                  (meta.source_format === 'html' ||
                      (!meta.media.length && !meta.image_refs.length && !declared.images.length)));
        units.push({
            articleSupported,
            declaredImages: declared.images,
            key: row.key,
            title: meta.title,
            target: meta.target,
            format: meta.source_format,
            supported,
            meta,
            originalPath,
            canonicalPath
        });
    }
    require(files.size === allowed.size && [...files.keys()].every(name => allowed.has(name)));
    // No original source leaves the client until the user explicitly chooses
    // one unit, then uses the existing authorized preview/commit flow.
    return { files, units };
}

export async function loadNoteKitUnit(kit, key) {
    const item = kit.units.find(x => x.key === key);
    require(item?.supported);
    const { meta } = item;
    const original = await readFile(
        kit.files.get(item.originalPath),
        item.format === 'docx' ? DOCX_SOURCE_LIMIT : 131072,
        meta.original_size,
        meta.original_sha256
    );
    const canonical = await readFile(
        kit.files.get(item.canonicalPath),
        131072,
        meta.canonical_size,
        meta.canonical_sha256
    );
    if (item.format === 'docx') {
        require(meta.conversion?.parser === 'logos-offline-docx/1' &&
            meta.conversion.target === 'note' &&
            meta.canonical_format === 'html' &&
            Array.isArray(meta.conversion.media) &&
            !meta.conversion.media.length &&
            Array.isArray(meta.conversion.image_refs) &&
            !meta.conversion.image_refs.length &&
            decode(canonical).trim());
        return {
            key,
            title: meta.title,
            identity: meta.identity,
            raw: '',
            format: 'docx',
            sourceSha: meta.original_sha256,
            canonicalSha: meta.canonical_sha256,
            conversionSha: await importFingerprint(meta.conversion),
            native: meta.conversion,
            originalSize: meta.original_size,
            name: meta.original_file,
            docxFile: new File([original], meta.original_file, { type: DOCX_MIME })
        };
    }
    const raw = decode(original);
    require(raw.trim() && (await checksum(new TextEncoder().encode(raw))) === meta.original_sha256);
    if (item.format === 'markdown') {
        require(meta.canonical_format === 'html' &&
            meta.conversion?.sha256 === meta.canonical_sha256);
        require(decode(canonical).trim());
    } else {
        require(meta.conversion === null &&
            meta.canonical_sha256 === meta.original_sha256 &&
            meta.canonical_format === (item.format === 'txt' ? 'text' : 'html'));
    }
    return {
        key,
        title: meta.title,
        identity: meta.identity,
        raw,
        format: item.format === 'txt' ? 'text' : item.format,
        sourceSha: meta.original_sha256,
        canonicalSha: meta.canonical_sha256,
        originalSize: meta.original_size,
        name: meta.original_file
    };
}

/** Preserve exact source/manifest and the existing L07 keys. */
export async function loadArticleKitUnit(kit, key) {
    const item = kit.units.find(x => x.key === key);
    require(item?.articleSupported);
    const { meta } = item,
        docx = item.format === 'docx';
    const original = await readFile(
        kit.files.get(item.originalPath),
        docx ? DOCX_SOURCE_LIMIT : 512 * 1024,
        meta.original_size,
        meta.original_sha256
    );
    const canonical = await readFile(
        kit.files.get(item.canonicalPath),
        512 * 1024,
        meta.canonical_size,
        meta.canonical_sha256
    );
    const html = decode(canonical);
    require(html.trim() &&
        (await checksum(new TextEncoder().encode(html))) === meta.canonical_sha256);
    let origin,
        docxFile = null;
    if (docx) {
        require(meta.conversion?.parser === 'logos-offline-docx/1' &&
            meta.conversion.target === 'publication-draft' &&
            Array.isArray(meta.conversion.media) &&
            Array.isArray(meta.conversion.image_refs) &&
            (await importFingerprint(meta.conversion.media)) ===
                (await importFingerprint(meta.media)) &&
            (await importFingerprint(meta.conversion.image_refs)) ===
                (await importFingerprint(meta.image_refs)));
        origin = {
            ...meta.identity,
            format: 'docx',
            original_size: meta.original_size,
            source_sha256: meta.original_sha256,
            canonical_sha256: meta.canonical_sha256,
            conversion_sha256: await importFingerprint(meta.conversion)
        };
        docxFile = new File([original], meta.original_file, { type: DOCX_MIME });
    } else {
        const raw = decode(original);
        require(raw.trim() &&
            (await checksum(new TextEncoder().encode(raw))) === meta.original_sha256);
        if (item.format === 'markdown') require(meta.conversion?.sha256 === meta.canonical_sha256);
        else
            require(meta.conversion === null &&
                (item.format !== 'html' || meta.original_sha256 === meta.canonical_sha256));
        origin = {
            ...meta.identity,
            format: item.format === 'txt' ? 'text' : item.format,
            original: raw,
            source_sha256: meta.original_sha256,
            canonical_sha256: meta.canonical_sha256
        };
    }
    const matches = [],
        seen = new Set(),
        used = new Set(),
        cached = new Map(),
        prefix = 'units/' + key + '/';
    async function bytesFor(media) {
        let bytes = cached.get(media.file);
        if (!bytes) {
            bytes = await readFile(
                kit.files.get(prefix + media.file),
                4 * MiB,
                media.size,
                media.sha256
            );
            cached.set(media.file, bytes);
        }
        require(bytes.byteLength === media.size && media.file.slice(6, 70) === media.sha256);
        return bytes;
    }
    for (const ref of meta.image_refs) {
        require(ref &&
            unitKey(ref.key) &&
            !seen.has(ref.key) &&
            hash(ref.sha256) &&
            typeof ref.alt === 'string' &&
            [...ref.alt].length <= 300 &&
            typeof ref.file === 'string');
        seen.add(ref.key);
        const declared = docx
            ? { file: { path: ref.path, size: ref.size, sha256: ref.sha256 } }
            : item.declaredImages.find(x => x?.key === ref.key);
        require(declared &&
            (docx || fields(declared, ['key', 'file'])) &&
            fields(declared.file, ['path', 'sha256', 'size']) &&
            declared.file.sha256 === ref.sha256);
        const media = meta.media.find(
            x => x.path === declared.file.path && x.file === ref.file && x.sha256 === ref.sha256
        );
        require(media &&
            media.size === declared.file.size &&
            ['image/png', 'image/jpeg', 'image/webp'].includes(media.mime) &&
            typeof media.path === 'string' &&
            /^[A-Za-z0-9][A-Za-z0-9_.-]*(?:\/[A-Za-z0-9][A-Za-z0-9_.-]*)*$/.test(media.path));
        if (docx) require(media.referenced === true && media.mime === ref.mime);
        used.add(media.path);
        const bytes = await bytesFor(media),
            name = media.path.split('/').pop();
        matches.push({
            key: ref.key,
            name,
            alt: ref.alt,
            sha256: ref.sha256,
            file: new File([bytes], name, { type: media.mime })
        });
    }
    if (docx) {
        require(item.declaredImages.length === 0 &&
            new Set(meta.media.map(x => x.path)).size === meta.media.length &&
            meta.media.every(
                x => typeof x.referenced === 'boolean' && x.referenced === used.has(x.path)
            ));
        // Unused native images are preserved only in the exact original/kit,
        // never sent to the media library; independently verify their kit bytes.
        for (const media of meta.media) await bytesFor(media);
    } else
        require(meta.image_refs.length === item.declaredImages.length &&
            used.size === meta.media.length &&
            meta.media.every(x => used.has(x.path)));
    return { key, title: meta.title, html, matches, origin, docxFile };
}
