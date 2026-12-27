<template>
    <main>
        <HomeHero />
        <section class="home-section">
            <div class="container">
                <h2 class="section-title">Богословский архив</h2>
                <form
                    class="archive-search"
                    @submit.prevent="
                        $router.push({
                            name: 'all-materials',
                            query: { q: archiveQuery.trim() || undefined }
                        })
                    "
                >
                    <label for="archive-search">Поиск по архиву</label
                    ><input id="archive-search" v-model="archiveQuery" maxlength="160" /><button
                        class="button button--primary"
                    >
                        Найти
                    </button>
                </form>
                <div class="archive-links">
                    <router-link
                        class="text-link"
                        :to="{ name: 'all-materials', query: { origin: 'author' } }"
                        >Авторские работы</router-link
                    ><router-link
                        class="text-link"
                        :to="{ name: 'all-materials', query: { origin: 'archive' } }"
                        >Архивные материалы</router-link
                    ><router-link class="text-link" :to="{ name: 'dictionary' }"
                        >Словарь</router-link
                    >
                    <router-link class="text-link" :to="{ name: 'sources' }">Источники</router-link>
                </div>
                <div v-if="collections.length" class="archive-projects">
                    <h2>Спецпроекты и пособия</h2>
                    <ul>
                        <li v-for="row in collections" :key="row.slug">
                            <router-link
                                class="text-link"
                                :to="{ name: 'project', params: { slug: row.slug } }"
                                >{{ row.title }}</router-link
                            >
                            <p v-if="row.description">{{ row.description }}</p>
                        </li>
                    </ul>
                </div>
            </div>
        </section>
        <HomeCategories
            :categories="categories"
            :categories-loading="categoriesLoading"
            :categories-error="categoriesError"
            @retry="loadCategories"
        />
        <HomeLatest
            :posts="posts"
            :recommended="recommended"
            :posts-loading="postsLoading"
            :posts-error="postsError"
            @retry="loadPosts"
        />
        <HomePrinciples />
    </main>
</template>

<script>
import { loadSiteSettings } from '@/domain/site-settings';
import HomeHero from '@/components/home/HomeHero.vue';
import HomeCategories from '@/components/home/HomeCategories.vue';
import HomeLatest from '@/components/home/HomeLatest.vue';
import HomePrinciples from '@/components/home/HomePrinciples.vue';
import PublicContentService from '@/API/PublicContentService';
import { applyHomeSeo } from '@/seo';

export default {
    name: 'HomePage',
    components: { HomeHero, HomeCategories, HomeLatest, HomePrinciples },
    data() {
        return {
            archiveQuery: '',
            collections: [],
            categoriesLoading: true,
            postsLoading: true,
            categoriesError: '',
            postsError: '',
            categories: [],
            posts: [],
            recommended: false,
            pendingRequests: 0
        };
    },
    created() {
        applyHomeSeo();
        this.loadCategories();
        this.loadPosts();
    },
    emits: ['loading-change'],
    methods: {
        beginRequest() {
            this.pendingRequests += 1;
            if (this.pendingRequests === 1) this.$emit('loading-change', true);
        },
        endRequest() {
            this.pendingRequests = Math.max(0, this.pendingRequests - 1);
            if (this.pendingRequests === 0) this.$emit('loading-change', false);
        },
        async loadCategories() {
            this.beginRequest();
            this.categoriesLoading = true;
            this.categoriesError = '';
            try {
                const response = await PublicContentService.getCategories();
                this.categories = response.data.items || [];
            } catch (error) {
                console.error(error);
                this.categoriesError =
                    'Не удалось загрузить рубрики. Попробуйте обновить страницу.';
            } finally {
                this.categoriesLoading = false;
                this.endRequest();
            }
        },
        async loadPosts() {
            this.beginRequest();
            this.postsLoading = true;
            this.postsError = '';
            try {
                const settings = await loadSiteSettings();
                applyHomeSeo(settings);
                const response = await PublicContentService.getBootstrap(
                    settings.home_latest_limit || 6
                );
                this.collections = response.data.collections || [];
                const featured = settings.featured_materials || [];
                this.recommended = featured.length > 0;
                this.posts = this.recommended
                    ? featured.map(row => ({ ...row, category: { slug: row.category_slug } }))
                    : response.data.latest_publications || [];
            } catch (error) {
                console.error(error);
                this.postsError = 'Не удалось загрузить публикации. Попробуйте обновить страницу.';
            } finally {
                this.postsLoading = false;
                this.endRequest();
            }
        }
    }
};
</script>

<style scoped>
.archive-search {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
}
.archive-search input {
    flex: 1;
    min-width: min(100%, 12rem);
    padding: 12px;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    font: inherit;
}
.archive-links {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    margin-block: 16px;
}
.archive-projects ul {
    display: grid;
    gap: 12px;
    padding-left: 20px;
}
.archive-projects li {
    overflow-wrap: anywhere;
}
</style>
