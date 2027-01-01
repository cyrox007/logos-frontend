<template>
    <header class="article-sheet__header">
        <span class="eyebrow">{{ categoryTitle }}</span>
        <h1>{{ article.title }}</h1>
        <div
            v-if="
                article.categories?.length && (article.categories.length > 1 || !article.category)
            "
            class="article-sheet__keywords"
            aria-label="Рубрики"
        >
            <router-link
                v-for="row in article.categories"
                :key="row.id"
                class="article-sheet__keyword"
                :to="{ name: 'category', params: { catName: row.slug } }"
                >{{ row.title }}</router-link
            >
        </div>
        <img
            v-if="publicCover(article)"
            class="article-header-cover"
            :src="publicCover(article).url"
            :alt="publicCover(article).alt"
        />
        <p v-if="articleLead" class="article-sheet__lead">{{ articleLead }}</p>
        <div class="article-sheet__metadata">
            <span v-if="profile.authors?.length"
                ><strong>{{ profile.authors.length === 1 ? 'Автор' : 'Авторы' }}</strong>
                <template v-for="(author, index) in profile.authors" :key="author.id"
                    ><span v-if="index">, </span
                    ><router-link :to="{ name: 'author', params: { authorId: author.id } }">{{
                        author.name
                    }}</router-link></template
                >
            </span>
            <span v-else-if="profile.speaker"><strong>Автор</strong> {{ profile.speaker }}</span>
            <span v-if="article.published_at || readingMinutes" class="article-reading-meta">
                <time v-if="article.published_at" :datetime="article.published_at">
                    <span class="sr-only">Опубликовано: </span
                    >{{ formatPublicationDate(article.published_at) }}
                </time>
                <span v-if="article.published_at && readingMinutes" aria-hidden="true">·</span>
                <span v-if="readingMinutes" class="article-reading-duration">
                    <span class="sr-only">Время чтения: </span>≈ {{ readingMinutes }} мин
                </span>
            </span>
            <time
                v-if="
                    article.edition_published_at &&
                    article.edition_published_at !== article.published_at
                "
                :datetime="article.edition_published_at"
                ><strong>Редакция</strong>
                {{ formatPublicationDate(article.edition_published_at) }}</time
            >
            <span v-if="profile.classification?.publication_type"
                ><strong>Тип</strong> {{ profile.classification.publication_type.name }}</span
            >
            <span v-if="['author', 'archive'].includes(profile.classification?.origin)"
                ><strong>Происхождение</strong>
                {{
                    profile.classification.origin === 'author'
                        ? 'Авторская работа'
                        : 'Архивный материал'
                }}</span
            >
            <span v-if="originSource"
                ><strong>Источник происхождения</strong>
                <router-link :to="{ name: 'source', params: { identifier: originSource.id } }">{{
                    originSource.work_title || originSource.description
                }}</router-link></span
            >
            <time
                v-if="profile.classification?.checked_on"
                :datetime="profile.classification.checked_on"
                ><strong>Проверено</strong>
                {{ formatPublicationDate(profile.classification.checked_on + 'T12:00:00') }}</time
            >
        </div>
        <div v-if="keywords.length" class="article-sheet__keywords" aria-label="Ключевые слова">
            <span v-for="keyword in keywords" :key="keyword" class="article-sheet__keyword">{{
                keyword
            }}</span>
        </div>
    </header>
</template>

<script>
import { publicCover } from '@/domain/public-media.mjs';
import { formatPublicationDate } from '@/domain/publication.mjs';

export default {
    name: 'ArticleHeader',
    props: {
        article: { type: Object, required: true },
        profile: { type: Object, required: true },
        categoryTitle: { type: String, required: true },
        readingMinutes: { type: Number, default: 0 }
    },
    computed: {
        originSource() {
            return (
                this.profile.bibliography?.find(
                    row => row.id === this.profile.classification?.origin_source_id
                ) || null
            );
        },
        articleLead() {
            return this.profile.abstract || this.article.excerpt || '';
        },
        keywords() {
            return Array.isArray(this.profile.keywords) ? this.profile.keywords : [];
        }
    },
    methods: { formatPublicationDate, publicCover }
};
</script>

<style scoped>
.article-header-cover {
    display: block;
    width: 100%;
    max-height: 32rem;
    object-fit: contain;
    margin-block: 1rem;
    border-radius: 8px;
}
</style>
