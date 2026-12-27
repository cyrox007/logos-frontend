import {
    homeSeo,
    catalogSeo,
    categorySeo,
    articleSeo,
    authorSeo,
    canonicalArticlePath
} from '@/seo/descriptors.mjs';

function ensureMeta(selector, attributes) {
    let node = document.head.querySelector(selector);
    if (!node) {
        node = document.createElement('meta');
        Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
        document.head.appendChild(node);
    }
    return node;
}

function setCanonical(url) {
    let node = document.head.querySelector('link[rel="canonical"]');
    if (!node) {
        node = document.createElement('link');
        node.setAttribute('rel', 'canonical');
        document.head.appendChild(node);
    }
    node.setAttribute('href', url);
}

function setStructuredData(data) {
    let node = document.head.querySelector('script[data-logos-seo="page"]');
    if (!node) {
        node = document.createElement('script');
        node.type = 'application/ld+json';
        node.dataset.logosSeo = 'page';
        document.head.appendChild(node);
    }
    node.textContent = JSON.stringify(data);
}

export function canonicalUrl(path = window.location.pathname) {
    const configured = document.head.querySelector('meta[name="logos-canonical-origin"]')?.content;
    return new URL(path, configured || window.location.origin).toString();
}
function clearRobots() {
    document.head.querySelector('meta[name="robots"]')?.remove();
}
function setNoindex() {
    ensureMeta('meta[name="robots"]', { name: 'robots' }).setAttribute(
        'content',
        'noindex, nofollow'
    );
}
export function applyErrorSeo(title) {
    document.title = `${title} | Logos`;
    setNoindex();
    document.head.querySelector('link[rel="canonical"]')?.remove();
    document.head.querySelector('script[data-logos-seo="page"]')?.remove();
    document.head.querySelectorAll('meta[property^="og:"]').forEach(node => node.remove());
    ensureMeta('meta[name="description"]', { name: 'description' }).setAttribute('content', title);
}

// Единственная точка обновления title, canonical, OpenGraph и JSON-LD.
function applySeo(metadata) {
    clearRobots();
    document.title = metadata.title;
    ensureMeta('meta[name="description"]', { name: 'description' }).setAttribute(
        'content',
        metadata.description
    );
    setCanonical(metadata.url);

    const properties = {
        'og:type': metadata.ogType,
        'og:site_name': 'Logos',
        'og:title': metadata.title,
        'og:description': metadata.description,
        'og:url': metadata.url
    };
    Object.entries(properties).forEach(([property, value]) => {
        ensureMeta(`meta[property="${property}"]`, { property }).setAttribute('content', value);
    });

    if (metadata.image) {
        ensureMeta('meta[property="og:image"]', { property: 'og:image' }).setAttribute(
            'content',
            metadata.image
        );
    } else document.head.querySelector('meta[property="og:image"]')?.remove();
    if (metadata.image && metadata.imageAlt)
        ensureMeta('meta[property="og:image:alt"]', { property: 'og:image:alt' }).setAttribute(
            'content',
            metadata.imageAlt
        );
    else document.head.querySelector('meta[property="og:image:alt"]')?.remove();
    setStructuredData(metadata.structuredData);
}

export function applyHomeSeo(settings = {}) {
    const metadata = homeSeo(canonicalUrl('/'));
    if (settings.seo_title) metadata.title = settings.seo_title;
    if (settings.seo_description !== undefined) metadata.description = settings.seo_description;
    if (settings.site_name) metadata.structuredData.name = settings.site_name;
    metadata.structuredData.description = metadata.description;
    applySeo(metadata);
}

export function applyCatalogSeo() {
    applySeo(catalogSeo(canonicalUrl('/catalog')));
}

export function applyCategorySeo(category) {
    const params = new URLSearchParams(window.location.search);
    const filtered = ['q', 'from', 'to', 'origin'].some(key => !!params.get(key));
    const page = Number(params.get('page') || 1);
    const path =
        window.location.pathname +
        (!filtered && Number.isSafeInteger(page) && page > 1 ? '?page=' + page : '');
    applySeo(categorySeo(category, canonicalUrl(path)));
    if (filtered) setNoindex();
}

export function applyArticleSeo(article) {
    applySeo(articleSeo(article, canonicalUrl(canonicalArticlePath(article)), canonicalUrl('/')));
}

export function applyAuthorSeo(author) {
    if (!author) return applyErrorSeo('Автор не найден');
    applySeo(authorSeo(author, canonicalUrl('/authors/' + encodeURIComponent(author.id))));
}

export function applyProjectSeo(project) {
    const url = canonicalUrl('/projects/' + encodeURIComponent(project.slug));
    applySeo({
        title: project.title + ' | Logos',
        description: project.description || project.title,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'CollectionPage',
            name: project.title,
            url
        }
    });
}

export function applyReferenceSeo(title, path, page = 1) {
    const url = canonicalUrl(path + (page > 1 ? '?page=' + page : ''));
    applySeo({
        title: title + ' | Logos',
        description: title,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'CollectionPage',
            name: title,
            url
        }
    });
}
