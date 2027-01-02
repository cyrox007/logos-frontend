<template>
    <main class="publication-list">
        <div class="container">
            <PageBreadcrumbs :items="breadcrumbs" />

            <header class="publication-list__header">
                <span class="eyebrow">{{
                    $route.name === 'all-materials' ? 'Библиотека' : 'Рубрика библиотеки'
                }}</span>
                <h1>{{ categoryTitle }}</h1>
                <p v-if="categoryDescription" class="category-description">
                    {{ categoryDescription }}
                </p>
                <p v-else>Статьи, исследования и другие материалы по выбранной теме.</p>
            </header>

            <section
                v-if="!error && childRubrics.length"
                class="rubric-children"
                aria-labelledby="rubric-children-title"
            >
                <h2 id="rubric-children-title">Подрубрики</h2>
                <ul class="rubric-children__list">
                    <li v-for="rubric in childRubrics" :key="rubric.id">
                        <router-link
                            class="rubric-folder"
                            :to="{ name: 'category', params: { catName: rubric.slug } }"
                        >
                            <span class="rubric-folder__mark" aria-hidden="true"></span>
                            <span class="rubric-folder__title">{{ rubric.title }}</span>
                            <span class="rubric-folder__arrow" aria-hidden="true">→</span>
                        </router-link>
                    </li>
                </ul>
            </section>

            <div v-if="showFilters" class="publication-list__filter-area">
                <div class="publication-list__filter-heading">
                    <h2>
                        {{
                            $route.name === 'all-materials' ? 'Все материалы' : 'Материалы рубрики'
                        }}
                    </h2>
                    <p v-if="!isLoading">{{ total }} {{ materialWord(total) }}</p>
                </div>
                <div class="publication-list__filters">
                    <form class="publication-filter-search" @submit.prevent="applySearch">
                        <SearchField
                            v-model="query"
                            placeholder="Поиск по материалам..."
                            label="Поиск по материалам"
                        />
                        <button class="button button--outline" type="submit">Найти</button>
                    </form>
                    <details
                        class="publication-period"
                        :open="periodOpen"
                        @toggle="periodOpen = $event.target.open"
                    >
                        <summary>Период</summary>
                        <form class="publication-period__fields" @submit.prevent="applyDates">
                            <label
                                >С <input v-model="dateFrom" type="date" :max="dateTo || undefined"
                            /></label>
                            <label
                                >По
                                <input v-model="dateTo" type="date" :min="dateFrom || undefined"
                            /></label>
                            <button class="button button--outline" type="submit">
                                Применить даты
                            </button>
                            <button
                                v-if="$route.query.from || $route.query.to || dateFrom || dateTo"
                                class="text-link period-reset"
                                type="button"
                                @click="resetDates"
                            >
                                Сбросить даты
                            </button>
                        </form>
                    </details>
                </div>
            </div>

            <Transition name="content-switch" mode="out-in">
                <LoadingSkeleton
                    v-if="isLoading"
                    key="loading"
                    variant="list"
                    label="Загружаем публикации…"
                />
                <AsyncState
                    v-else-if="error"
                    key="error"
                    type="error"
                    title="Не удалось загрузить рубрику"
                    :message="error"
                    action-label="Повторить"
                    @action="loadData"
                />
                <ArticleElement
                    v-else-if="filteredArticles.length"
                    key="content"
                    :articles="filteredArticles"
                />
                <AsyncState
                    v-else-if="query"
                    key="search-empty"
                    title="Материалы не найдены"
                    :message="'По запросу «' + query + '» ничего не найдено.'"
                    action-label="Сбросить поиск"
                    @action="query = ''"
                />
                <AsyncState
                    v-else-if="hasActiveFilters"
                    key="filter-empty"
                    title="Материалы не найдены"
                    message="Нет материалов за выбранный период или по фильтру."
                    action-label="Сбросить фильтры"
                    @action="resetFilters"
                />
                <AsyncState
                    v-else-if="!childRubrics.length"
                    key="empty"
                    title="В рубрике пока нет материалов"
                    message="Опубликованные статьи и исследования появятся здесь."
                />
            </Transition>

            <nav
                v-if="!isLoading && !error && total > pageSize"
                aria-label="Страницы материалов"
                class="publication-list__toolbar"
            >
                <router-link
                    v-if="page > 1"
                    class="button button--outline"
                    :to="{ query: { ...$route.query, page: page === 2 ? undefined : page - 1 } }"
                    >← Предыдущая</router-link
                >
                <span>Страница {{ page }} из {{ Math.ceil(total / pageSize) }}</span>
                <router-link
                    v-if="page * pageSize < total && page * pageSize <= 10000"
                    class="button button--outline"
                    :to="{ query: { ...$route.query, page: page + 1 } }"
                    >Следующая →</router-link
                >
            </nav>
            <router-link class="publication-list__back text-link" :to="{ name: 'catalog' }"
                >← Вернуться к каталогу</router-link
            >
        </div>
    </main>
</template>

<script>
import ArticleElement from '@/components/knowledge/ArticleElement.vue';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import SearchField from '@/components/ui/SearchField.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import { russianPlural } from '@/domain/publication.mjs';
import PublicContentService from '@/API/PublicContentService';
import { applyCategorySeo, applyErrorSeo } from '@/seo';

export default {
    name: 'CategoryPage',
    emits: ['loading-change'],
    components: { ArticleElement, PageBreadcrumbs, SearchField, LoadingSkeleton, AsyncState },
    data() {
        return {
            isLoading: true,
            error: '',
            categoryTitle: '',
            categoryDescription: '',
            articles: [],
            childRubrics: [],
            loadedRubric: null,
            hadDirectArticles: false,
            periodOpen: Boolean(this.$route.query.from || this.$route.query.to),
            query: String(this.$route.query.q || ''),
            searchTimer: null,
            dateFrom: String(this.$route.query.from || ''),
            dateTo: String(this.$route.query.to || ''),
            total: 0,
            page: 1,
            pageSize: 24,
            loadGeneration: 0
        };
    },
    computed: {
        hasActiveFilters() {
            return ['q', 'from', 'to', 'origin'].some(key => Boolean(this.$route.query[key]));
        },
        showFilters() {
            return this.hasActiveFilters || this.hadDirectArticles || this.total > 0;
        },
        breadcrumbs() {
            return [
                { label: 'Главная', to: { name: 'home' } },
                { label: 'Каталог знаний', to: { name: 'catalog' } },
                { label: this.categoryTitle }
            ];
        },
        filteredArticles() {
            return this.articles;
        }
    },
    watch: {
        '$route.fullPath'() {
            this.query = String(this.$route.query.q || '');
            this.dateFrom = String(this.$route.query.from || '');
            this.dateTo = String(this.$route.query.to || '');
            if (this.dateFrom || this.dateTo) this.periodOpen = true;
            this.loadData();
        },
        query(value) {
            clearTimeout(this.searchTimer);
            if (value === String(this.$route.query.q || '')) return;
            this.searchTimer = setTimeout(() => {
                this.$router.replace({
                    query: { ...this.$route.query, q: value || undefined, page: undefined }
                });
            }, 300);
        }
    },
    created() {
        this.loadData();
    },
    beforeUnmount() {
        clearTimeout(this.searchTimer);
        this.loadGeneration++;
    },
    methods: {
        applySearch() {
            clearTimeout(this.searchTimer);
            this.$router.replace({
                query: { ...this.$route.query, q: this.query || undefined, page: undefined }
            });
        },
        applyDates() {
            this.$router.replace({
                query: {
                    ...this.$route.query,
                    from: this.dateFrom || undefined,
                    to: this.dateTo || undefined,
                    page: undefined
                }
            });
        },
        resetDates() {
            this.dateFrom = '';
            this.dateTo = '';
            this.applyDates();
        },
        resetFilters() {
            clearTimeout(this.searchTimer);
            this.$router.replace({
                query: {
                    ...this.$route.query,
                    q: undefined,
                    from: undefined,
                    to: undefined,
                    origin: undefined,
                    page: undefined
                }
            });
        },
        async loadData() {
            const slug = this.$route.params.catName;
            const all = this.$route.name === 'all-materials';
            const page = Number(this.$route.query.page || 1);
            const generation = ++this.loadGeneration;
            this.$emit('loading-change', true);
            this.isLoading = true;
            this.error = '';
            this.page =
                Number.isSafeInteger(page) && page >= 1 && (page - 1) * this.pageSize <= 10000
                    ? page
                    : 1;
            this.categoryTitle = all ? 'Все материалы' : slug;
            this.categoryDescription = '';
            this.articles = [];
            this.total = 0;
            const key = all ? 'all' : 'category:' + slug;
            if (key !== this.loadedRubric) {
                this.childRubrics = [];
                this.hadDirectArticles = false;
                this.loadedRubric = key;
                this.periodOpen = Boolean(this.$route.query.from || this.$route.query.to);
            }
            if (
                !Number.isSafeInteger(page) ||
                page < 1 ||
                (page - 1) * this.pageSize > 10000 ||
                ['page', 'q', 'from', 'to', 'origin'].some(key =>
                    Array.isArray(this.$route.query[key])
                )
            ) {
                this.error = 'Некорректный адрес.';
                applyErrorSeo(this.error);
                this.isLoading = false;
                this.$emit('loading-change', false);
                return;
            }
            try {
                const [categoriesResponse, publicationsResponse] = await Promise.all([
                    all ? Promise.resolve(null) : PublicContentService.getCategory(slug),
                    PublicContentService.getPublications({
                        ...(all ? {} : { category: slug }),
                        q: String(this.$route.query.q || ''),
                        origin: String(this.$route.query.origin || ''),
                        from: this.dateFrom,
                        to: this.dateTo,
                        limit: this.pageSize,
                        offset: (this.page - 1) * this.pageSize
                    })
                ]);
                if (generation !== this.loadGeneration) return;
                const category = categoriesResponse?.data.item;
                if (!all && !category) throw new Error('Рубрика не найдена');
                if (!all && category.slug !== slug) {
                    await this.$router.replace({
                        name: 'category',
                        params: { catName: category.slug },
                        query: this.$route.query
                    });
                    return;
                }
                this.categoryTitle = all
                    ? { author: 'Авторские работы', archive: 'Архивные материалы' }[
                          this.$route.query.origin
                      ] || 'Все материалы'
                    : category.title;
                this.categoryDescription = category?.description || '';
                // Only immediate children of this exact canonical public rubric.
                this.childRubrics = (categoriesResponse?.data.children || []).filter(
                    child => child.parent_id === category?.id
                );
                this.articles = publicationsResponse.data.items || [];
                this.total = publicationsResponse.data.pagination?.total ?? this.articles.length;
                if (!this.hasActiveFilters) this.hadDirectArticles = this.total > 0;
                else if (this.total > 0) this.hadDirectArticles = true;
                if (this.page > 1 && (this.page - 1) * this.pageSize >= this.total) {
                    this.error = 'Страница не найдена.';
                    applyErrorSeo(this.error);
                    return;
                }
                applyCategorySeo(
                    all
                        ? {
                              title: 'Все материалы',
                              description: 'Все опубликованные материалы Логоса'
                          }
                        : category
                );
            } catch (error) {
                if (generation !== this.loadGeneration) return;
                console.error(error);
                this.error =
                    error?.response?.status === 404
                        ? 'Рубрика не найдена.'
                        : 'Не удалось загрузить материалы.';
                applyErrorSeo(this.error);
            } finally {
                if (generation === this.loadGeneration) {
                    this.isLoading = false;
                    this.$emit('loading-change', false);
                }
            }
        },
        materialWord(count) {
            return russianPlural(count, ['материал', 'материала', 'материалов']);
        }
    }
};
</script>
