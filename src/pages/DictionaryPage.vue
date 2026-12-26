<template>
    <main class="container publication-list">
        <PageBreadcrumbs
            :items="[{ label: 'Главная', to: { name: 'home' } }, { label: 'Словарь' }]"
        />
        <header class="publication-list__header">
            <h1>Словарь</h1>
            <p>Термины и определения из опубликованных материалов редакции.</p>
        </header>
        <form class="publication-list__toolbar" @submit.prevent="navigate(1)">
            <SearchField v-model="query" label="Поиск термина" placeholder="Поиск термина" /><button
                class="button button--primary"
                :disabled="loading"
            >
                Найти
            </button>
        </form>
        <LoadingSkeleton v-if="loading" variant="list" label="Загрузка словаря…" />
        <AsyncState
            v-else-if="error"
            type="error"
            title="Словарь недоступен"
            :message="error"
            action-label="Повторить"
            @action="load"
        />
        <AsyncState v-else-if="!items.length" title="Термины не найдены" />
        <div v-else class="publication-list__items">
            <article
                v-for="row in items"
                :key="row.term + row.article.slug"
                class="article-card dictionary-card"
            >
                <h2>{{ row.term }}</h2>
                <p>{{ row.definition }}</p>
                <RouterLink
                    class="text-link"
                    :to="{
                        name: 'publication',
                        params: { catName: row.article.category_slug, slug: row.article.slug }
                    }"
                    >{{ row.article.title }} →</RouterLink
                >
            </article>
        </div>
        <nav
            v-if="!loading && total > 24"
            class="publication-list__toolbar"
            aria-label="Страницы словаря"
        >
            <button
                type="button"
                class="button button--outline"
                :disabled="page === 1"
                @click="navigate(page - 1)"
            >
                ← Предыдущая
            </button>
            <span>Страница {{ page }} из {{ Math.ceil(total / 24) }}</span>
            <button
                type="button"
                class="button button--outline"
                :disabled="page * 24 >= total || page * 24 > 10000"
                @click="navigate(page + 1)"
            >
                Следующая →
            </button>
        </nav>
    </main>
</template>
<script setup>
import { watch, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import SearchField from '@/components/ui/SearchField.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import PublicContentService from '@/API/PublicContentService';
import { applyCategorySeo } from '@/seo';
const route = useRoute(),
    router = useRouter();
const query = ref(''),
    items = ref([]),
    total = ref(0),
    page = ref(1),
    loading = ref(false),
    error = ref('');
let generation = 0;
async function load() {
    const current = ++generation;
    loading.value = true;
    error.value = '';
    try {
        const { data } = await PublicContentService.getDictionary({
            q: query.value,
            limit: 24,
            offset: (page.value - 1) * 24
        });
        if (current === generation) {
            items.value = data.items;
            total.value = data.pagination.total;
        }
    } catch {
        if (current === generation) error.value = 'Не удалось загрузить термины.';
    } finally {
        if (current === generation) loading.value = false;
    }
}
function navigate(number) {
    router.push({
        name: 'dictionary',
        query: { q: query.value || undefined, page: number > 1 ? number : undefined }
    });
}
watch(
    () => route.fullPath,
    () => {
        query.value = String(route.query.q || '');
        const number = Number(route.query.page || 1);
        page.value =
            Number.isSafeInteger(number) && number >= 1 && (number - 1) * 24 <= 10000 ? number : 1;
        applyCategorySeo({ title: 'Словарь' });
        load();
    },
    { immediate: true }
);
</script>
<style scoped>
.dictionary-card {
    padding: 1.5rem;
    overflow-wrap: anywhere;
}
.dictionary-card p {
    white-space: pre-wrap;
}
</style>
