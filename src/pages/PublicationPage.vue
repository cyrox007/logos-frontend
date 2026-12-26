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
                    <article ref="articleSheet" class="article-sheet">
                        <ArticleHeader
                            :article="article"
                            :profile="profile"
                            :category-title="categoryTitle"
                            :reading-minutes="readingMinutes"
                        />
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
                        <ArticleSources :items="bibliography" />
                        <ArticleRelationships :relations="article.relationships" />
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
import { ARTICLE_HEADINGS } from '@/domain/toc.mjs';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import ArticleHeader from '@/components/article/ArticleHeader.vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import ArticleExportActions from '@/components/article/ArticleExportActions.vue';
import ArticleSources from '@/components/article/ArticleSources.vue';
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
            activeId: ''
        };
    },
    computed: {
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
    },
    beforeUnmount() {
        window.removeEventListener('scroll', this.scheduleActiveSection);
        window.removeEventListener('resize', this.scheduleActiveSection);
        window.cancelAnimationFrame(this.sectionFrame);
    },
    methods: {
        buildToc() {
            const root = this.$refs.articleSheet?.querySelector('.article-sheet__content');
            if (!root || root === this.tocRoot) return;
            this.tocRoot = root;
            this.tocItems = this.$refs.articleContent.buildToc();
            const headings = new Map(
                Array.from(root.querySelectorAll(ARTICLE_HEADINGS)).map(el => [el.id, el])
            );
            this.sectionNodes = new Map(this.tocItems.map(({ id }) => [id, headings.get(id)]));
            this.scrollToHash(this.$route.hash);
            this.scheduleActiveSection();
        },
        scheduleActiveSection() {
            if (this.sectionFrame) return;
            this.sectionFrame = window.requestAnimationFrame(() => {
                this.sectionFrame = 0;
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
            this.tocRoot = null;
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
