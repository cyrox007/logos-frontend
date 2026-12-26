<template>
    <main class="container article-page">
        <PageBreadcrumbs
            :items="[
                { label: 'Главная', to: { name: 'home' } },
                { label: 'Каталог знаний', to: { name: 'catalog' } },
                { label: author?.name || 'Автор' }
            ]"
        />
        <LoadingSkeleton v-if="loading" variant="article" label="Загружаем автора…" />
        <AsyncState
            v-else-if="error"
            :type="notFound ? 'empty' : 'error'"
            :title="error"
            :action-label="notFound ? '' : 'Повторить'"
            @action="load(0)"
        />
        <article v-else-if="author" class="article-sheet">
            <div class="article-sheet__header">
                <span class="eyebrow">Автор</span>
                <h1>{{ author.name }}</h1>
                <p v-if="author.biography" class="author-biography">{{ author.biography }}</p>
            </div>
            <h2>Опубликованные материалы</h2>
            <ArticleElement :articles="items" />
            <nav aria-label="Страницы материалов автора" class="author-pages">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="offset === 0"
                    @click="load(Math.max(0, offset - 24))"
                >
                    Назад
                </button>
                <span>{{ offset + 1 }}–{{ Math.min(offset + 24, total) }} из {{ total }}</span>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="offset + 24 >= total"
                    @click="load(offset + 24)"
                >
                    Далее
                </button>
            </nav>
        </article>
    </main>
</template>
<script setup>
import { ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import PublicContentService from '@/API/PublicContentService';
import ArticleElement from '@/components/knowledge/ArticleElement.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import { applyAuthorSeo } from '@/seo';
const route = useRoute();
const author = ref(null),
    items = ref([]),
    loading = ref(true),
    error = ref(''),
    notFound = ref(false),
    offset = ref(0),
    total = ref(0);
let sequence = 0;
async function load(position = 0) {
    const current = ++sequence;
    loading.value = true;
    error.value = '';
    notFound.value = false;
    try {
        const result = await PublicContentService.getAuthor(route.params.authorId, {
            limit: 24,
            offset: position
        });
        if (current !== sequence) return;
        author.value = result.data.author;
        items.value = result.data.items;
        total.value = result.data.pagination.total;
        offset.value = position;
        applyAuthorSeo(author.value);
    } catch (failure) {
        if (current !== sequence) return;
        author.value = null;
        items.value = [];
        notFound.value = failure?.response?.status === 404;
        error.value = notFound.value ? 'Автор не найден' : 'Не удалось загрузить автора';
        applyAuthorSeo(null);
    } finally {
        if (current === sequence) loading.value = false;
    }
}
watch(
    () => route.params.authorId,
    () => load(0),
    { immediate: true }
);
</script>
<style scoped>
.author-biography {
    white-space: pre-line;
    overflow-wrap: anywhere;
}
.author-pages {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.75rem;
    margin-block: 1rem;
}
</style>
