<template>
    <main class="article-page">
        <div class="container">
            <PageBreadcrumbs :items="breadcrumbs" />

            <Transition name="content-switch" mode="out-in" @after-enter="buildToc">
                <LoadingSkeleton
                    v-if="isLoading"
                    key="loading"
                    variant="article"
                    label="Загружаем материал…"
                />
                <AsyncState
                    v-else-if="error"
                    key="error"
                    :type="notFound ? 'empty' : 'error'"
                    :title="notFound ? 'Материал не найден' : 'Не удалось открыть материал'"
                    :message="error"
                    :action-label="notFound ? '' : 'Повторить'"
                    @action="loadArticle"
                />
                <div v-else-if="article" key="article" class="article-page__layout">
                    <div
                        v-if="article.content"
                        class="reader-progress"
                        role="progressbar"
                        aria-label="Прогресс чтения статьи"
                        :aria-valuenow="readingPercent"
                        aria-valuemin="0"
                        aria-valuemax="100"
                    >
                        <span :style="{ width: readingPercent + '%' }"></span>
                    </div>
                    <article ref="articleSheet" class="article-sheet">
                        <ArticleHeader
                            :article="article"
                            :profile="profile"
                            :category-title="categoryTitle"
                            :reading-minutes="readingMinutes"
                        />
                        <p
                            v-if="article.reading_context?.spoiler_warning"
                            class="article-sheet__bibliography"
                            role="note"
                        >
                            <strong>Внимание: материал содержит спойлеры.</strong>
                        </p>
                        <div
                            v-if="article.reading_context?.works?.length"
                            class="article-sheet__bibliography"
                        >
                            <strong>Произведения</strong>
                            <ul>
                                <li v-for="work in article.reading_context.works" :key="work.id">
                                    <router-link
                                        :to="{ name: 'work', params: { identifier: work.id } }"
                                        >{{ work.title }}</router-link
                                    >
                                </li>
                            </ul>
                        </div>
                        <ArticleExportActions :article="article" :citation="citation" />
                        <ArticleContent
                            v-if="article.content"
                            ref="articleContent"
                            :html="article.content"
                        />
                        <div v-else class="article-sheet__reading">
                            <AsyncState
                                title="Текст пока недоступен"
                                message="Для этого материала ещё не опубликован основной текст."
                            />
                        </div>
                        <ArticleReadingContext
                            :context="article.reading_context"
                            :slug="article.slug"
                            :sources="bibliography"
                        />
                        <ArticleSources :items="bibliography" />
                        <ArticleRelationships :relations="article.relationships" />
                        <section
                            v-for="collection in article.collections || []"
                            :key="collection.slug"
                            class="article-sheet__bibliography"
                        >
                            <h2>
                                <router-link
                                    :to="{ name: 'project', params: { slug: collection.slug } }"
                                    >{{ collection.title }}</router-link
                                >
                            </h2>
                            <p v-if="collection.previous">
                                <router-link
                                    :to="{
                                        name: 'publication',
                                        params: {
                                            catName: collection.previous.category_slug,
                                            slug: collection.previous.slug
                                        }
                                    }"
                                    >← Предыдущая:
                                    {{
                                        collection.previous.spoiler_warning
                                            ? 'предупреждение о спойлерах'
                                            : collection.previous.title
                                    }}</router-link
                                >
                            </p>
                            <p v-if="collection.next">
                                <router-link
                                    :to="{
                                        name: 'publication',
                                        params: {
                                            catName: collection.next.category_slug,
                                            slug: collection.next.slug
                                        }
                                    }"
                                    >Следующая:
                                    {{
                                        collection.next.spoiler_warning
                                            ? 'предупреждение о спойлерах'
                                            : collection.next.title
                                    }}
                                    →</router-link
                                >
                            </p>
                        </section>
                        <section class="article-sheet__bibliography" v-if="citation">
                            <h2>Как цитировать материал</h2>
                            <p>{{ citation }}</p>
                        </section>
                        <div class="article-sheet__return">
                            <router-link
                                class="text-link"
                                :to="{ name: 'category', params: { catName: categorySlug } }"
                            >
                                ← Вернуться к материалам рубрики
                            </router-link>
                        </div>
                    </article>

                    <ArticleAside
                        :toc-items="tocItems"
                        :active-id="activeId"
                        :can-bookmark="Boolean(bookmarkArticle && article.content)"
                        :bookmarks="articleBookmarks"
                        :bookmark-total="bookmarks.length"
                        :bookmark-message="bookmarkMessage"
                        @bookmark-add="addBookmark"
                        @bookmark-open="syncBookmarks"
                        @bookmark-jump="jumpBookmark"
                        @bookmark-remove="removeBookmark"
                        @bookmark-clear="saveBookmarks([])"
                        @navigate="navigateSection"
                    />
                </div>
                <AsyncState
                    v-else
                    key="empty"
                    title="Материал не найден"
                    message="Возможно, публикация была перемещена или снята с публикации."
                />
            </Transition>
        </div>
    </main>
</template>

<script>
import PublicContentService from '@/API/PublicContentService';
import { applyArticleSeo, applyErrorSeo, canonicalUrl } from '@/seo';
import {
    getPublicationProfile,
    estimateReadingMinutes,
    recommendedCitation
} from '@/domain/publication.mjs';
import { articleHeadingEntries } from '@/domain/toc.mjs';
import {
    BOOKMARK_LIMIT,
    publicationKey,
    readBookmarks,
    bookmarkCookie,
    captureBookmark,
    locateBookmark,
    readingProgress
} from '@/domain/reading-bookmarks.mjs';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import ArticleHeader from '@/components/article/ArticleHeader.vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import ArticleExportActions from '@/components/article/ArticleExportActions.vue';
import ArticleSources from '@/components/article/ArticleSources.vue';
import ArticleReadingContext from '@/components/article/ArticleReadingContext.vue';
import ArticleRelationships from '@/components/article/ArticleRelationships.vue';
import ArticleAside from '@/components/article/ArticleAside.vue';

export default {
    name: 'PublicationPage',
    emits: ['loading-change'],
    components: {
        PageBreadcrumbs,
        ArticleHeader,
        ArticleContent,
        ArticleExportActions,
        ArticleSources,
        ArticleReadingContext,
        ArticleRelationships,
        ArticleAside,
        LoadingSkeleton,
        AsyncState
    },
    data() {
        return {
            isLoading: true,
            error: '',
            notFound: false,
            article: null,
            tocItems: [],
            activeId: '',
            readingPercent: 0,
            bookmarks: [],
            bookmarkMessage: ''
        };
    },
    computed: {
        bookmarkArticle() {
            return publicationKey(this.article?.id);
        },
        articleBookmarks() {
            return this.bookmarks.filter(entry => entry.article === this.bookmarkArticle);
        },
        profile() {
            return getPublicationProfile(this.article);
        },
        categorySlug() {
            return this.article?.category?.slug || this.$route.params.catName;
        },
        categoryTitle() {
            return this.article?.category?.title || 'Материал';
        },
        bibliography() {
            return Array.isArray(this.profile.bibliography) ? this.profile.bibliography : [];
        },
        citation() {
            const route = this.$router.resolve({
                name: 'publication',
                params: {
                    catName: this.categorySlug || 'materials',
                    slug: this.article?.slug || this.$route.params.slug
                }
            });
            return recommendedCitation(this.article, canonicalUrl(route.href));
        },
        readingMinutes() {
            return estimateReadingMinutes(this.article?.content);
        },
        breadcrumbs() {
            return [
                { label: 'Главная', to: { name: 'home' } },
                { label: 'Каталог знаний', to: { name: 'catalog' } },
                {
                    label: this.categoryTitle,
                    to: { name: 'category', params: { catName: this.categorySlug } }
                },
                { label: this.article?.title || 'Материал' }
            ];
        }
    },
    watch: {
        '$route.params.slug'() {
            this.loadArticle();
        },
        '$route.hash'(hash) {
            this.scrollToHash(hash);
        }
    },
    created() {
        this.loadArticle();
    },
    mounted() {
        window.addEventListener('scroll', this.scheduleActiveSection, { passive: true });
        window.addEventListener('resize', this.scheduleActiveSection);
        window.visualViewport?.addEventListener('resize', this.scheduleActiveSection);
    },
    beforeUnmount() {
        window.removeEventListener('scroll', this.scheduleActiveSection);
        window.removeEventListener('resize', this.scheduleActiveSection);
        window.visualViewport?.removeEventListener('resize', this.scheduleActiveSection);
        window.cancelAnimationFrame(this.sectionFrame);
        this.stopReadingObserver();
    },
    methods: {
        readingLine() {
            return Math.min(
                window.innerHeight - 1,
                Math.max(
                    0,
                    document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0
                ) + 18
            );
        },
        stopReadingObserver() {
            this.readingObserver?.disconnect();
            this.tocRoot?.removeEventListener('load', this.scheduleActiveSection, true);
        },
        syncBookmarks() {
            try {
                this.bookmarks = readBookmarks(document.cookie);
            } catch {
                this.bookmarks = [];
            }
        },
        saveBookmarks(entries) {
            if (!this.bookmarkArticle) return;
            try {
                const value = bookmarkCookie(entries);
                if (!value) throw new Error('size');
                document.cookie = value;
                this.syncBookmarks();
                if (JSON.stringify(this.bookmarks) !== JSON.stringify(entries))
                    throw new Error('cookie');
                this.bookmarkMessage = entries.length ? 'Закладки сохранены.' : 'Закладки удалены.';
            } catch {
                this.bookmarkMessage =
                    'Не удалось сохранить закладки. Проверьте разрешение на cookie.';
            }
        },
        addBookmark() {
            if (!this.tocRoot || !this.bookmarkArticle) return;
            this.syncBookmarks();
            const entry = captureBookmark(this.tocRoot, this.bookmarkArticle, this.readingLine());
            if (
                this.articleBookmarks.some(
                    e =>
                        e.anchor === entry.anchor &&
                        Math.abs(e.fraction - entry.fraction) <= 5 &&
                        Math.abs(e.offset - entry.offset) <= 50
                )
            ) {
                this.bookmarkMessage = 'Здесь уже есть закладка.';
                return;
            }
            if (this.bookmarks.length >= BOOKMARK_LIMIT) {
                this.bookmarkMessage = 'Лимит: 12 закладок на устройстве. Удалите ненужные.';
                return;
            }
            this.saveBookmarks([...this.bookmarks, entry]);
        },
        removeBookmark(entry) {
            this.syncBookmarks();
            this.saveBookmarks(
                this.bookmarks.filter(e => !Object.keys(entry).every(key => entry[key] === e[key]))
            );
        },
        jumpBookmark(entry) {
            if (!this.tocRoot || entry.article !== this.bookmarkArticle) return;
            const { target, y } = locateBookmark(this.tocRoot, entry);
            window.scrollTo({ top: window.scrollY + y - this.readingLine(), behavior: 'instant' });
            if (!target.hasAttribute('tabindex')) {
                target.setAttribute('tabindex', '-1');
                target.addEventListener('blur', () => target.removeAttribute('tabindex'), {
                    once: true
                });
            }
            target.focus({ preventScroll: true });
            this.scheduleActiveSection();
        },
        buildToc() {
            const root = this.$refs.articleSheet?.querySelector('.article-sheet__content');
            if (!root || root === this.tocRoot) return;
            this.stopReadingObserver();
            this.tocRoot = root;
            this.syncBookmarks();
            if (typeof ResizeObserver !== 'undefined') {
                this.readingObserver = new ResizeObserver(this.scheduleActiveSection);
                this.readingObserver.observe(root);
                this.readingObserver.observe(this.$refs.articleSheet);
                const header = document.querySelector('.site-header');
                if (header) this.readingObserver.observe(header);
            }
            root.addEventListener('load', this.scheduleActiveSection, true);
            this.tocItems = this.$refs.articleContent.buildToc();
            const headings = new Map(
                articleHeadingEntries(root).map(({ heading }) => [heading.id, heading])
            );
            this.sectionNodes = new Map(this.tocItems.map(({ id }) => [id, headings.get(id)]));
            this.scrollToHash(this.$route.hash);
            this.scheduleActiveSection();
        },
        scheduleActiveSection() {
            if (this.sectionFrame) return;
            this.sectionFrame = window.requestAnimationFrame(() => {
                this.sectionFrame = 0;
                if (this.tocRoot)
                    this.readingPercent = readingProgress(
                        this.tocRoot.getBoundingClientRect(),
                        this.readingLine(),
                        window.innerHeight
                    );
                // At the end of a short article a selected heading can be visible
                // without ever reaching the usual scroll threshold.
                const linkedId = this.$route.hash.slice(1);
                const linkedHeading = this.sectionNodes?.get(linkedId);
                const scroller = document.scrollingElement;
                if (
                    linkedHeading &&
                    scroller &&
                    scroller.scrollHeight - scroller.clientHeight - scroller.scrollTop <= 2
                ) {
                    const { top, bottom } = linkedHeading.getBoundingClientRect();
                    if (bottom > 0 && top < scroller.clientHeight) {
                        this.activeId = linkedId;
                        return;
                    }
                }
                let active = this.tocItems[0]?.id || '';
                for (const [id, heading] of this.sectionNodes || []) {
                    if (heading.getBoundingClientRect().top > 140) break;
                    active = id;
                }
                this.activeId = active;
            });
        },
        scrollToHash(hash) {
            if (!hash) return;
            const id = hash.slice(1);
            const target = this.sectionNodes?.get(id) || document.getElementById(id);
            if (target && this.$refs.articleSheet?.contains(target)) {
                target.scrollIntoView({ block: 'start', behavior: 'instant' });
                this.scheduleActiveSection();
            }
        },
        async navigateSection(id) {
            const hash = '#' + id;
            if (this.$route.hash !== hash) {
                await this.$router.push({ path: this.$route.path, query: this.$route.query, hash });
            } else {
                this.scrollToHash(hash);
            }
            const heading = this.sectionNodes?.get(id);
            if (!heading) return;
            if (!heading.hasAttribute('tabindex')) {
                heading.setAttribute('tabindex', '-1');
                heading.addEventListener('blur', () => heading.removeAttribute('tabindex'), {
                    once: true
                });
            }
            heading.focus({ preventScroll: true });
        },
        async loadArticle() {
            const slug = this.$route.params.slug;
            const requestedPath = this.$route.path;
            this.$emit('loading-change', true);
            this.isLoading = true;
            this.article = null;
            this.tocItems = [];
            this.activeId = '';
            this.sectionNodes = null;
            this.stopReadingObserver();
            this.tocRoot = null;
            this.readingPercent = 0;
            this.bookmarks = [];
            this.bookmarkMessage = '';
            this.error = '';
            this.notFound = false;
            try {
                const response = await PublicContentService.getPublication(slug);
                if (requestedPath !== this.$route.path) return;
                if (!response.data?.item) {
                    this.notFound = true;
                    this.error = 'Проверьте адрес или вернитесь в каталог.';
                    applyErrorSeo('Материал не найден');
                    return;
                }
                const article = response.data.item;
                const category = article.category?.slug || 'materials';
                if (category !== this.$route.params.catName) {
                    await this.$router.replace({
                        name: 'publication',
                        params: { catName: category, slug },
                        hash: this.$route.hash,
                        query: this.$route.query
                    });
                    return;
                }
                this.article = article;
                applyArticleSeo(this.article);
            } catch (error) {
                if (requestedPath !== this.$route.path) return;
                console.error(error);
                this.notFound = error?.response?.status === 404;
                applyErrorSeo(
                    this.notFound ? 'Материал не найден' : 'Материал временно недоступен'
                );
                this.error = this.notFound
                    ? 'Проверьте адрес или вернитесь в каталог.'
                    : 'Проверьте соединение и повторите попытку.';
            } finally {
                if (requestedPath === this.$route.path) {
                    this.isLoading = false;
                    this.$emit('loading-change', false);
                    await this.$nextTick();
                    if (requestedPath === this.$route.path) {
                        this.buildToc();
                    }
                }
            }
        }
    }
};
</script>
