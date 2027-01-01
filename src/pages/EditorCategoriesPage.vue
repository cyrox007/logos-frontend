<template>
    <EditorShell ref="editorShell">
        <main class="container publication-list">
            <PageBreadcrumbs
                :items="[
                    { label: 'Редакция', to: { name: 'editor-drafts' } },
                    { label: 'Рубрики' }
                ]"
            />
            <header class="publication-list__header">
                <h1>Рубрики</h1>
                <RouterLink
                    class="button button--outline"
                    :to="{
                        name: 'editor-drafts',
                        query: selectedId ? { category: selectedId } : {}
                    }"
                    >К каталогу</RouterLink
                >
                <p>
                    Создавайте рубрики, меняйте их адреса и видимость. Перенос материала выполняется
                    в редакторе материала до публикации.
                </p>
            </header>
            <p class="muted">
                Рекомендуемые направления: библейское, теоретическое, практическое и историческое
                богословие. В практическом: гомилетика, нравственное и пастырское богословие.
                Создайте нужные рубрики без изменения существующих адресов.
            </p>
            <p v-if="message" role="status">{{ message }}</p>
            <AsyncState
                v-if="error"
                type="error"
                title="Не удалось выполнить операцию"
                :message="error"
                action-label="Обновить список"
                @action="load"
            />
            <form
                v-if="loaded"
                ref="newCategoryForm"
                class="category-form"
                @submit.prevent="create"
            >
                <h2>Новая рубрика</h2>
                <label
                    >Название<input
                        ref="newCategoryTitle"
                        v-model="fresh.title"
                        required
                        maxlength="50"
                /></label>
                <label
                    >Адрес<input
                        v-model="fresh.slug"
                        required
                        maxlength="255"
                        pattern="[a-z0-9]+(-[a-z0-9]+)*"
                /></label>
                <label
                    >Родительская рубрика<select v-model="fresh.parent_id">
                        <option :value="null">Нет</option>
                        <option v-for="row in items" :key="row.id" :value="row.id">
                            {{ row.title }}
                        </option>
                    </select></label
                >
                <button type="submit" class="button button--primary" :disabled="busy">
                    Создать
                </button>
            </form>
            <div v-if="loaded" class="category-form">
                <h2>Управление рубриками</h2>
                <label
                    >Рубрика<select
                        id="managed-category"
                        aria-label="Рубрика"
                        v-model="selectedId"
                        @change="choose"
                    >
                        <option value="">Выберите рубрику</option>
                        <option v-for="row in items" :key="row.id" :value="row.id">
                            {{ row.title }} / {{ row.slug }}
                        </option>
                    </select></label
                >
                <form v-if="draft" class="category-form" @submit.prevent="save">
                    <label>Название<input v-model="draft.title" required maxlength="50" /></label>
                    <label
                        >Адрес<input
                            v-model="draft.slug"
                            required
                            maxlength="255"
                            pattern="[a-z0-9]+(-[a-z0-9]+)*"
                    /></label>
                    <label>Описание<textarea v-model="draft.description" maxlength="4000" /></label>
                    <label>SEO-заголовок<input v-model="draft.seo_title" maxlength="255" /></label>
                    <label
                        >SEO-описание<textarea v-model="draft.seo_description" maxlength="1000" />
                    </label>
                    <label
                        >Родительская рубрика<select v-model="draft.parent_id">
                            <option :value="null">Нет</option>
                            <option
                                v-for="row in items.filter(item => item.id !== selectedId)"
                                :key="row.id"
                                :value="row.id"
                            >
                                {{ row.title }}
                            </option>
                        </select></label
                    >
                    <label
                        >Порядок<input
                            v-model.number="draft.sort_order"
                            type="number"
                            min="-10000"
                            max="10000"
                            required
                    /></label>
                    <label
                        ><input v-model="draft.is_visible" type="checkbox" /> Видна в
                        каталоге</label
                    >
                    <div class="publication-list__toolbar">
                        <button class="button button--primary" type="submit" :disabled="busy">
                            Сохранить
                        </button>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="busy"
                            @click="remove"
                        >
                            Удалить неиспользуемую рубрику
                        </button>
                    </div>
                </form>
                <form v-if="draft" class="category-form" @submit.prevent="saveCover">
                    <h3>Обложка рубрики</h3>
                    <label>Поиск изображения<input v-model="coverSearch" maxlength="120" /></label>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="busy"
                        @click="findCovers"
                    >
                        Найти изображения
                    </button>
                    <label
                        >Изображение<select
                            v-model="selectedCover"
                            aria-label="Изображение обложки"
                        >
                            <option value="">Без обложки</option>
                            <option v-for="row in covers" :key="row.id" :value="row.id">
                                {{ row.name }}
                            </option>
                        </select></label
                    >
                    <label>Альтернативный текст<input v-model="coverAlt" maxlength="300" /></label>
                    <label
                        ><input v-model="confirmCover" type="checkbox" required /> Подтверждаю
                        изменение публичной обложки выбранной рубрики</label
                    >
                    <button class="button button--primary" :disabled="busy || !confirmCover">
                        Изменить обложку
                    </button>
                </form>
            </div>
        </main>
    </EditorShell>
</template>
<script setup>
import EditorShell from '@/components/editor/EditorShell.vue';

import { nextTick, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
const route = useRoute();
const newCategoryTitle = ref(null);
const newCategoryForm = ref(null);
import PageBreadcrumbs from '@/components/ui/PageBreadcrumbs.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
const fresh = ref({ title: '', slug: '', parent_id: null });
const items = ref([]);
const selectedId = ref('');
const draft = ref(null);
const loaded = ref(false);
const busy = ref(false);
const error = ref('');
const message = ref('');
const coverSearch = ref(''),
    covers = ref([]),
    selectedCover = ref(''),
    coverAlt = ref(''),
    confirmCover = ref(false);
const editorShell = ref(null);
async function findCovers() {
    busy.value = true;
    error.value = '';
    try {
        const response = await fetch(
            '/api/editor/media?q=' + encodeURIComponent(coverSearch.value),
            { credentials: 'same-origin', cache: 'no-store', redirect: 'error' }
        );
        if (!response.ok) throw new Error('Медиатека недоступна');
        if ([401, 403].includes(response.status)) editorShell.value?.invalidate();
        const result = await response.json();
        covers.value = result.items.filter(
            row =>
                !row.is_public && ['image/png', 'image/jpeg', 'image/webp'].includes(row.mime_type)
        );
    } catch (e) {
        error.value = e.message;
    } finally {
        busy.value = false;
    }
}
async function saveCover() {
    if (!confirmCover.value || !draft.value) return;
    busy.value = true;
    error.value = '';
    try {
        await request('/' + selectedId.value + '/cover', 'POST', {
            expected_version: draft.value.expected_version,
            asset_id: selectedCover.value || null,
            alt: coverAlt.value,
            confirm_public: true
        });
        confirmCover.value = false;
        await load();
        message.value = 'Обложка обновлена.';
    } catch (e) {
        error.value = e.message;
    } finally {
        busy.value = false;
    }
}
async function request(path = '', method = 'GET', payload) {
    const response = await fetch('/api/editor/categories' + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        headers: payload ? { 'Content-Type': 'application/json' } : {},
        body: payload ? JSON.stringify(payload) : undefined
    });
    if ([401, 403].includes(response.status)) editorShell.value?.invalidate();
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Проверьте доступ к редакции.');
    return data;
}
function choose() {
    confirmCover.value = false;
    selectedCover.value = '';
    coverAlt.value = '';
    const row = items.value.find(item => item.id === selectedId.value);
    if (row?.cover_asset_id) {
        selectedCover.value = row.cover_asset_id;
        coverAlt.value = row.cover_alt || '';
        if (!covers.value.some(item => item.id === row.cover_asset_id))
            covers.value.unshift({
                id: row.cover_asset_id,
                name: row.cover_name || 'Текущая обложка'
            });
    }
    draft.value = row
        ? {
              title: row.title,
              slug: row.slug,
              parent_id: row.parent_id,
              description: row.description || '',
              seo_title: row.seo_title || '',
              seo_description: row.seo_description || '',
              is_visible: row.is_visible,
              sort_order: row.sort_order,
              expected_version: row.category_version
          }
        : null;
}
async function load() {
    error.value = '';
    try {
        items.value = (await request()).items;
        loaded.value = true;
        choose();
    } catch (e) {
        error.value = e.message;
        loaded.value = false;
    }
}
async function perform(action) {
    if (busy.value) return;
    busy.value = true;
    error.value = '';
    message.value = '';
    try {
        await action();
        message.value = 'Изменения сохранены.';
        await load();
    } catch (e) {
        error.value = e.message;
    } finally {
        busy.value = false;
    }
}
function create() {
    return perform(async () => {
        const result = await request('', 'POST', fresh.value);
        selectedId.value = result.id;
        fresh.value = { title: '', slug: '', parent_id: null };
    });
}
function save() {
    return perform(() => request('/' + encodeURIComponent(selectedId.value), 'PUT', draft.value));
}
function remove() {
    if (!window.confirm('Удалить эту неиспользуемую рубрику?')) return;
    return perform(async () => {
        await request('/' + encodeURIComponent(selectedId.value), 'DELETE', {
            expected_version: draft.value.expected_version
        });
        selectedId.value = '';
    });
}
onMounted(async () => {
    await load();
    if (!loaded.value) return;
    if (
        typeof route.query.selected === 'string' &&
        items.value.some(row => row.id === route.query.selected)
    ) {
        selectedId.value = route.query.selected;
        choose();
    }
    if (route.query.create === '1') {
        if (
            typeof route.query.parent === 'string' &&
            items.value.some(row => row.id === route.query.parent)
        )
            fresh.value.parent_id = route.query.parent;
        await nextTick();
        newCategoryTitle.value?.focus();
    }
});
</script>
<style scoped>
.category-form {
    display: grid;
    gap: 1rem;
    margin-block: 1.5rem;
    max-width: 42rem;
}
.category-form label {
    display: grid;
    gap: 0.3rem;
}
.category-form input:not([type='checkbox']),
.category-form select,
.category-form textarea {
    width: 100%;
    min-width: 0;
    font: inherit;
    padding: 0.6rem;
    border: 1px solid currentColor;
    border-radius: 0.35rem;
    background: transparent;
    color: inherit;
}
.category-form input[type='checkbox'] {
    width: 1rem;
    height: 1rem;
}
</style>
