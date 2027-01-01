<template>
    <EditorShell ref="editorShell">
        <main class="container publication-list">
            <EditorPageHeader title="Рубрики">
                <template #actions>
                    <RouterLink
                        class="button button--outline"
                        :to="{
                            name: 'editor-drafts',
                            query: selectedId ? { category: selectedId } : {}
                        }"
                        >К каталогу</RouterLink
                    >
                </template>
                <template #help>
                    <p>
                        Создавайте рубрики, меняйте их адреса и видимость. Перенос материала
                        выполняется в редакторе материала до публикации.
                    </p>
                    <p>
                        Рекомендуемые направления: библейское, теоретическое, практическое и
                        историческое богословие. В практическом: гомилетика, нравственное и
                        пастырское богословие. Создайте нужные рубрики без изменения существующих
                        адресов.
                    </p>
                </template>
            </EditorPageHeader>
            <p v-if="message" role="status">{{ message }}</p>
            <AsyncState
                v-if="error"
                type="error"
                title="Не удалось выполнить операцию"
                :message="error"
                action-label="Обновить список"
                @action="load"
            />
            <EditorTabs
                v-if="loaded"
                v-model="activeTab"
                :tabs="categoryTabs"
                label="Разделы настроек рубрик"
            />
            <p v-if="draftDirty || coverDirty || freshDirty" class="category-dirty" role="status">
                Есть несохранённые изменения рубрик.
            </p>
            <form
                v-if="loaded"
                v-show="activeTab === 'create'"
                id="editor-panel-create"
                role="tabpanel"
                aria-labelledby="editor-tab-create"
                ref="newCategoryForm"
                class="category-form"
                @submit.prevent="create"
            >
                <h2>Новая рубрика</h2>
                <fieldset :disabled="busy" class="category-fields">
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
                    <p v-if="draftDirty || coverDirty" role="status">
                        Сначала сохраните изменения выбранной рубрики или обложки.
                    </p>
                    <button
                        type="submit"
                        class="button button--primary"
                        :disabled="busy || draftDirty || coverDirty"
                    >
                        Создать
                    </button>
                </fieldset>
            </form>
            <div
                v-if="loaded"
                v-show="activeTab !== 'create'"
                class="category-form category-workspace"
            >
                <h2>Управление рубриками</h2>
                <label
                    >Рубрика<select
                        id="managed-category"
                        aria-label="Рубрика"
                        :value="selectedId"
                        @change="chooseSelection"
                        :disabled="busy"
                    >
                        <option value="">Выберите рубрику</option>
                        <option v-for="row in items" :key="row.id" :value="row.id">
                            {{ row.title }} / {{ row.slug }}
                        </option>
                    </select></label
                >
                <section
                    v-show="activeTab === 'details'"
                    id="editor-panel-details"
                    role="tabpanel"
                    aria-labelledby="editor-tab-details"
                >
                    <div class="category-related">
                        <RouterLink :to="{ name: 'editor-collections' }"
                            >Спецпроекты и курсы</RouterLink
                        >
                        <small>Подборки существующих материалов</small>
                    </div>
                    <form v-if="draft" class="category-form" @submit.prevent="save">
                        <fieldset :disabled="busy" class="category-fields">
                            <label
                                >Название<input v-model="draft.title" required maxlength="50"
                            /></label>
                            <label
                                >Адрес<input
                                    v-model="draft.slug"
                                    required
                                    maxlength="255"
                                    pattern="[a-z0-9]+(-[a-z0-9]+)*"
                            /></label>
                            <label
                                >Описание<textarea v-model="draft.description" maxlength="4000" />
                            </label>
                            <label
                                >SEO-заголовок<input v-model="draft.seo_title" maxlength="255"
                            /></label>
                            <label
                                >SEO-описание<textarea
                                    v-model="draft.seo_description"
                                    maxlength="1000"
                                />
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
                                <button
                                    class="button button--primary"
                                    type="submit"
                                    :disabled="busy"
                                >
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
                        </fieldset>
                    </form>
                    <p v-else>Выберите рубрику для изменения настроек.</p>
                </section>
                <section
                    v-show="activeTab === 'cover'"
                    id="editor-panel-cover"
                    role="tabpanel"
                    aria-labelledby="editor-tab-cover"
                >
                    <form v-if="draft" class="category-form" @submit.prevent="saveCover">
                        <fieldset :disabled="busy" class="category-fields">
                            <h3>Обложка рубрики</h3>
                            <label
                                >Поиск изображения<input v-model="coverSearch" maxlength="120"
                            /></label>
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
                            <label
                                >Альтернативный текст<input v-model="coverAlt" maxlength="300"
                            /></label>
                            <label
                                ><input v-model="confirmCover" type="checkbox" required />
                                Подтверждаю изменение публичной обложки выбранной рубрики</label
                            >
                            <p v-if="draftDirty" role="status">
                                Сначала сохраните изменения на вкладке «Настройки».
                            </p>
                            <button
                                class="button button--primary"
                                :disabled="busy || !confirmCover || draftDirty"
                            >
                                Изменить обложку
                            </button>
                        </fieldset>
                    </form>
                    <p v-else>Выберите рубрику для настройки обложки.</p>
                </section>
            </div>
        </main>
    </EditorShell>
</template>
<script setup>
import EditorShell from '@/components/editor/EditorShell.vue';
import EditorTabs from '@/components/editor/EditorTabs.vue';

import { computed, nextTick, onMounted, ref } from 'vue';
import { useRoute } from 'vue-router';
const route = useRoute();
const newCategoryTitle = ref(null);
const newCategoryForm = ref(null);
import EditorPageHeader from '@/components/editor/EditorPageHeader.vue';
import AsyncState from '@/components/ui/AsyncState.vue';
const activeTab = ref(route.query.create === '1' ? 'create' : 'details');
const categoryTabs = [
    { id: 'details', label: 'Настройки' },
    { id: 'cover', label: 'Обложка' },
    { id: 'create', label: 'Новая рубрика' }
];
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
const snap = value => JSON.stringify(value);
const draftSaved = ref('null');
const coverSaved = ref(snap(['', '']));
const draftDirty = computed(() => snap(draft.value) !== draftSaved.value);
const coverDirty = computed(() => snap([selectedCover.value, coverAlt.value]) !== coverSaved.value);
const freshDirty = computed(() => !!fresh.value.title || !!fresh.value.slug);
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
    if (busy.value || draftDirty.value) return;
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
function chooseSelection(event) {
    if (
        busy.value ||
        ((draftDirty.value || coverDirty.value) &&
            !window.confirm('Переключить рубрику и отбросить несохранённые изменения?'))
    ) {
        event.target.value = selectedId.value;
        return;
    }
    selectedId.value = event.target.value;
    choose();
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
    draftSaved.value = snap(draft.value);
    coverSaved.value = snap([selectedCover.value, coverAlt.value]);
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
    if (draftDirty.value || coverDirty.value) return;
    return perform(async () => {
        const result = await request('', 'POST', fresh.value);
        selectedId.value = result.id;
        activeTab.value = 'details';
        fresh.value = { title: '', slug: '', parent_id: null };
    });
}
async function save() {
    const oldCover = coverDirty.value ? [selectedCover.value, coverAlt.value] : null;
    await perform(() => request('/' + encodeURIComponent(selectedId.value), 'PUT', draft.value));
    if (oldCover) {
        [selectedCover.value, coverAlt.value] = oldCover;
        confirmCover.value = false;
    }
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
.category-related {
    display: flex;
    align-items: center;
    gap: 6px 12px;
    flex-wrap: wrap;
    margin: 0 0 8px;
    font-size: 14px;
}
.category-related small {
    color: var(--color-text-muted);
    font-size: 12px;
}
.category-fields {
    display: grid;
    gap: 8px;
    min-width: 0;
    margin: 0;
    padding: 0;
    border: 0;
}
.category-dirty {
    color: #695a2e;
    font-size: 13px;
    font-weight: 650;
    margin: 4px 0;
}
.category-workspace > section {
    min-width: 0;
}
.category-workspace > section .category-form {
    border: 0;
    padding: 0;
    margin: 0;
}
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
