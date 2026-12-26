<template>
    <section class="draft-panel draft-fields" aria-label="Авторы и источники">
        <h2>Авторы, аннотация и источники</h2>
        <p class="muted">
            Правки относятся только к рабочей версии. Сайт изменится после явной публикации.
        </p>
        <EditorRelationships
            :model="relationships"
            :initial-labels="metadata?.relationships?.labels"
            :publication-id="publicationId"
            :disabled="disabled"
            @change="relationships = $event"
        />
        <label for="metadata-abstract">Аннотация</label>
        <textarea
            id="metadata-abstract"
            v-model="abstract"
            maxlength="2000"
            rows="3"
            :disabled="disabled"
        />
        <label for="metadata-keywords">Ключевые слова (по одному на строку)</label>
        <textarea id="metadata-keywords" v-model="keywords" rows="3" :disabled="disabled" />
        <div v-for="kind in kinds" :key="kind">
            <h3>
                {{
                    kind === 'authors'
                        ? 'Авторы (в порядке указания)'
                        : 'Источники и литература (порядок нумерации)'
                }}
            </h3>
            <ol class="metadata-list">
                <li v-for="(row, i) in selected[kind]" :key="row.id">
                    <span>{{ label(row, kind) }}</span>
                    <div class="metadata-row-actions">
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="disabled || i === 0"
                            @click="move(kind, i, -1)"
                            :aria-label="'Выше: ' + label(row, kind)"
                        >
                            ↑
                        </button>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="disabled || i === selected[kind].length - 1"
                            @click="move(kind, i, 1)"
                            :aria-label="'Ниже: ' + label(row, kind)"
                        >
                            ↓
                        </button>
                        <button
                            class="button button--outline"
                            type="button"
                            :disabled="disabled"
                            @click="remove(kind, i)"
                        >
                            Убрать
                        </button>
                    </div>
                </li>
            </ol>
            <details @toggle="loadOnOpen(kind, $event)">
                <summary>
                    {{ kind === 'authors' ? 'Справочник авторов' : 'Справочник источников' }}
                </summary>
                <p v-if="loading[kind]" role="status">Загрузка…</p>
                <ul class="metadata-list">
                    <li v-for="row in registry[kind]" :key="row.id">
                        <span>{{ label(row, kind) }}</span>
                        <div class="metadata-row-actions">
                            <button
                                class="button button--outline"
                                type="button"
                                :disabled="
                                    disabled || selected[kind].some(item => item.id === row.id)
                                "
                                @click="add(kind, row)"
                            >
                                Добавить
                            </button>
                            <button
                                class="button button--outline"
                                v-if="selected[kind].some(item => item.id === row.id)"
                                type="button"
                                :disabled="disabled"
                                @click="refreshSnapshot(kind, row)"
                            >
                                Обновить снимок в статье
                            </button>
                            <button
                                class="button button--outline"
                                type="button"
                                :disabled="disabled"
                                v-if="canManageRegistry"
                                @click="edit(kind, row)"
                            >
                                Изменить запись
                            </button>
                        </div>
                    </li>
                </ul>
                <button
                    class="button button--outline"
                    v-if="cursor[kind]"
                    type="button"
                    :disabled="loading[kind]"
                    @click="load(kind, true)"
                >
                    Ещё записи
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="loading[kind]"
                    @click="load(kind)"
                >
                    Обновить список
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled"
                    v-if="canManageRegistry"
                    @click="edit(kind)"
                >
                    Новая запись
                </button>
                <div v-if="editor?.kind === kind" class="metadata-registry-form">
                    <template v-if="kind === 'authors'">
                        <label for="registry-name">Имя автора</label>
                        <input
                            id="registry-name"
                            v-model="editor.name"
                            maxlength="255"
                            :disabled="disabled"
                        />
                        <label for="registry-bio">Биография</label>
                        <textarea
                            id="registry-bio"
                            v-model="editor.biography"
                            rows="4"
                            maxlength="4000"
                            :disabled="disabled"
                        />
                    </template>
                    <template v-else>
                        <label for="registry-description">Библиографическое описание</label>
                        <textarea
                            id="registry-description"
                            v-model="editor.description"
                            rows="3"
                            maxlength="1000"
                            :disabled="disabled"
                        />
                        <label for="registry-url"
                            >Ссылка на документ (HTTP(S), необязательно)</label
                        >
                        <input
                            id="registry-url"
                            v-model="editor.url"
                            maxlength="2048"
                            :disabled="disabled"
                        />
                        <label for="registry-archive"
                            >Архивная ссылка (фонд, опись, дело, лист)</label
                        >
                        <input
                            id="registry-archive"
                            v-model="editor.archive_reference"
                            maxlength="1000"
                            :disabled="disabled"
                        />
                    </template>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="disabled || writing"
                        @click="saveRegistry"
                    >
                        Сохранить запись справочника
                    </button>
                    <button
                        class="button button--outline"
                        type="button"
                        :disabled="writing"
                        @click="editor = null"
                    >
                        Отмена
                    </button>
                    <p class="muted">
                        Сохранение справочника не изменяет опубликованные снимки или рабочую версию
                        статьи.
                    </p>
                </div>
            </details>
        </div>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <p class="muted" role="status">
            Объём JSON в UTF-8: {{ Math.ceil(requestBytes / 1024) }} из 256 КиБ.
        </p>
        <p v-if="requestTooLarge" role="alert">
            Метаданные превышают 256 КиБ. Сократите объём; введённые данные останутся в форме.
        </p>
        <button
            class="button button--primary"
            type="button"
            :disabled="!canSave || writing || !!editor || requestTooLarge"
            @click="emit('save', submittedMetadata)"
        >
            Сохранить метаданные рабочей версии
        </button>
        <button
            class="button button--outline"
            type="button"
            :disabled="!changed || disabled"
            @click="reset"
        >
            Отменить правки метаданных
        </button>
        <p v-if="!canSave && changed" class="muted">
            Сначала сохраните текст и завершите остальные операции редактора.
        </p>
    </section>
</template>
<script setup>
import { computed, reactive, ref, watch } from 'vue';
import EditorRelationships from './EditorRelationships.vue';
import { MAX_METADATA_BYTES, metadataRequestBytes } from '@/domain/editor-metadata-budget.mjs';
const props = defineProps({
    metadata: Object,
    publicationId: String,
    canManageRegistry: Boolean,
    resetToken: Number,
    disabled: Boolean,
    canSave: Boolean,
    draftVersion: Number,
    stateVersion: Number,
    request: { type: Function, required: true }
});
const emit = defineEmits(['save', 'dirty', 'session-expired']);
const kinds = ['authors', 'sources'];
const abstract = ref('');
const keywords = ref('');
const selected = reactive({ authors: [], sources: [] });
const registry = reactive({ authors: [], sources: [] });
const cursor = reactive({ authors: null, sources: null });
const refresh = reactive({ authors: {}, sources: {} });
const loading = reactive({ authors: false, sources: false });
const loaded = reactive({ authors: false, sources: false });
const editor = ref(null);
const writing = ref(false);
const error = ref('');
const notice = ref('');
function relationPayload(value) {
    return {
        related_ids: value?.related_ids || [],
        cycle_title: value?.cycle_title || '',
        cycle_ids: value?.cycle_ids || [],
        terms: (value?.terms || []).map(row => ({ term: row.term, definition: row.definition })),
        genealogy: value?.genealogy || []
    };
}
const relationships = ref(relationPayload(props.metadata?.relationships));
const original = computed(() => ({
    author_ids: (props.metadata?.authors || []).map(x => x.id),
    source_ids: (props.metadata?.bibliography || []).map(x => x.id),
    abstract: props.metadata?.abstract || '',
    keywords: props.metadata?.keywords || [],
    relationships: relationPayload(props.metadata?.relationships)
}));
const payload = computed(() => ({
    author_ids: selected.authors.map(x => x.id),
    source_ids: selected.sources.map(x => x.id),
    abstract: abstract.value.trim(),
    keywords: keywords.value
        .split('\n')
        .map(x => x.trim())
        .filter(Boolean),
    relationships: relationships.value
}));
function metadataPayload() {
    const { relationships: relationFields, ...rest } = payload.value;
    return props.metadata?.relationships ||
        JSON.stringify(relationFields) !== JSON.stringify(original.value.relationships)
        ? { ...rest, relationships: relationFields }
        : rest;
}
const submittedMetadata = computed(() => ({
    ...metadataPayload(),
    author_refresh: refresh.authors,
    source_refresh: refresh.sources
}));
const requestBytes = computed(() =>
    metadataRequestBytes(props.draftVersion, props.stateVersion, submittedMetadata.value)
);
const requestTooLarge = computed(() => requestBytes.value > MAX_METADATA_BYTES);
const changed = computed(
    () =>
        JSON.stringify(payload.value) !== JSON.stringify(original.value) ||
        Object.keys(refresh.authors).length > 0 ||
        Object.keys(refresh.sources).length > 0
);
watch([changed, editor], () => emit('dirty', changed.value || !!editor.value));
function reset() {
    relationships.value = relationPayload(props.metadata?.relationships);
    abstract.value = original.value.abstract;
    keywords.value = original.value.keywords.join('\n');
    selected.authors = [...(props.metadata?.authors || [])];
    selected.sources = [...(props.metadata?.bibliography || [])];
    editor.value = null;
    refresh.authors = {};
    refresh.sources = {};
    error.value = '';
}
watch(() => props.resetToken, reset, { immediate: true });
function label(row, kind) {
    return kind === 'authors' ? row.name : row.description;
}
function add(kind, row) {
    selected[kind].push(row);
    refresh[kind][row.id] = row.version;
}
function refreshSnapshot(kind, row) {
    selected[kind] = selected[kind].map(item => (item.id === row.id ? row : item));
    refresh[kind][row.id] = row.version;
}
function remove(kind, i) {
    const [row] = selected[kind].splice(i, 1);
    delete refresh[kind][row.id];
}
function move(kind, i, direction) {
    const [row] = selected[kind].splice(i, 1);
    selected[kind].splice(i + direction, 0, row);
}
function loadOnOpen(kind, event) {
    if (event.target.open && !loaded[kind]) load(kind);
}
async function load(kind, more = false) {
    if (loading[kind]) return;
    loading[kind] = true;
    error.value = '';
    try {
        const result = await props.request(
            '/api/editor/registry/' +
                kind +
                (more && cursor[kind] ? '?before=' + encodeURIComponent(cursor[kind]) : '')
        );
        if (result.status === 401) return emit('session-expired');
        if (result.status !== 200 || !Array.isArray(result.body?.items))
            throw new Error('Справочник недоступен');
        registry[kind] = [...(more ? registry[kind] : []), ...result.body.items];
        cursor[kind] = result.body.next_before;
        loaded[kind] = true;
    } catch {
        error.value = 'Не удалось загрузить справочник.';
    } finally {
        loading[kind] = false;
    }
}
function edit(kind, row = null) {
    if (!props.canManageRegistry) return;
    if (editor.value && !window.confirm('Отбросить правки записи справочника?')) return;
    editor.value =
        kind === 'authors'
            ? {
                  kind,
                  id: row?.id,
                  version: row?.version,
                  name: row?.name || '',
                  biography: row?.biography || ''
              }
            : {
                  kind,
                  id: row?.id,
                  version: row?.version,
                  description: row?.description || '',
                  url: row?.url || '',
                  archive_reference: row?.archive_reference || ''
              };
}
async function saveRegistry() {
    if (!editor.value || writing.value) return;
    const { kind, id, version, ...fields } = editor.value;
    writing.value = true;
    error.value = '';
    notice.value = '';
    try {
        const result = await props.request(
            '/api/editor/registry/' + kind + (id ? '/' + encodeURIComponent(id) : ''),
            id ? 'PUT' : 'POST',
            { ...fields, ...(id ? { expected_version: version } : {}) }
        );
        if (result.status === 401) return emit('session-expired');
        if (result.status !== 200 && result.status !== 201)
            throw new Error(
                result.status === 409
                    ? 'Запись изменилась. Обновите список.'
                    : 'Проверьте поля записи.'
            );
        const row = result.body;
        if (!row?.id)
            throw new Error('Результат сохранения неизвестен. Обновите список перед повтором.');
        registry[kind] = [...registry[kind].filter(item => item.id !== row.id), row];
        editor.value = null;
        notice.value =
            'Запись сохранена. Добавьте её в рабочую версию или нажмите «Обновить снимок в статье».';
    } catch (failure) {
        error.value =
            failure?.message || 'Результат сохранения неизвестен. Обновите список перед повтором.';
    } finally {
        writing.value = false;
    }
}
</script>
<style scoped>
input,
textarea {
    width: 100%;
    max-width: 100%;
    border: 1px solid var(--color-border);
    border-radius: 10px;
    padding: 10px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
}
textarea {
    min-height: 96px;
    resize: vertical;
}
label {
    font-weight: 700;
}
button:disabled {
    opacity: 0.65;
    cursor: not-allowed;
}
.metadata-row-actions .button {
    min-height: 44px;
    padding: 8px 12px;
}
details {
    overflow-wrap: anywhere;
}
.metadata-list {
    padding-inline-start: 1.5rem;
    overflow-wrap: anywhere;
}
.metadata-list li {
    margin-block: 0.6rem;
}
.metadata-row-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
}
.metadata-registry-form {
    display: grid;
    gap: 0.5rem;
    margin-block: 1rem;
}
</style>
