import { getPublicationProfile } from '../domain/publication.mjs';

// Данные для поисковых систем формируются без обращения к DOM.
export function homeSeo(url) {
    const title = 'Православие и Логос — православная библиотека';
    const description =
        'Священное Писание, святоотеческие толкования, богослужение и история Православной Церкви.';
    return {
        title,
        description,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'WebSite',
            name: 'Logos',
            url,
            description
        }
    };
}

export function catalogSeo(url) {
    const title = 'База знаний | Logos';
    const description = 'Рубрики, статьи, исследования и источники библиотеки Logos.';
    return {
        title,
        description,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'CollectionPage',
            name: title,
            url,
            description
        }
    };
}

export function categorySeo(category, url) {
    const name = category?.title || 'База знаний';
    const title = category?.seo_title?.trim() || category?.seo?.title?.trim() || `${name} | Logos`;
    const description =
        category?.seo_description?.trim() ||
        category?.seo?.description?.trim() ||
        category?.description?.trim() ||
        `Материалы рубрики «${name}» на Logos.`;
    return {
        title,
        description,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'CollectionPage',
            name: title,
            url,
            description
        }
    };
}

export function articleSeo(article, url, rootUrl) {
    const profile = getPublicationProfile(article);
    const title = article.seo?.title?.trim() || `${article.title} | Logos`;
    const description =
        article.seo?.description?.trim() ||
        profile.abstract?.trim() ||
        article.excerpt?.trim() ||
        `Материал «${article.title}» на Logos.`;
    const cover = publishedCover(article, rootUrl);
    return {
        title,
        description,
        url,
        ogType: 'article',
        image: cover,
        imageAlt: cover ? article.cover_image?.alt || null : null,
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'Article',
            headline: article.title,
            description,
            url,
            datePublished: article.published_at || undefined,
            image: cover || undefined,
            dateModified: article.edition_published_at || undefined,
            keywords: Array.isArray(profile.keywords) ? profile.keywords.join(', ') : undefined,
            author: profile.authors?.length
                ? profile.authors.map(author => ({
                      '@type': 'Person',
                      name: author.name,
                      url: new URL('/authors/' + encodeURIComponent(author.id), rootUrl).href
                  }))
                : profile.speaker
                ? { '@type': 'Person', name: profile.speaker }
                : undefined,
            isPartOf: { '@type': 'WebSite', name: 'Logos', url: rootUrl }
        }
    };
}

// Published cover may only refer to an approved same-origin publication image.
export function publishedCover(article, rootUrl) {
    const path = article?.cover_image?.url;
    const match =
        typeof path === 'string' &&
        path.match(
            /^\/api\/public\/v1\/sites\/logos\/publications\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\/images\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u
        );
    if (!match || match[1] !== article.id) return null;
    return new URL(path, rootUrl).href;
}

function pathSegment(value) {
    return encodeURIComponent(value).replace(
        /[!'()*]/g,
        char => '%' + char.charCodeAt(0).toString(16).toUpperCase()
    );
}

export function canonicalArticlePath(article) {
    return (
        '/catalog/' +
        pathSegment(article?.category?.slug || 'materials') +
        '/' +
        pathSegment(article.slug)
    );
}

export function authorSeo(author, url) {
    const description = String(author?.biography || author?.name || '')
        .trim()
        .slice(0, 500);
    return {
        title: `${author.name} | Logos`,
        description,
        url,
        ogType: 'website',
        structuredData: {
            '@context': 'https://schema.org',
            '@type': 'ProfilePage',
            url,
            mainEntity: { '@type': 'Person', name: author.name }
        }
    };
}
