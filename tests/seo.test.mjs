import test from 'node:test';
import assert from 'node:assert/strict';
import { homeSeo, catalogSeo, categorySeo, articleSeo } from '../src/seo/descriptors.mjs';

const rootUrl = 'https://logos.example/';
const publicationUrl = 'https://logos.example/catalog/history/research';

test('Главная использует URL собственного домена, а не JSInteractive', () => {
    const metadata = homeSeo(rootUrl);
    assert.equal(metadata.url, rootUrl);
    assert.equal(metadata.structuredData['@type'], 'WebSite');
    assert.equal(metadata.structuredData.url, rootUrl);
});

test('У каталога и рубрики разные заголовки и корректные canonical', () => {
    const catalog = catalogSeo(rootUrl + 'catalog');
    const category = categorySeo(
        { title: 'История', description: 'Исследования' },
        rootUrl + 'catalog/history'
    );
    assert.notEqual(catalog.title, category.title);
    assert.equal(category.description, 'Исследования');
    assert.equal(category.structuredData['@type'], 'CollectionPage');
    assert.equal(category.structuredData.url, rootUrl + 'catalog/history');
});

test('Метаданные статьи используют поддерживаемый профиль автора', () => {
    const article = {
        title: 'Исследование',
        excerpt: 'Краткое описание',
        published_at: '2026-11-14T10:00:00Z',
        data: {
            schema: 'logos.article',
            version: 1,
            data: { abstract: 'Аннотация', speaker: 'Автор', keywords: ['история', 'архив'] }
        }
    };
    const metadata = articleSeo(article, publicationUrl, rootUrl);
    assert.equal(metadata.ogType, 'article');
    assert.equal(metadata.description, 'Аннотация');
    assert.equal(metadata.structuredData.author.name, 'Автор');
    assert.equal(metadata.structuredData.keywords, 'история, архив');
    assert.equal(metadata.structuredData.isPartOf.url, rootUrl);
});

test('Неподдерживаемый профиль не попадает в метаданные', () => {
    const article = {
        title: 'Лекция',
        excerpt: 'Описание',
        data: { schema: 'logos.article', version: 2, data: { abstract: 'Чужое поле' } }
    };
    assert.equal(articleSeo(article, publicationUrl, rootUrl).description, 'Описание');
});

test('Канонический адрес использует текущую рубрику, а не адрес перехода; обложка только публичная', async () => {
    const { canonicalArticlePath, publishedCover, authorSeo } = await import(
        '../src/seo/descriptors.mjs'
    );
    const article = {
        id: '05001234-2222-4444-8888-001122334455',
        slug: 'research',
        category: { slug: 'new-history' }
    };
    assert.equal(canonicalArticlePath(article), '/catalog/new-history/research');
    assert.equal(
        canonicalArticlePath({ ...article, category: null }),
        '/catalog/materials/research'
    );
    assert.equal(publishedCover(article, rootUrl), null);
    assert.equal(
        publishedCover(
            { ...article, cover_image: { url: 'https://unknown.example/cover.png' } },
            rootUrl
        ),
        null
    );
    assert.equal(
        publishedCover(
            { ...article, cover_image: { url: '/api/editor/media/123/preview' } },
            rootUrl
        ),
        null
    );
    const path =
        '/api/public/v1/sites/logos/publications/05001234-2222-4444-8888-001122334455/images/12345678-2222-4444-8888-001122334455';
    const metadata = articleSeo(
        {
            ...article,
            title: 'Исследование',
            cover_image: { url: path, alt: 'Подтверждённая обложка' }
        },
        publicationUrl,
        rootUrl
    );
    assert.equal(metadata.image, new URL(path, rootUrl).href);
    assert.equal(metadata.structuredData.image, metadata.image);
    assert.equal(metadata.imageAlt, 'Подтверждённая обложка');
    assert.equal(
        publishedCover({ ...article, id: 'another', cover_image: { url: path } }, rootUrl),
        null
    );
    assert.equal(
        authorSeo({ id: 'alpha', name: 'Автор' }, rootUrl + 'authors/alpha').structuredData
            .mainEntity.name,
        'Автор'
    );
    assert.equal(
        categorySeo(
            { title: 'История', seo_title: 'SEO', seo_description: 'Описание SEO' },
            rootUrl + 'catalog/history'
        ).title,
        'SEO'
    );
});
