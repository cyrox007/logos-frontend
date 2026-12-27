<template>
    <details class="context-fields" @toggle="open">
        <summary>Произведения, цитирование и приложения</summary>
        <p class="muted">
            Все связи сохраняются с редакцией. Не добавляйте непроверенные цитаты или закрытые файлы
            для публикации.
        </p>
        <h3>Художественные произведения</h3>
        <ul>
            <li v-for="id in model.work_ids" :key="id">
                {{
                    works.find(row => row.id === id)?.title ||
                    initialWorks.find(row => row.id === id)?.title ||
                    'Сохранённое произведение'
                }}
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="disabled"
                    @click="change({ work_ids: model.work_ids.filter(x => x !== id) })"
                >
                    Убрать
                </button>
            </li>
        </ul>
        <label for="context-work">Добавить произведение</label
        ><select id="context-work" value="" :disabled="disabled" @change="addWork($event.target)">
            <option value="">Выберите запись</option>
            <option
                v-for="row in works"
                :key="row.id"
                :value="row.id"
                :disabled="model.work_ids.includes(row.id)"
            >
                {{ row.title }}
            </option>
        </select>
        <button
            type="button"
            class="button button--outline"
            v-if="workCursor"
            @click="loadWorks(true)"
            :disabled="loading"
        >
            Ещё произведения
        </button>
        <label
            ><input
                type="checkbox"
                :checked="model.spoiler_warning"
                :disabled="disabled"
                @change="change({ spoiler_warning: $event.target.checked })"
            />
            Предупредить о спойлерах перед текстом</label
        >
        <fieldset v-if="canManage" :disabled="disabled || writing" class="context-box">
            <h3>Справочник произведений</h3>
            <label
                >Запись<select
                    :value="editId"
                    :disabled="disabled"
                    @change="chooseWork($event.target.value)"
                >
                    <option value="">Новое произведение</option>
                    <option v-for="row in works" :key="row.id" :value="row.id">
                        {{ row.title }}
                    </option>
                </select></label
            >
            <label
                >Название<input v-model="work.title" maxlength="255" :disabled="disabled"
            /></label>
            <label
                >Вид<select v-model="work.kind" :disabled="disabled">
                    <option v-for="(label, key) in workKinds" :key="key" :value="key">
                        {{ label }}
                    </option>
                </select></label
            >
            <label
                >Год<input
                    v-model.number="work.year"
                    type="number"
                    min="1"
                    max="2200"
                    :disabled="disabled"
            /></label>
            <label>Жанр<input v-model="work.genre" maxlength="200" :disabled="disabled" /></label
            ><label
                >Создатели<textarea
                    v-model="work.creators"
                    maxlength="1000"
                    :disabled="disabled"
                /></label
            ><label
                >Персонажи<textarea
                    v-model="work.characters"
                    maxlength="1000"
                    :disabled="disabled"
                /></label
            ><label
                >Богословские вопросы<textarea
                    v-model="work.questions"
                    maxlength="2000"
                    :disabled="disabled"
                />
            </label>
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled || writing || !work.title.trim()"
                @click="saveWork"
            >
                Сохранить справочник
            </button>
        </fieldset>
        <h3>Библейские ссылки</h3>
        <div v-for="(row, i) in model.scripture" :key="i" class="context-box">
            <label :for="'context-book-' + i">Книга</label
            ><select
                :id="'context-book-' + i"
                :value="row.book"
                :disabled="disabled"
                @change="update('scripture', i, { book: $event.target.value, chapter: 1 })"
            >
                <option value="">Выберите книгу</option>
                <option v-for="book in books" :key="book.name" :value="book.name">
                    {{ book.name }}
                </option>
            </select>
            <div class="context-numbers">
                <label
                    >Глава<input
                        :id="'context-chapter-' + i"
                        type="number"
                        min="1"
                        :max="books.find(book => book.name === row.book)?.chapters || 151"
                        :value="row.chapter"
                        :disabled="disabled"
                        @input="
                            update('scripture', i, { chapter: $event.target.valueAsNumber })
                        " /></label
                ><label
                    >Стих с<input
                        :id="'context-verse-start-' + i"
                        type="number"
                        min="1"
                        max="176"
                        :value="row.verse_start"
                        :disabled="disabled"
                        @input="
                            update('scripture', i, { verse_start: $event.target.valueAsNumber })
                        " /></label
                ><label
                    >по<input
                        :id="'context-verse-end-' + i"
                        type="number"
                        min="1"
                        max="176"
                        :value="row.verse_end"
                        :disabled="disabled"
                        @input="update('scripture', i, { verse_end: $event.target.valueAsNumber })"
                /></label>
            </div>
            <label
                >Перевод<input
                    :id="'context-translation-' + i"
                    :value="row.translation"
                    maxlength="160"
                    :disabled="disabled"
                    @input="update('scripture', i, { translation: $event.target.value })"
            /></label>
            <label :for="'context-source-' + i">Источник из библиографии</label
            ><select
                :id="'context-source-' + i"
                :value="row.source_id || ''"
                :disabled="disabled"
                @change="
                    update('scripture', i, {
                        source_id: $event.target.value || null,
                        verified: false
                    })
                "
            >
                <option value="">Не указан</option>
                <option v-for="source in sources" :key="source.id" :value="source.id">
                    {{ source.description }}
                </option>
            </select>
            <label
                >Проверенный текст (необязательно)<textarea
                    :id="'context-excerpt-' + i"
                    :value="row.excerpt"
                    maxlength="2000"
                    :disabled="disabled"
                    @input="
                        update('scripture', i, { excerpt: $event.target.value, verified: false })
                    "
                />
            </label>
            <label
                ><input
                    :id="'context-verified-' + i"
                    type="checkbox"
                    :checked="row.verified"
                    :disabled="disabled || !row.excerpt || !row.source_id || !row.translation"
                    @change="update('scripture', i, { verified: $event.target.checked })"
                />
                Проверены перевод, источник и допустимость цитирования</label
            >
            <button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="remove('scripture', i)"
            >
                Убрать ссылку
            </button>
        </div>
        <button
            type="button"
            class="button button--outline"
            :disabled="disabled || model.scripture.length >= 30"
            @click="
                append('scripture', {
                    book: '',
                    chapter: 1,
                    verse_start: 1,
                    verse_end: 1,
                    translation: '',
                    source_id: null,
                    excerpt: '',
                    verified: false
                })
            "
        >
            Добавить библейскую ссылку
        </button>
        <h3>Святоотеческое цитирование</h3>
        <div v-for="(row, i) in model.patristic" :key="i" class="context-box">
            <label
                >Труд из библиографии<select
                    :value="row.source_id"
                    :disabled="disabled"
                    @change="update('patristic', i, { source_id: $event.target.value })"
                >
                    <option value="">Выберите источник с автором и трудом</option>
                    <option
                        v-for="source in sources.filter(s => s.author_id && s.work_title)"
                        :key="source.id"
                        :value="source.id"
                    >
                        {{ source.work_title }} — {{ source.description }}
                    </option>
                </select></label
            ><label
                >Глава, раздел или страница<input
                    :value="row.locator"
                    maxlength="300"
                    :disabled="disabled"
                    @input="update('patristic', i, { locator: $event.target.value })" /></label
            ><label
                >Вид<select
                    :value="row.mode"
                    :disabled="disabled"
                    @change="update('patristic', i, { mode: $event.target.value })"
                >
                    <option value="quote">Прямая цитата</option>
                    <option value="paraphrase">Пересказ</option>
                </select></label
            ><button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="remove('patristic', i)"
            >
                Убрать
            </button>
        </div>
        <button
            type="button"
            class="button button--outline"
            :disabled="disabled || model.patristic.length >= 40"
            @click="append('patristic', { source_id: '', locator: '', mode: 'quote' })"
        >
            Указать место цитирования
        </button>
        <h3>Приложения к главе</h3>
        <p class="muted">
            Файлы загружаются в существующую медиатеку. После публикации читателю будет доступна
            только явно выбранная версия файла. Замена: уберите старый файл и выберите новый.
        </p>
        <div v-for="(row, i) in model.attachments" :key="row.asset_id" class="context-box">
            <p>
                {{
                    media.find(x => x.id === row.asset_id)?.name ||
                    initialAttachments.find(x => x.asset_id === row.asset_id)?.name ||
                    'Сохранённое приложение'
                }}
            </p>
            <label
                >Описание<textarea
                    :id="'context-attachment-description-' + i"
                    :value="row.description"
                    maxlength="1000"
                    :disabled="disabled"
                    @input="update('attachments', i, { description: $event.target.value })"
                /></label
            ><button
                type="button"
                class="button button--outline"
                :disabled="disabled"
                @click="remove('attachments', i)"
            >
                Убрать из редакции
            </button>
        </div>
        <template v-if="canAttach"
            ><label>Поиск в медиатеке<input v-model="mediaQuery" maxlength="120" /></label
            ><button
                type="button"
                class="button button--outline"
                :disabled="loading || disabled"
                @click="loadMedia()"
            >
                Найти файл</button
            ><label for="context-attachment">Добавить приложение</label
            ><select
                id="context-attachment"
                value=""
                :disabled="disabled || model.attachments.length >= 24"
                @change="addAttachment($event.target)"
            >
                <option value="">Выберите файл</option>
                <option
                    v-for="row in media"
                    :key="row.id"
                    :value="row.id"
                    :disabled="model.attachments.some(x => x.asset_id === row.id)"
                >
                    {{ row.name }} ({{ Math.ceil(row.size_bytes / 1024) }} КиБ)
                </option></select
            ><button
                v-if="mediaCursor"
                type="button"
                class="button button--outline"
                :disabled="loading"
                @click="loadMedia(true)"
            >
                Ещё файлы
            </button></template
        >
        <p v-if="error" role="alert">{{ error }}</p>
    </details>
</template>
<script setup>
import { ref } from 'vue';
import PublicContentService from '@/API/PublicContentService';
import { changeScripture } from '@/domain/editor-reading-context.mjs';
const props = defineProps({
    model: Object,
    initialWorks: { type: Array, default: () => [] },
    initialAttachments: { type: Array, default: () => [] },
    sources: Array,
    disabled: Boolean,
    canManage: Boolean,
    canAttach: Boolean,
    request: Function
});
const emit = defineEmits(['change', 'session-expired']);
const workKinds = {
    film: 'Кино',
    series: 'Сериал',
    game: 'Компьютерная игра',
    literature: 'Литература',
    animation: 'Анимация',
    music: 'Музыка',
    other: 'Другое'
};
const empty = () => ({
    title: '',
    kind: 'film',
    year: null,
    genre: '',
    creators: '',
    characters: '',
    questions: ''
});
const works = ref([]),
    books = ref([]),
    media = ref([]),
    workCursor = ref(null),
    mediaCursor = ref(null),
    mediaQuery = ref(''),
    work = ref(empty()),
    editId = ref(''),
    loaded = ref(false),
    loading = ref(false),
    writing = ref(false),
    error = ref('');
function change(fields) {
    emit('change', { ...props.model, ...fields });
}
function update(kind, i, fields) {
    change({
        [kind]: props.model[kind].map((row, j) =>
            j === i
                ? kind === 'scripture'
                    ? changeScripture(row, fields)
                    : { ...row, ...fields }
                : row
        )
    });
}
function remove(kind, i) {
    change({ [kind]: props.model[kind].filter((_, j) => j !== i) });
}
function append(kind, row) {
    change({ [kind]: [...props.model[kind], row] });
}
function addWork(select) {
    if (
        select.value &&
        !props.model.work_ids.includes(select.value) &&
        props.model.work_ids.length < 12
    )
        append('work_ids', select.value);
    select.value = '';
}
function addAttachment(select) {
    if (select.value && !props.model.attachments.some(x => x.asset_id === select.value))
        append('attachments', { asset_id: select.value, description: '' });
    select.value = '';
}
async function callEditor(path, method, body) {
    const result = await props.request(path, method, body);
    if (result.status === 401) {
        emit('session-expired');
        throw new Error('Войдите в редакцию.');
    }
    if (![200, 201].includes(result.status)) throw new Error('Операция не подтверждена.');
    return result.body;
}
async function loadWorks(more = false) {
    loading.value = true;
    error.value = '';
    try {
        const data = await callEditor(
            '/api/editor/registry/works' +
                (more && workCursor.value ? '?before=' + encodeURIComponent(workCursor.value) : '')
        );
        works.value = [...(more ? works.value : []), ...data.items];
        workCursor.value = data.next_before;
        loaded.value = true;
    } catch (e) {
        error.value = e.message;
    } finally {
        loading.value = false;
    }
}
async function open(event) {
    if (event.target.open && !loaded.value) {
        await loadWorks();
        try {
            books.value = (await PublicContentService.getScriptureBooks()).data.items;
        } catch {
            error.value = 'Справочник библейских книг недоступен.';
        }
    }
}
function chooseWork(id) {
    editId.value = id;
    const row = works.value.find(x => x.id === id);
    work.value = row ? Object.fromEntries(Object.keys(empty()).map(k => [k, row[k]])) : empty();
}
async function saveWork() {
    writing.value = true;
    error.value = '';
    try {
        const row = works.value.find(x => x.id === editId.value);
        const result = await callEditor(
            '/api/editor/registry/works' + (row ? '/' + row.id : ''),
            row ? 'PUT' : 'POST',
            {
                ...work.value,
                year: work.value.year === '' ? null : work.value.year,
                ...(row ? { expected_version: row.version } : {})
            }
        );
        works.value = [...works.value.filter(x => x.id !== result.id), result];
        chooseWork(result.id);
    } catch (e) {
        error.value = e.message;
    } finally {
        writing.value = false;
    }
}
async function loadMedia(more = false) {
    loading.value = true;
    error.value = '';
    try {
        const data = await callEditor(
            '/api/editor/media?q=' +
                encodeURIComponent(mediaQuery.value) +
                (more && mediaCursor.value
                    ? '&before=' + encodeURIComponent(mediaCursor.value)
                    : '')
        );
        media.value = [
            ...(more ? media.value : []),
            ...data.items.filter(
                x =>
                    !x.is_public &&
                    ['application/pdf', 'image/png', 'image/jpeg', 'image/webp'].includes(
                        x.mime_type
                    )
            )
        ];
        mediaCursor.value = data.next_before;
    } catch (e) {
        error.value = e.message;
    } finally {
        loading.value = false;
    }
}
</script>
<style scoped>
.context-fields {
    min-width: 0;
}
.context-fields label {
    display: block;
    margin-block: 8px;
}
.context-box {
    border: 1px solid var(--color-border);
    border-radius: 8px;
    padding: 12px;
    margin-block: 10px;
    overflow-wrap: anywhere;
}
.context-numbers {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.context-numbers label {
    flex: 1;
    min-width: 80px;
}
select,
input:not([type='checkbox']),
textarea {
    width: 100%;
    min-width: 0;
    max-width: 100%;
    border: 1px solid var(--color-border);
    padding: 9px;
    border-radius: 8px;
    font: inherit;
    color: inherit;
    background: var(--color-surface-muted);
}
</style>
