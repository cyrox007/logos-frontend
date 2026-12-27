<template>
    <main class="container publication-list">
        <PageBreadcrumbs
            :items="[{ label: 'Главная', to: { name: 'home' } }, { label: heading }]"
        />
        <LoadingSkeleton
            v-if="loading"
            variant="article"
            label="Загрузка справочника…"
        /><AsyncState
            v-else-if="error"
            type="error"
            :title="error"
            action-label="Повторить"
            @action="load"
        />
        <template v-else-if="item"
            ><header class="publication-list__header">
                <h1>{{ heading }}</h1>
                <p v-if="kind === 'works'">Связанные разборы могут содержать спойлеры.</p>
            </header>
            <dl class="reference-fields">
                <template v-for="field in fields" :key="field.key"
                    ><template v-if="item[field.key]"
                        ><dt>{{ field.label }}</dt>
                        <dd>{{ item[field.key] }}</dd></template
                    ></template
                ><template v-if="item.work_author"
                    ><dt>Автор труда</dt>
                    <dd>{{ item.work_author.name }}</dd></template
                >
            </dl>
            <a
                v-if="safeSourceUrl(item.url)"
                :href="item.url"
                target="_blank"
                rel="noopener noreferrer"
                >Документ</a
            >
            <h2>Связанные публикации</h2>
            <ul>
                <li v-for="row in items" :key="row.id">
                    <router-link
                        :to="{
                            name: 'publication',
                            params: { catName: row.category?.slug || 'materials', slug: row.slug }
                        }"
                        >{{ row.title }}</router-link
                    >
                </li>
            </ul>
            <div class="publication-list__toolbar">
                <router-link v-if="page > 1" :to="{ query: { page: page - 1 } }"
                    >← Предыдущая</router-link
                ><router-link v-if="page * 24 < total" :to="{ query: { page: page + 1 } }"
                    >Следующая →</router-link
                >
            </div>
        </template>
        <template v-else
            ><h1>Источники</h1>
            <ul>
                <li v-for="row in items" :key="row.id">
                    <router-link :to="{ name: 'source', params: { identifier: row.id } }">{{
                        row.work_title || row.description
                    }}</router-link>
                </li>
            </ul>
            <p v-if="!items.length">Опубликованных источников пока нет.</p>
            <div class="publication-list__toolbar">
                <router-link v-if="page > 1" :to="{ query: { page: page - 1 } }"
                    >← Предыдущая</router-link
                ><router-link v-if="page * 24 < total" :to="{ query: { page: page + 1 } }"
                    >Следующая →</router-link
                >
            </div></template
        >
    </main>
</template>
<script setup>
import { ref, computed, watch } from 'vue';
import { useRoute } from 'vue-router';
import PublicContentService from '@/API/PublicContentService';
import { applyErrorSeo, applyReferenceSeo } from '@/seo';
import { safeSourceUrl } from '@/domain/publication.mjs';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
const props = defineProps({ kind: String, identifier: String });
const route = useRoute(),
    item = ref(null),
    items = ref([]),
    total = ref(0),
    loading = ref(false),
    error = ref('');
let generation = 0;
const page = computed(() => Number(route.query.page || 1));
const heading = computed(() =>
    props.kind === 'works'
        ? item.value?.title || 'Произведение'
        : item.value?.work_title || item.value?.description || 'Источники'
);
const fields = computed(() =>
    props.kind === 'works'
        ? [
              { key: 'year', label: 'Год' },
              { key: 'genre', label: 'Жанр' },
              { key: 'creators', label: 'Создатели' },
              { key: 'characters', label: 'Персонажи' },
              { key: 'questions', label: 'Богословские вопросы' }
          ]
        : [
              { key: 'description', label: 'Описание' },
              { key: 'edition', label: 'Издание' },
              { key: 'archive_reference', label: 'Архивная ссылка' }
          ]
);
async function load() {
    const g = ++generation;
    loading.value = true;
    error.value = '';
    item.value = null;
    items.value = [];
    try {
        if (!Number.isSafeInteger(page.value) || page.value < 1 || (page.value - 1) * 24 > 10000)
            throw new Error();
        const params = { limit: 24, offset: (page.value - 1) * 24 };
        const data = (
            props.identifier
                ? await PublicContentService.getReference(props.kind, props.identifier, params)
                : await PublicContentService.getSources(params)
        ).data;
        if (g !== generation) return;
        item.value = data.item || null;
        items.value = data.items;
        total.value = data.pagination.total;
        applyReferenceSeo(heading.value, route.path, page.value);
    } catch (e) {
        if (g !== generation) return;
        error.value =
            e.response?.status === 404 ? 'Запись не найдена' : 'Не удалось открыть справочник';
        applyErrorSeo(error.value);
    } finally {
        if (g === generation) loading.value = false;
    }
}
watch(() => route.fullPath, load, { immediate: true });
</script>
<style scoped>
.reference-fields dd {
    margin: 4px 0 12px;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
.reference-fields dt {
    font-weight: 600;
}
li {
    margin-block: 12px;
    overflow-wrap: anywhere;
}
</style>
