<template>
    <EditorShell ref="editorShell">
        <main class="container publication-list">
            <EditorPageHeader title="Спецпроекты и курсы">
                <template #actions>
                    <RouterLink class="button button--outline" :to="{ name: 'editor-drafts' }"
                        >К каталогу</RouterLink
                    >
                </template>
                <template #help>
                    <p>
                        Подборки содержат ссылки на оригинальные материалы. Снятые с публикации
                        главы скрываются автоматически. Новая подборка по умолчанию скрыта.
                    </p>
                </template>
            </EditorPageHeader>
            <p v-if="validationError" role="alert">{{ validationError }}</p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <div class="collection-toolbar">
                <button
                    class="button button--outline"
                    :disabled="busy || !secure"
                    @click="loadCollections()"
                >
                    Обновить список
                </button>
                <label
                    >Подборка<select
                        id="collection-selector"
                        :value="selected"
                        :disabled="busy"
                        @change="choose($event.target.value)"
                    >
                        <option value="">Новая подборка</option>
                        <option
                            v-if="selected && !collections.some(row => row.id === selected)"
                            :value="selected"
                        >
                            {{ draft.title }}
                        </option>
                        <option v-for="row in collections" :key="row.id" :value="row.id">
                            {{ row.title }}
                        </option>
                    </select></label
                >
                <button
                    v-if="nextCollection"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="loadCollections(true)"
                >
                    Ещё подборки
                </button>
                <button
                    v-if="selected"
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="reloadSelected"
                >
                    Загрузить актуальную версию
                </button>
            </div>
            <div v-if="loaded && !selected" class="collection-actions">
                <button type="button" class="button button--outline" @click="prepare('culture')">
                    Подготовить «Богословие и современная культура»</button
                ><button type="button" class="button button--outline" @click="prepare('parish')">
                    Подготовить «Приход в информационном пространстве»
                </button>
            </div>
            <EditorTabs
                v-if="loaded"
                v-model="activeTab"
                :tabs="collectionTabs"
                label="Разделы редактора подборок"
            />
            <form
                v-if="loaded"
                class="collection-form"
                novalidate
                @input="clearValidation"
                @change="clearValidation"
                @submit.prevent="saveValidated"
            >
                <fieldset :disabled="busy" class="collection-form-fields">
                    <section
                        v-show="activeTab === 'details'"
                        id="editor-panel-details"
                        role="tabpanel"
                        aria-labelledby="editor-tab-details"
                        data-collection-tab="details"
                        class="collection-tab-panel"
                    >
                        <label
                            >Название<input v-model="draft.title" required maxlength="200" /></label
                        ><label
                            >Адрес<input
                                v-model="draft.slug"
                                required
                                maxlength="100"
                                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                                :readonly="!!selected"
                        /></label>
                        <label
                            >Описание<textarea
                                v-model="draft.description"
                                maxlength="4000"
                                rows="4"
                            />
                        </label>
                        <label
                            >Тип<select v-model="draft.kind">
                                <option value="project">Спецпроект</option>
                                <option value="course">Курс / пособие</option>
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
                            ><input v-model="draft.is_visible" type="checkbox" /> Публичная страница
                            подборки</label
                        >
                    </section>
                    <section
                        v-show="activeTab === 'contents'"
                        id="editor-panel-contents"
                        role="tabpanel"
                        aria-labelledby="editor-tab-contents"
                        data-collection-tab="contents"
                        class="collection-tab-panel"
                    >
                        <section
                            v-for="(section, index) in draft.sections"
                            :key="index"
                            class="collection-section"
                        >
                            <label
                                >Название раздела<input
                                    v-model="section.title"
                                    maxlength="200"
                                    required
                            /></label>
                            <div class="collection-actions">
                                <button
                                    type="button"
                                    class="button button--outline"
                                    :disabled="!index"
                                    @click="move(draft.sections, index, -1)"
                                >
                                    Выше</button
                                ><button
                                    type="button"
                                    class="button button--outline"
                                    :disabled="index === draft.sections.length - 1"
                                    @click="move(draft.sections, index, 1)"
                                >
                                    Ниже</button
                                ><button
                                    type="button"
                                    class="button button--outline"
                                    @click="draft.sections.splice(index, 1)"
                                >
                                    Убрать раздел
                                </button>
                            </div>
                            <ol>
                                <li v-for="(id, i) in section.publication_ids" :key="id">
                                    <span>{{ labels[id] || 'Сохранённый материал' }}</span>
                                    <div class="collection-actions">
                                        <button
                                            type="button"
                                            class="button button--outline"
                                            :disabled="i === 0"
                                            @click="move(section.publication_ids, i, -1)"
                                        >
                                            ↑</button
                                        ><button
                                            type="button"
                                            class="button button--outline"
                                            :disabled="i === section.publication_ids.length - 1"
                                            @click="move(section.publication_ids, i, 1)"
                                        >
                                            ↓</button
                                        ><button
                                            type="button"
                                            class="button button--outline"
                                            @click="section.publication_ids.splice(i, 1)"
                                        >
                                            Убрать
                                        </button>
                                    </div>
                                </li>
                            </ol>
                            <label :for="'collection-material-' + index">Добавить материал</label
                            ><select
                                :id="'collection-material-' + index"
                                value=""
                                @change="add(section, $event.target)"
                            >
                                <option value="">Выберите материал</option>
                                <option
                                    v-for="row in materials"
                                    :key="row.publication_id"
                                    :value="row.publication_id"
                                    :disabled="hasMaterial(row.publication_id)"
                                >
                                    {{ row.title }} ({{ row.status }})
                                </option>
                            </select>
                        </section>
                        <div class="collection-actions">
                            <button
                                type="button"
                                class="button button--outline"
                                :disabled="draft.sections.length >= 20"
                                @click="draft.sections.push({ title: '', publication_ids: [] })"
                            >
                                Добавить раздел</button
                            ><button
                                type="button"
                                class="button button--outline"
                                :disabled="busy"
                                @click="loadMaterials()"
                            >
                                Загрузить материалы</button
                            ><button
                                v-if="nextMaterial"
                                type="button"
                                class="button button--outline"
                                :disabled="busy"
                                @click="loadMaterials(true)"
                            >
                                Ещё материалы
                            </button>
                        </div>
                    </section>
                    <button class="button button--primary" type="submit" :disabled="busy">
                        Сохранить подборку
                    </button>
                </fieldset>
            </form>
        </main>
    </EditorShell>
</template>
<script setup>
import EditorShell from '@/components/editor/EditorShell.vue';
import EditorTabs from '@/components/editor/EditorTabs.vue';
import { firstInvalidField, editorValidationMessage } from '@/domain/editor-form-validation.mjs';

import { ref, reactive, onMounted, nextTick } from 'vue';
import EditorPageHeader from '@/components/editor/EditorPageHeader.vue';
import { applyErrorSeo } from '@/seo';
const validationError = ref('');
let invalidField = null;
function clearValidation(event) {
    if (event.target === invalidField && invalidField.validity.valid) {
        validationError.value = '';
        invalidField = null;
    }
}
const activeTab = ref('details');
const collectionTabs = [
    { id: 'details', label: 'Настройки' },
    { id: 'contents', label: 'Содержание' }
];
const secure = window.isSecureContext && window.location.protocol === 'https:';
const empty = () => ({
    slug: '',
    title: '',
    description: '',
    kind: 'project',
    sort_order: 0,
    is_visible: false,
    sections: []
});
const collections = ref([]),
    materials = ref([]),
    nextCollection = ref(null),
    nextMaterial = ref(null),
    selected = ref(''),
    formVersion = ref(null),
    draft = ref(empty()),
    loaded = ref(false),
    busy = ref(false),
    error = ref(''),
    notice = ref(''),
    labels = reactive({});
const editorShell = ref(null);
async function request(path, method = 'GET', body) {
    const response = await fetch('/api/editor/' + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        headers: body ? { 'Content-Type': 'application/json' } : {},
        body: body ? JSON.stringify(body) : undefined
    });
    if ([401, 403].includes(response.status)) editorShell.value?.invalidate();
    const data = await response.json();
    if (!response.ok) {
        const failure = new Error(data.detail || 'Проверьте доступ к редакции.');
        failure.status = response.status;
        throw failure;
    }
    return data;
}
function collectionPage(before = null) {
    return request(
        'registry/collections' + (before ? '?before=' + encodeURIComponent(before) : '')
    );
}
async function loadCollections(more = false) {
    if (!secure) return;
    busy.value = true;
    error.value = '';
    try {
        const data = await collectionPage(more ? nextCollection.value : null);
        collections.value = [...(more ? collections.value : []), ...data.items];
        nextCollection.value = data.next_before;
        loaded.value = true;
        return true;
    } catch (e) {
        error.value = e.message;
        return false;
    } finally {
        busy.value = false;
    }
}
async function loadMaterials(more = false) {
    busy.value = true;
    error.value = '';
    try {
        const data = await request(
            'materials?status=all' +
                (more && nextMaterial.value
                    ? '&before=' + encodeURIComponent(nextMaterial.value)
                    : '')
        );
        materials.value = [...(more ? materials.value : []), ...data.items];
        nextMaterial.value = data.next_before;
        for (const row of data.items) labels[row.publication_id] = row.title;
    } catch (e) {
        error.value = e.message;
    } finally {
        busy.value = false;
    }
}
function choose(id) {
    const row = collections.value.find(x => x.id === id);
    if (id && !row) return;
    selected.value = id;
    // This version belongs to the data hydrated into the form, never to the refreshed list.
    formVersion.value = row?.version ?? null;
    draft.value = row
        ? JSON.parse(
              JSON.stringify({
                  slug: row.slug,
                  title: row.title,
                  description: row.description,
                  kind: row.kind,
                  sort_order: row.sort_order,
                  is_visible: row.is_visible,
                  sections: row.sections
              })
          )
        : empty();
}
async function reloadSelected() {
    const id = selected.value;
    if (!id || busy.value || !window.confirm('Заменить несохранённые правки актуальной версией?'))
        return;
    const originalDraft = draft.value;
    const originalVersion = formVersion.value;
    const originalSnapshot = JSON.stringify(originalDraft);
    const stillCurrent = () =>
        selected.value === id &&
        formVersion.value === originalVersion &&
        draft.value === originalDraft &&
        JSON.stringify(draft.value) === originalSnapshot;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        // The existing server contract permits at most 100 collections, 50 per page.
        // Do not commit a partial list or replace the version/draft on a failed page.
        const first = await collectionPage();
        let rows = first.items;
        let cursor = first.next_before;
        if (stillCurrent() && !rows.some(row => row.id === id) && cursor) {
            const second = await collectionPage(cursor);
            rows = [...rows, ...second.items];
            cursor = second.next_before;
        }
        if (!stillCurrent()) return;
        if (!rows.some(row => row.id === id)) {
            error.value = 'Подборка не найдена в списке. Несохранённые правки сохранены в форме.';
            return;
        }
        collections.value = rows;
        nextCollection.value = cursor;
        choose(id);
        notice.value = 'Актуальная версия загружена.';
    } catch (e) {
        if (stillCurrent()) error.value = e.message;
    } finally {
        busy.value = false;
    }
}
function prepare(kind) {
    draft.value =
        kind === 'culture'
            ? {
                  ...empty(),
                  slug: 'theology-and-modern-culture',
                  title: 'Богословие и современная культура',
                  sections: [{ title: 'Разборы произведений', publication_ids: [] }]
              }
            : {
                  ...empty(),
                  slug: 'parish-information-space',
                  title: 'Приход в информационном пространстве',
                  kind: 'course',
                  sections: [
                      'Организация работы',
                      'Приход и СМИ',
                      'Фото и видео',
                      'Выбор площадки',
                      'Сайт прихода',
                      'Этика и редакционная проверка',
                      'Инструменты и шаблоны'
                  ].map(title => ({ title, publication_ids: [] }))
              };
}
function hasMaterial(id) {
    return draft.value.sections.some(section => section.publication_ids.includes(id));
}
function add(section, element) {
    const id = element.value;
    if (
        id &&
        !hasMaterial(id) &&
        draft.value.sections.reduce((n, s) => n + s.publication_ids.length, 0) < 100
    )
        section.publication_ids.push(id);
    element.value = '';
}
function move(rows, i, d) {
    const [item] = rows.splice(i, 1);
    rows.splice(i + d, 0, item);
}
async function saveValidated(event) {
    const invalid = firstInvalidField(event.currentTarget);
    if (invalid) {
        activeTab.value = invalid.closest('[data-collection-tab]').dataset.collectionTab;
        await nextTick();
        invalidField = invalid;
        validationError.value = editorValidationMessage(invalid);
        invalid.focus();
        return;
    }
    validationError.value = '';
    invalidField = null;
    return save();
}
async function save() {
    if (busy.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        const id = selected.value;
        if (id && (!Number.isInteger(formVersion.value) || formVersion.value < 1)) {
            throw new Error('Версия формы неизвестна. Загрузите актуальную версию.');
        }
        const result = await request(
            'registry/collections' + (id ? '/' + id : ''),
            id ? 'PUT' : 'POST',
            { ...draft.value, ...(id ? { expected_version: formVersion.value } : {}) }
        );
        collections.value = [...collections.value.filter(x => x.id !== result.id), result];
        choose(result.id);
        notice.value = 'Подборка сохранена. Материалы не перепубликовывались.';
    } catch (e) {
        error.value =
            e.status === 409 && selected.value
                ? e.message +
                  '. Ваши правки остались в форме. Загрузите актуальную версию перед повторным редактированием.'
                : e.message;
    } finally {
        busy.value = false;
    }
}
onMounted(async () => {
    applyErrorSeo('Редакция');
    if (!secure) {
        error.value = 'Редактор недоступен без HTTPS.';
        return;
    }
    await loadCollections();
    if (loaded.value) await loadMaterials();
});
</script>
<style scoped>
.collection-toolbar {
    display: flex;
    align-items: flex-end;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 8px;
}
.collection-toolbar label {
    display: grid;
    gap: 4px;
    flex: 1 1 240px;
    min-width: 0;
}
.collection-toolbar select {
    width: 100%;
    min-width: 0;
}
.collection-tab-panel {
    display: grid;
    gap: 8px;
    min-width: 0;
}
.collection-form-fields {
    display: grid;
    gap: 12px;
    border: 0;
    padding: 0;
    margin: 0;
    min-width: 0;
}
.collection-form {
    display: grid;
    gap: 12px;
    max-width: 52rem;
}
.collection-form label {
    display: grid;
    gap: 4px;
    min-width: 0;
}
.collection-form input:not([type='checkbox']),
textarea,
select {
    width: 100%;
    min-width: 0;
    max-width: 100%;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 10px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
}
.collection-section {
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 14px;
    overflow-wrap: anywhere;
}
.collection-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-block: 8px;
}
</style>
