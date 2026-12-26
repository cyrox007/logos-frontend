<template>
    <main class="container publication-list">
        <PageBreadcrumbs
            :items="[
                { label: 'Главная', to: { name: 'home' } },
                { label: item?.title || 'Информация' }
            ]"
        />
        <LoadingSkeleton v-if="loading" variant="list" label="Загрузка страницы…" />
        <AsyncState
            v-else-if="!item"
            type="error"
            title="Страница недоступна"
            message="Проверьте адрес."
        />
        <article v-else class="publication-list__header">
            <h1>{{ item.title }}</h1>
            <p v-for="(text, index) in item.paragraphs" :key="index" class="info-text">
                {{ text }}
            </p>
        </article>
    </main>
</template>
<script setup>
import { onMounted, ref } from 'vue';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
import PublicContentService from '@/API/PublicContentService';
import { applyCategorySeo } from '@/seo';
const props = defineProps({ slug: String });
const item = ref(null);
const loading = ref(true);
onMounted(async () => {
    try {
        item.value = (await PublicContentService.getPage(props.slug)).data.item;
        applyCategorySeo({
            title: item.value.title,
            seo: { title: item.value.seo_title, description: item.value.seo_description }
        });
    } catch {
        item.value = null;
    } finally {
        loading.value = false;
    }
});
</script>
<style scoped>
.info-text {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    line-height: 1.75;
}
</style>
