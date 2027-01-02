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
            <section
                v-if="item.kind === 'course' && item.pdf_volumes?.length"
                class="project-section"
            >
                <h2>Пособие по томам (PDF)</h2>
                <p>
                    До 8 глав в томе, с отдельными ограничениями размера. Большие главы доступны
                    отдельными PDF.
                </p>
                <ul>
                    <li v-for="volume in item.pdf_volumes" :key="volume.number">
                        <a
                            class="text-link"
                            :href="
                                pdfPath +
                                '?volume=' +
                                volume.number +
                                '&expected_revision=' +
                                item.pdf_revision
                            "
                            download
                            >Том {{ volume.number }} — глав: {{ volume.chapter_count }}</a
                        >
                    </li>
                </ul>
            </section>
            <a
                v-else-if="item.kind === 'course' && item.sections.length"
                class="button button--outline"
                :href="pdfPath"
                download
                >Скачать пособие (PDF)</a
            >
            <section
                v-if="item.sections.length"
                class="project-section cycle-bookmarks"
                aria-label="Продолжение чтения"
            >
                <p>Запомнить главу на этом устройстве. Не отслеживаем чтение автоматически.</p>
                <p v-if="resumeNotice" role="status">{{ resumeNotice }}</p>
                <div v-if="resumeRow" class="cycle-actions">
                    <router-link class="button button--primary" :to="chapterRoute(resumeRow)"
                        >Продолжить чтение<span v-if="!resumeRow.spoiler_warning"
                            >: {{ resumeRow.title }}</span
                        ><span v-else> (предупреждение о спойлерах)</span></router-link
                    >
                    <button class="button button--outline" type="button" @click="clearPlace">
                        Очистить сохранённую главу
                    </button>
                </div>
            </section>
            <AsyncState v-if="!item.sections.length" title="Опубликованных материалов пока нет" />
            <nav
                v-if="item.sections.some(section => section.id)"
                aria-label="Оглавление цикла"
                class="project-section"
            >
                <h2>Оглавление</h2>
                <ul>
                    <li
                        v-for="(section, index) in item.sections"
                        :key="section.id"
                        :class="'cycle-depth-' + (section.depth || 0)"
                    >
                        <a :href="'#cycle-section-' + section.id">{{
                            section.spoiler_warning
                                ? 'Раздел со спойлерами ' + (index + 1)
                                : section.title
                        }}</a>
                    </li>
                </ul>
            </nav>
            <component
                v-for="section in item.sections"
                :is="section.spoiler_warning ? 'details' : 'section'"
                :key="section.id || section.title"
                :id="section.id ? 'cycle-section-' + section.id : undefined"
                class="project-section"
                :class="'cycle-depth-' + (section.depth || 0)"
            >
                <summary v-if="section.spoiler_warning">
                    Предупреждение о спойлерах — показать раздел
                </summary>
                <component :is="'h' + (2 + (section.depth || 0))">{{ section.title }}</component>
                <ol>
                    <li v-for="row in section.items" :key="row.id" class="cycle-chapter">
                        <div class="cycle-chapter-actions">
                            <router-link class="text-link" :to="chapterRoute(row)">{{
                                row.title
                            }}</router-link>
                            <button
                                class="button button--outline"
                                type="button"
                                :aria-pressed="resumeRow?.id === row.id"
                                :aria-label="'Запомнить главу ' + row.title"
                                @click="remember(row)"
                            >
                                Запомнить
                            </button>
                        </div>
                    </li>
                </ol>
            </component>
        </template>
    </main>
</template>
<script setup>
import { ref, watch, computed } from 'vue';
import {
    readCycleBookmarks,
    cycleBookmarkCookie,
    BOOKMARK_LIMIT
} from '@/domain/reading-bookmarks.mjs';
import PublicContentService from '@/API/PublicContentService';
import { applyProjectSeo, applyErrorSeo } from '@/seo';
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import LoadingSkeleton from '@/components/ui/LoadingSkeleton.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
const props = defineProps({ slug: String });
const item = ref(null),
    loading = ref(false),
    error = ref(''),
    resumeRow = ref(null),
    resumeNotice = ref('');
const pdfPath = computed(
    () =>
        '/api/public/v1/sites/logos/collections/' +
        encodeURIComponent(item.value?.slug || '') +
        '/pdf'
);
function chapterRoute(row) {
    return { name: 'publication', params: { catName: row.category_slug, slug: row.slug } };
}
function liveChapter(id) {
    for (const section of item.value?.sections || []) {
        const row = section.items.find(row => row.id === id);
        if (row) return { ...row, spoiler_warning: !!section.spoiler_warning };
    }
    return null;
}
function restorePlace() {
    resumeRow.value = null;
    resumeNotice.value = '';
    const saved = readCycleBookmarks(document.cookie).find(e => e.slug === item.value?.slug);
    if (saved) {
        resumeRow.value = liveChapter(saved.article);
        if (!resumeRow.value) {
            resumeNotice.value = 'Сохранённая глава недоступна.';
            clearPlace(true);
        }
    }
}
function remember(row) {
    const live = liveChapter(row.id);
    if (!live) return;
    const entries = [
        { slug: item.value.slug, article: row.id },
        ...readCycleBookmarks(document.cookie).filter(e => e.slug !== item.value.slug)
    ].slice(0, BOOKMARK_LIMIT);
    const cookie = cycleBookmarkCookie(entries);
    if (!cookie) return;
    document.cookie = cookie;
    restorePlace();
    resumeNotice.value =
        resumeRow.value?.id === row.id
            ? 'Глава сохранена на этом устройстве.'
            : 'Не удалось сохранить главу. Проверьте cookies.';
}
function clearPlace(silent = false) {
    const entries = readCycleBookmarks(document.cookie).filter(e => e.slug !== item.value?.slug);
    const cookie = cycleBookmarkCookie(entries);
    if (cookie) document.cookie = cookie;
    const remaining = readCycleBookmarks(document.cookie).find(e => e.slug === item.value?.slug);
    resumeRow.value = remaining ? liveChapter(remaining.article) : null;
    if (!silent)
        resumeNotice.value = remaining
            ? 'Не удалось очистить сохранённую главу. Проверьте cookies.'
            : 'Сохранённая глава очищена.';
}

let generation = 0;
async function load() {
    const g = ++generation;
    loading.value = true;
    error.value = '';
    item.value = null;
    resumeRow.value = null;
    resumeNotice.value = '';
    try {
        const response = await PublicContentService.getCollection(props.slug);
        if (g !== generation) return;
        item.value = response.data.item;
        restorePlace();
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
.cycle-actions,
.cycle-chapter-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    min-width: 0;
}
.cycle-chapter-actions .text-link {
    flex: 1 1 180px;
    min-width: 0;
}
.cycle-depth-1 {
    padding-inline-start: 12px;
}
.cycle-depth-2 {
    padding-inline-start: 24px;
}
.project-section {
    margin-block: 24px;
    overflow-wrap: anywhere;
}
.project-section li {
    margin-block: 12px;
}
</style>
