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
            <div v-if="!accessVerified">
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy"
                    @click="retryAccess"
                >
                    Проверить доступ к подборкам
                </button>
            </div>
            <template v-if="accessVerified">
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
                    <button
                        type="button"
                        class="button button--outline"
                        @click="prepare('culture')"
                    >
                        Подготовить «Богословие и современная культура»</button
                    ><button
                        type="button"
                        class="button button--outline"
                        @click="prepare('parish')"
                    >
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
                                >Название<input
                                    v-model="draft.title"
                                    required
                                    maxlength="200" /></label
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
                                ><input v-model="draft.is_visible" type="checkbox" /> Публичная
                                страница подборки</label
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
                            <div v-if="!hierarchy" class="collection-actions">
                                <button
                                    type="button"
                                    class="button button--outline"
                                    @click="enableHierarchy"
                                >
                                    Включить подразделы и предупреждения
                                </button>
                            </div>
                            <section
                                v-for="(section, index) in draft.sections"
                                :key="section.id || index"
                                class="collection-section"
                                :class="{
                                    'collection-section--nested': hierarchy && section.parent_id
                                }"
                            >
                                <label
                                    >Название раздела<input
                                        v-model="section.title"
                                        maxlength="200"
                                        required
                                /></label>
                                <template v-if="hierarchy">
                                    <label
                                        >Родительский раздел
                                        <select
                                            :value="section.parent_id || ''"
                                            :aria-label="'Родительский раздел ' + (index + 1)"
                                            @change="changeParent(index, $event)"
                                        >
                                            <option value="">Верхний уровень</option>
                                            <option
                                                v-for="parent in parentOptions(
                                                    draft.sections,
                                                    index
                                                )"
                                                :key="parent.id"
                                                :value="parent.id"
                                            >
                                                {{ parent.title || 'Без названия' }}
                                            </option>
                                        </select>
                                    </label>
                                    <label
                                        ><input v-model="section.spoiler_warning" type="checkbox" />
                                        Предупреждать о спойлерах в этом разделе и его
                                        подразделах</label
                                    >
                                </template>
                                <div class="collection-actions">
                                    <button
                                        type="button"
                                        class="button button--outline"
                                        :disabled="
                                            hierarchy
                                                ? siblingIndex(draft.sections, index, -1) < 0
                                                : !index
                                        "
                                        @click="moveSection(index, -1)"
                                    >
                                        Выше</button
                                    ><button
                                        type="button"
                                        class="button button--outline"
                                        :disabled="
                                            hierarchy
                                                ? siblingIndex(draft.sections, index, 1) < 0
                                                : index === draft.sections.length - 1
                                        "
                                        @click="moveSection(index, 1)"
                                    >
                                        Ниже</button
                                    ><button
                                        type="button"
                                        class="button button--outline"
                                        @click="removeSection(index)"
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
                                <label :for="'collection-material-' + index"
                                    >Добавить материал</label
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
                                    @click="draft.sections.push(newSection(hierarchy))"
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
            </template>
        </main>
    </EditorShell>
</template>
<script setup>
import EditorShell from '@/components/editor/EditorShell.vue';
import EditorTabs from '@/components/editor/EditorTabs.vue';
import { firstInvalidField, editorValidationMessage } from '@/domain/editor-form-validation.mjs';

import { ref, reactive, onMounted, nextTick } from 'vue';
import {
    structuredSections,
    upgradeSections,
    siblingIndex,
    moveSubtree,
    parentOptions,
    setParent,
    removeSubtree,
    newSection
} from '@/domain/collection-sections.mjs';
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
    hierarchy = ref(false),
    loaded = ref(false),
    busy = ref(false),
    error = ref(''),
    notice = ref(''),
    labels = reactive({});
const editorShell = ref(null);
const accessVerified = ref(false);
let initialActor = null;
function resetPrivate() {
    accessVerified.value = false;
    collections.value = [];
    materials.value = [];
    Object.keys(labels).forEach(key => delete labels[key]);
    nextCollection.value = nextMaterial.value = null;
    selected.value = '';
    formVersion.value = null;
    draft.value = empty();
    hierarchy.value = false;
    loaded.value = false;
    editorShell.value?.invalidate();
}
async function verifyActor() {
    let response, me;
    try {
        response = await fetch('/api/editor/me', {
            credentials: 'same-origin',
            cache: 'no-store',
            redirect: 'error'
        });
        me = await response.json().catch(() => null);
    } catch {
        accessVerified.value = false;
        throw Error(
            'Не удалось подтвердить доступ. Несохранённые поля скрыты до повторной проверки.'
        );
    }
    if (!response.ok || !me?.uid || !Array.isArray(me.permissions)) {
        accessVerified.value = false;
        if (response.status === 401 || response.status === 403) resetPrivate();
        throw Error(
            'Не удалось подтвердить доступ. Несохранённые поля скрыты до повторной проверки.'
        );
    }
    const identity = JSON.stringify([me.uid, me.role, [...me.permissions].sort()]);
    if (
        !me.permissions.includes('category') ||
        (initialActor !== null && initialActor.identity !== identity)
    ) {
        resetPrivate();
        throw Error('Редакторская сессия или полномочия изменились. Откройте редакцию заново.');
    }
    if (initialActor === null) initialActor = { uid: me.uid, identity };
    accessVerified.value = true;
}
async function retryAccess() {
    if (busy.value) return;
    try {
        await verifyActor();
        error.value = '';
        if (!loaded.value) {
            await loadCollections();
            if (loaded.value) await loadMaterials();
        }
    } catch (e) {
        error.value = e.message;
    }
}
async function request(path, method = 'GET', body) {
    await verifyActor();
    const response = await fetch('/api/editor/' + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        headers: {
            ...(body ? { 'Content-Type': 'application/json' } : {}),
            ...(path.startsWith('registry/collections')
                ? { 'X-Logos-Research-Actor': initialActor.uid }
                : {})
        },
        body: body ? JSON.stringify(body) : undefined
    });
    if ([401, 403].includes(response.status)) editorShell.value?.invalidate();
    const data = await response.json();
    await verifyActor();
    if (data?.code === 'research_actor_mismatch') {
        resetPrivate();
        throw Error('Редакторская сессия изменилась.');
    }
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
    hierarchy.value = structuredSections(draft.value.sections);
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
    hierarchy.value = false;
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
function enableHierarchy() {
    if (hierarchy.value) return;
    if (
        !window.confirm(
            'Включить устойчивые подразделы в этой подборке? Существующие материалы и порядок сохранятся.'
        )
    )
        return;
    draft.value.sections = upgradeSections(draft.value.sections);
    hierarchy.value = true;
}
function moveSection(index, delta) {
    if (hierarchy.value) moveSubtree(draft.value.sections, index, delta);
    else move(draft.value.sections, index, delta);
}
function changeParent(index, event) {
    if (!setParent(draft.value.sections, index, event.target.value || null))
        event.target.value = draft.value.sections[index].parent_id || '';
}
function removeSection(index) {
    if (hierarchy.value) {
        if (!window.confirm('Убрать раздел и его подразделы из подборки? Статьи не удаляются.'))
            return;
        removeSubtree(draft.value.sections, index);
    } else draft.value.sections.splice(index, 1);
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
            {
                ...draft.value,
                ...(hierarchy.value ? { section_schema: 2 } : {}),
                ...(id ? { expected_version: formVersion.value } : {})
            }
        );
        if (
            !result ||
            typeof result.id !== 'string' ||
            (id && result.id !== id) ||
            !Number.isInteger(result.version) ||
            result.version !== (id ? formVersion.value + 1 : 1) ||
            !Array.isArray(result.sections)
        )
            throw Error('Не удалось подтвердить сохранение подборки.');
        if (
            (hierarchy.value &&
                !result.sections.every(
                    (row, i) =>
                        row.id === draft.value.sections[i]?.id &&
                        row.parent_id === draft.value.sections[i]?.parent_id &&
                        row.title === draft.value.sections[i]?.title.trim() &&
                        row.spoiler_warning === draft.value.sections[i]?.spoiler_warning &&
                        JSON.stringify(row.publication_ids) ===
                            JSON.stringify(draft.value.sections[i]?.publication_ids)
                )) ||
            (hierarchy.value &&
                (result.sections.length !== draft.value.sections.length ||
                    result.slug !== draft.value.slug.trim() ||
                    result.title !== draft.value.title.trim() ||
                    result.description !== draft.value.description.trim() ||
                    result.kind !== draft.value.kind ||
                    result.sort_order !== draft.value.sort_order ||
                    result.is_visible !== draft.value.is_visible))
        )
            throw Error('Не подтверждён состав подразделов. Ввод сохранён.');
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
.collection-section--nested {
    border-inline-start: 3px solid var(--editor-border, #d2d1cb);
    padding-inline-start: 10px;
}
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
