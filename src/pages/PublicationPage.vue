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
import { applyArticleSeo } from '@/seo';
import { getPublicationProfile, estimateReadingMinutes } from '@/domain/publication.mjs';
import { ARTICLE_HEADINGS } from '@/domain/toc.mjs';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import ArticleHeader from '@/components/article/ArticleHeader.vue';
import ArticleContent from '@/components/article/ArticleContent.vue';
import ArticleSources from '@/components/article/ArticleSources.vue';
import ArticleAside from '@/components/article/ArticleAside.vue';

export default {
    name: 'PublicationPage',
    emits: ['loading-change'],
    components: {
        PageBreadcrumbs,
        ArticleHeader,
        ArticleContent,
        ArticleSources,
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
                if (slug !== this.$route.params.slug) return;
                if (!response.data?.item) {
                    this.notFound = true;
                    this.error = 'Проверьте адрес или вернитесь в каталог.';
                    return;
                }
                this.article = response.data.item;
                applyArticleSeo(this.article);
            } catch (error) {
                if (slug !== this.$route.params.slug) return;
                console.error(error);
                this.notFound = error?.response?.status === 404;
                this.error = this.notFound
                    ? 'Проверьте адрес или вернитесь в каталог.'
                    : 'Проверьте соединение и повторите попытку.';
            } finally {
                if (slug === this.$route.params.slug) {
                    this.isLoading = false;
                    this.$emit('loading-change', false);
                    await this.$nextTick();
                    if (slug === this.$route.params.slug) {
                        this.buildToc();
                    }
                }
            }
        }
    }
};
</script>
