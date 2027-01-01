// Runtime metadata is sent only by the hosted editor shell; no custom path is built into JS.
const reserved = new Set([
    'api',
    'static',
    'js',
    'css',
    'img',
    'fonts',
    'assets',
    'auth',
    'logos-editor-assets',
    'catalog',
    'materials',
    'lecture',
    'authors',
    'projects',
    'works',
    'sources',
    'info',
    'dictionary',
    'openapi',
    'docs',
    'redoc',
    'robots',
    'sitemap',
    'favicon'
]);

export function resolveEditorEntryPath(value) {
    // Missing metadata is the legacy/standalone editor build. An explicit empty
    // marker disables this route (for instance the hosted editor's own 404 page).
    if (value === undefined) return '/editor';
    if (
        typeof value !== 'string' ||
        value !== value.trim() ||
        !/^\/[a-z0-9][a-z0-9-]{2,63}$/.test(value) ||
        reserved.has(value.slice(1))
    )
        return null;
    return value;
}
