<template>
    <main class="container publication-list">
        <PageBreadcrumbs
            :items="[
                { label: 'Главная', to: { name: 'home' } },
                { label: item?.title || 'Спецпроект' }
            ]"
        />
        <LoadingSkeleton v-if="loading" variant="article" label="Загрузка проекта…" />
        <AsyncState
            v-else-if="error"
            type="error"
            :title="error"
            action-label="Повторить"
            @action="load"
        />
        <template v-else-if="item">
            <header class="publication-list__header">
                <span class="eyebrow">{{
                    item.kind === 'course' ? 'Учебное пособие' : 'Спецпроект'
                }}</span>
                <h1>{{ item.title }}</h1>
                <p>{{ item.description }}</p>
            </header>
            <a
                v-if="item.kind === 'course' && item.sections.length"
                class="button button--outline"
                :href="
                    '/api/public/v1/sites/logos/collections/' +
                    encodeURIComponent(item.slug) +
                    '/pdf'
                "
                download
                >Скачать пособие (PDF)</a
            >
            <AsyncState v-if="!item.sections.length" title="Опубликованных материалов пока нет" />
            <section v-for="section in item.sections" :key="section.title" class="project-section">
                <h2>{{ section.title }}</h2>
                <ol>
                    <li v-for="row in section.items" :key="row.id">
                        <router-link
                            class="text-link"
                            :to="{
                                name: 'publication',
                                params: { catName: row.category_slug, slug: row.slug }
                            }"
                            >{{ row.title }}</router-link
                        >
                    </li>
                </ol>
            </section>
        </template>
    </main>
</template>
<script setup>
import { ref, watch } from 'vue';
import PublicContentService from '@/API/PublicContentService';
import { applyProjectSeo, applyErrorSeo } from '@/seo';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
const props = defineProps({ slug: String });
const item = ref(null),
    loading = ref(false),
    error = ref('');
let generation = 0;
async function load() {
    const g = ++generation;
    loading.value = true;
    error.value = '';
    item.value = null;
    try {
        const response = await PublicContentService.getCollection(props.slug);
        if (g !== generation) return;
        item.value = response.data.item;
        applyProjectSeo(item.value);
    } catch (e) {
        if (g !== generation) return;
        error.value = e.response?.status === 404 ? 'Проект не найден' : 'Не удалось открыть проект';
        applyErrorSeo(error.value);
    } finally {
        if (g === generation) loading.value = false;
    }
}
watch(() => props.slug, load, { immediate: true });
</script>
<style scoped>
.project-section {
    margin-block: 24px;
    overflow-wrap: anywhere;
}
.project-section li {
    margin-block: 12px;
}
</style>
