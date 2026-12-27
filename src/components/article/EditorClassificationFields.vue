<template>
    <details class="classification" @toggle="open">
        <summary>Рубрики, тип и происхождение материала</summary>
        <p class="muted">
            Основная рубрика сохраняет адрес. Дополнительные рубрики применяются после публикации.
        </p>
        <label for="secondary-categories">Дополнительные рубрики (можно выбрать несколько)</label>
        <select
            id="secondary-categories"
            multiple
            size="6"
            :disabled="disabled"
            @change="
                emit(
                    'categories',
                    Array.from($event.target.selectedOptions, x => x.value)
                )
            "
        >
            <option
                v-for="row in categoryChoices"
                :key="row.id"
                :value="row.id"
                :selected="categoryIds.includes(row.id)"
            >
                {{ row.label }}
            </option>
        </select>
        <p class="muted">Выбрано {{ categoryIds.length }} из 24.</p>
        <label for="publication-type">Тип публикации</label>
        <select
            id="publication-type"
            :value="classification.publication_type_id || ''"
            :disabled="disabled || loading"
            @change="setType($event.target.value || null)"
        >
            <option value="">Не указан</option>
            <option v-for="row in typeChoices" :key="row.id" :value="row.id">{{ row.name }}</option>
        </select>
        <button
            v-if="cursor"
            type="button"
            class="button button--outline"
            :disabled="loading"
            @click="load(true)"
        >
            Ещё типы
        </button>
        <label for="publication-origin">Происхождение</label>
        <select
            id="publication-origin"
            :value="classification.origin"
            :disabled="disabled"
            @change="change({ origin: $event.target.value, origin_source_id: null })"
        >
            <option value="unspecified">Не указано</option>
            <option value="author">Авторская работа</option>
            <option value="archive">Архивный материал</option>
        </select>
        <template v-if="classification.origin === 'archive'">
            <label for="origin-source">Источник из библиографии (необязательно)</label>
            <select
                id="origin-source"
                :value="classification.origin_source_id || ''"
                :disabled="disabled"
                @change="change({ origin_source_id: $event.target.value || null })"
            >
                <option value="">Не указан</option>
                <option v-for="row in sources" :key="row.id" :value="row.id">
                    {{ row.description }}
                </option>
            </select>
        </template>
        <template v-if="chosenType?.review_date_applicable">
            <label for="checked-on">Дата проверки актуальности (не дата публикации)</label>
            <input
                id="checked-on"
                type="date"
                :value="classification.checked_on || ''"
                :disabled="disabled"
                @input="change({ checked_on: $event.target.value || null })"
            />
        </template>
        <fieldset v-if="canManage" :disabled="disabled || writing" class="classification-form">
            <h3>Справочник типов публикаций</h3>
            <label for="managed-publication-type">Запись</label>
            <select
                id="managed-publication-type"
                :value="managedId"
                :disabled="disabled"
                @change="choose($event.target.value)"
            >
                <option value="">Новый тип</option>
                <option v-for="row in types" :key="row.id" :value="row.id">{{ row.name }}</option>
            </select>
            <label for="type-name">Название</label
            ><input id="type-name" v-model="typeName" maxlength="100" :disabled="disabled" />
            <label
                ><input v-model="typeChecked" type="checkbox" :disabled="disabled" /> Применима дата
                проверки актуальности</label
            >
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled || writing || !typeName.trim()"
                @click="saveType"
            >
                Сохранить тип
            </button>
            <p class="muted">Изменения справочника не меняют сохранённые редакции.</p>
        </fieldset>
        <p v-if="error" role="alert">{{ error }}</p>
    </details>
</template>
<script setup>
import { computed, ref } from 'vue';
const props = defineProps({
    categoryIds: Array,
    categoryOptions: Array,
    primaryCategory: String,
    classification: Object,
    currentType: Object,
    sources: Array,
    disabled: Boolean,
    canManage: Boolean,
    request: Function
});
const emit = defineEmits(['categories', 'change', 'session-expired']);
const types = ref([]),
    cursor = ref(null),
    loaded = ref(false),
    loading = ref(false),
    writing = ref(false),
    error = ref(''),
    managedId = ref(''),
    typeName = ref(''),
    typeChecked = ref(false);
const categoryChoices = computed(() => {
    const rows = (props.categoryOptions || []).filter(
        row => row.id !== props.primaryCategory || props.categoryIds.includes(row.id)
    );
    return [
        ...rows,
        ...props.categoryIds
            .filter(id => !rows.some(row => row.id === id))
            .map(id => ({ id, label: 'Скрытая рубрика (сохранённая)' }))
    ];
});
const typeChoices = computed(() =>
    props.currentType && !types.value.some(row => row.id === props.currentType.id)
        ? [props.currentType, ...types.value]
        : types.value
);
const chosenType = computed(() =>
    props.currentType?.id === props.classification.publication_type_id
        ? props.currentType
        : typeChoices.value.find(row => row.id === props.classification.publication_type_id)
);
function change(fields) {
    emit('change', { ...props.classification, ...fields });
}
function setType(id) {
    const row = typeChoices.value.find(item => item.id === id);
    change({
        publication_type_id: id,
        checked_on: row?.review_date_applicable ? props.classification.checked_on : null
    });
}
function open(event) {
    if (event.target.open && !loaded.value) load();
}
async function load(more = false) {
    loading.value = true;
    error.value = '';
    try {
        const result = await props.request(
            '/api/editor/registry/publication-types' +
                (more && cursor.value ? '?before=' + encodeURIComponent(cursor.value) : '')
        );
        if (result.status === 401) return emit('session-expired');
        if (result.status !== 200 || !Array.isArray(result.body?.items)) throw new Error();
        types.value = [...(more ? types.value : []), ...result.body.items];
        cursor.value = result.body.next_before;
        loaded.value = true;
    } catch {
        error.value = 'Не удалось загрузить типы материалов.';
    } finally {
        loading.value = false;
    }
}
function choose(id) {
    managedId.value = id;
    const row = types.value.find(item => item.id === id);
    typeName.value = row?.name || '';
    typeChecked.value = row?.review_date_applicable || false;
}
async function saveType() {
    writing.value = true;
    error.value = '';
    try {
        const row = types.value.find(item => item.id === managedId.value);
        const result = await props.request(
            '/api/editor/registry/publication-types' + (row ? '/' + row.id : ''),
            row ? 'PUT' : 'POST',
            {
                name: typeName.value,
                review_date_applicable: typeChecked.value,
                ...(row ? { expected_version: row.version } : {})
            }
        );
        if (result.status === 401) return emit('session-expired');
        if (![200, 201].includes(result.status) || !result.body?.id) throw new Error();
        types.value = [...types.value.filter(item => item.id !== result.body.id), result.body];
        choose(result.body.id);
    } catch {
        error.value = 'Не удалось сохранить тип. Обновите список перед повтором.';
    } finally {
        writing.value = false;
    }
}
</script>
<style scoped>
.classification {
    display: grid;
    gap: 8px;
    margin-block: 12px;
    min-width: 0;
}
.classification label,
.classification-form {
    display: block;
    margin-block: 8px;
}
select,
input:not([type='checkbox']) {
    width: 100%;
    min-width: 0;
    max-width: 100%;
    padding: 10px;
    border: 1px solid var(--color-border);
    border-radius: 8px;
    background: var(--color-surface-muted);
    color: inherit;
    font: inherit;
}
</style>
