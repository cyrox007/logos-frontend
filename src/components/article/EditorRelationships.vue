<template>
    <details class="relationship-editor">
        <summary>Связанные материалы, цикл, словарь и генеалогия</summary>
        <p class="muted">
            Связи относятся к новой версии статьи и станут доступными только после публикации.
        </p>
        <label
            >Найти опубликованный материал<input
                v-model="query"
                maxlength="160"
                :disabled="disabled"
        /></label>
        <button
            type="button"
            class="button button--outline"
            :disabled="disabled || loading"
            @click="search"
        >
            Найти
        </button>
        <p v-if="error" role="alert">{{ error }}</p>
        <ul class="relationship-items">
            <li v-for="row in results" :key="row.id">
                <span>{{ row.title }}</span>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="
                        disabled || row.id === publicationId || model.related_ids.includes(row.id)
                    "
                    @click="add('related_ids', row)"
                >
                    Связать
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled || model.cycle_ids.includes(row.id)"
                    @click="add('cycle_ids', row)"
                >
                    В цикл
                </button>
            </li>
        </ul>
        <h3>Связанные материалы</h3>
        <ol class="relationship-items">
            <li v-for="(id, index) in model.related_ids" :key="id">
                <span>{{ labels[id] || 'Материал сейчас недоступен' }}</span>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled || index === 0"
                    @click="move('related_ids', index, -1)"
                >
                    ↑
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled || index === model.related_ids.length - 1"
                    @click="move('related_ids', index, 1)"
                >
                    ↓
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled"
                    @click="remove('related_ids', index)"
                >
                    Убрать
                </button>
            </li>
        </ol>
        <h3>Цикл лекций или исследований</h3>
        <label
            >Название цикла<input
                :value="model.cycle_title"
                maxlength="200"
                :disabled="disabled"
                @input="change({ cycle_title: $event.target.value })"
        /></label>
        <button
            class="button button--outline"
            type="button"
            :disabled="disabled || model.cycle_ids.includes(publicationId)"
            @click="add('cycle_ids', { id: publicationId, title: 'Текущий материал' })"
        >
            Включить текущую статью
        </button>
        <ol class="relationship-items">
            <li v-for="(id, index) in model.cycle_ids" :key="id">
                <span>{{
                    id === publicationId
                        ? 'Текущий материал'
                        : labels[id] || 'Материал сейчас недоступен'
                }}</span>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled || index === 0"
                    @click="move('cycle_ids', index, -1)"
                >
                    ↑
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled || index === model.cycle_ids.length - 1"
                    @click="move('cycle_ids', index, 1)"
                >
                    ↓
                </button>
                <button
                    class="button button--outline"
                    type="button"
                    :disabled="disabled"
                    @click="remove('cycle_ids', index)"
                >
                    Убрать
                </button>
            </li>
        </ol>
        <h3>Словарные термины</h3>
        <div v-for="(row, index) in model.terms" :key="index" class="relationship-fields">
            <label
                >Термин<input
                    :value="row.term"
                    maxlength="100"
                    :disabled="disabled"
                    @input="editRow('terms', index, { term: $event.target.value })"
            /></label>
            <label
                >Определение<textarea
                    :value="row.definition"
                    maxlength="2000"
                    :disabled="disabled"
                    @input="editRow('terms', index, { definition: $event.target.value })"
                />
            </label>
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="remove('terms', index)"
            >
                Убрать термин
            </button>
        </div>
        <button
            type="button"
            class="button button--outline"
            :disabled="disabled || model.terms.length >= 24"
            @click="append('terms', { term: '', definition: '' })"
        >
            Добавить термин
        </button>
        <h3>Церковная генеалогия</h3>
        <p>
            Перед публикацией откройте страницу персоны, храма или места на сайте генеалогии и
            подтвердите её соответствие материалу. Автоматического сбора данных нет.
        </p>
        <div v-for="(row, index) in model.genealogy" :key="index" class="relationship-fields">
            <label
                >Название<input
                    :value="row.label"
                    maxlength="200"
                    :disabled="disabled"
                    @input="
                        editRow('genealogy', index, {
                            label: $event.target.value,
                            confirmed: false
                        })
                    "
            /></label>
            <label
                >Публичная ссылка<input
                    :value="row.url"
                    maxlength="512"
                    :disabled="disabled"
                    @input="
                        editRow('genealogy', index, { url: $event.target.value, confirmed: false })
                    "
            /></label>
            <label
                ><input
                    type="checkbox"
                    :checked="row.confirmed"
                    :disabled="disabled"
                    @change="editRow('genealogy', index, { confirmed: $event.target.checked })"
                />
                Я проверил эту публичную страницу</label
            >
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="remove('genealogy', index)"
            >
                Убрать ссылку
            </button>
        </div>
        <button
            type="button"
            class="button button--outline"
            :disabled="disabled || model.genealogy.length >= 24"
            @click="append('genealogy', { label: '', url: '', confirmed: false })"
        >
            Добавить ссылку
        </button>
    </details>
</template>
<script setup>
import { ref, watch } from 'vue';
import PublicContentService from '@/API/PublicContentService';
const props = defineProps({
    model: Object,
    initialLabels: Object,
    publicationId: String,
    disabled: Boolean
});
const emit = defineEmits(['change']);
const query = ref(''),
    results = ref([]),
    loading = ref(false),
    error = ref(''),
    labels = ref({ ...props.initialLabels });
watch(
    () => props.initialLabels,
    value => {
        labels.value = { ...value };
    }
);
function change(patch) {
    emit('change', { ...props.model, ...patch });
}
function append(key, row) {
    change({ [key]: [...props.model[key], row] });
}
function add(key, row) {
    labels.value = { ...labels.value, [row.id]: row.title };
    append(key, row.id);
}
function remove(key, index) {
    change({ [key]: props.model[key].filter((_, i) => i !== index) });
}
function editRow(key, index, patch) {
    change({ [key]: props.model[key].map((row, i) => (i === index ? { ...row, ...patch } : row)) });
}
function move(key, index, step) {
    const next = [...props.model[key]];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    change({ [key]: next });
}
async function search() {
    loading.value = true;
    error.value = '';
    try {
        results.value =
            (await PublicContentService.getPublications({ q: query.value, limit: 24 })).data
                .items || [];
    } catch {
        error.value = 'Не удалось найти материалы.';
    } finally {
        loading.value = false;
    }
}
</script>
<style scoped>
.relationship-editor {
    display: grid;
    gap: 0.6rem;
    margin-block: 1rem;
}
.relationship-editor summary {
    cursor: pointer;
    font-weight: 600;
}
.relationship-fields,
.relationship-editor label {
    display: grid;
    gap: 0.5rem;
    margin-block: 0.6rem;
}
.relationship-items {
    display: grid;
    gap: 0.6rem;
    padding-left: 1rem;
}
.relationship-items li {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
}
.relationship-items span {
    flex-basis: 100%;
}
</style>
