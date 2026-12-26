<template>
    <main>
        <HomeHero />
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
