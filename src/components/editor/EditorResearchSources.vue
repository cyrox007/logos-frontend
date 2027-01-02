<template>
    <section class="research-sources" aria-labelledby="research-sources-title">
        <h3 id="research-sources-title">Источники и проверка свидетельств</h3>
        <p>
            Личные сведения не попадают в библиографию статьи. Общие источники можно использовать
            без изменения справочника.
        </p>
        <p v-if="error" role="alert">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <div v-if="parentArchived" role="alert">
            <p>Исследование переведено в архив. Ваш ввод свидетельства сохранён.</p>
            <button
                type="button"
                class="button button--outline"
                :disabled="busy"
                @click="checkParent"
            >
                Проверить состояние исследования
            </button>
            <button
                v-if="useDraft"
                type="button"
                class="button button--outline"
                :disabled="busy"
                @click="cancelUse"
            >
                Отменить несохранённое свидетельство
            </button>
        </div>
        <div v-if="conflict" role="alert">
            <p>Запись изменена. Актуальная версия {{ conflict.row.version }}. Ваш ввод сохранён.</p>
            <button
                type="button"
                class="button button--outline"
                :disabled="busy || !editable"
                @click="resolveConflict(false)"
            >
                Продолжить с моим вводом
            </button>
            <button
                type="button"
                class="button button--outline"
                :disabled="busy || !editable"
                @click="resolveConflict(true)"
            >
                Загрузить актуальные поля
            </button>
        </div>
        <details :open="!researchId || !!focusId" @toggle="openPanel">
            <summary>{{ researchId ? 'Источники исследования' : 'Каталог источников' }}</summary>
            <button
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="refresh"
            >
                Обновить источники
            </button>
            <ul v-if="researchId">
                <li v-for="use in uses" :key="use.id">
                    {{ use.source_snapshot.description }} · версия {{ use.source_version }} ·
                    {{ verifications[use.verification] }}
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy || !!pending"
                        @click="editUse(use)"
                    >
                        Открыть свидетельство
                    </button>
                </li>
            </ul>
            <button
                v-if="researchId && useBefore"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="moreUses"
            >
                Ещё свидетельства
            </button>
            <label>
                Выбрать источник
                <select
                    v-model="selected"
                    :disabled="busy || !!pending || !!sourceDraft || !!useDraft"
                    @change="openSource"
                >
                    <option value="">Не выбран</option>
                    <option v-for="source in sources" :key="source.id" :value="source.id">
                        {{ source.description }} ·
                        {{ source.scope === 'shared' ? 'общий' : 'личный' }}
                    </option>
                </select>
            </label>
            <button
                v-if="sourceBefore"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="moreSources"
            >
                Ещё источники
            </button>
            <button
                v-if="editable && canCreate && !sourceDraft && !useDraft"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="newSource"
            >
                Создать личный источник
            </button>
            <div v-if="sourceDraft" class="source-form">
                <h4>
                    {{
                        currentSource ? 'Редактирование личного источника' : 'Новый личный источник'
                    }}
                </h4>
                <fieldset :disabled="busy || !!pending || !editable">
                    <label v-for="(label, key) in sourceFields" :key="key"
                        >{{ label }}
                        <textarea
                            v-model="sourceDraft[key]"
                            :maxlength="sourceLimits[key]"
                            :rows="['provenance', 'access_note'].includes(key) ? 3 : 1"
                        />
                    </label>
                    <label
                        >Вид источника
                        <select aria-label="Вид источника" v-model="sourceDraft.kind">
                            <option v-for="(label, key) in kinds" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select></label
                    >
                    <label
                        >Права и доступ
                        <select aria-label="Права и доступ" v-model="sourceDraft.rights">
                            <option v-for="(label, key) in rights" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select></label
                    >
                    <button
                        type="button"
                        class="button button--primary"
                        :disabled="!!conflict || !sourceDraft.description.trim()"
                        @click="saveSource"
                    >
                        Сохранить источник
                    </button>
                    <button type="button" class="button button--outline" @click="cancelSource">
                        Отмена
                    </button>
                </fieldset>
            </div>
            <div v-if="currentSource && !sourceDraft">
                <h4>{{ currentSource.description }} · версия {{ currentSource.version }}</h4>
                <p v-if="currentSource.scope === 'research_private'">
                    Личный · {{ kinds[currentSource.kind] }} · {{ rights[currentSource.rights] }}
                </p>
                <p v-if="currentSource.provenance">{{ currentSource.provenance }}</p>
                <p v-if="currentSource.url">{{ currentSource.url }}</p>
                <p v-if="currentSource.archive_reference">{{ currentSource.archive_reference }}</p>
                <p v-if="currentSource.access_note">{{ currentSource.access_note }}</p>
                <button
                    v-if="editable && !useDraft && currentSource.scope === 'research_private'"
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending"
                    @click="startEditSource"
                >
                    Редактировать источник
                </button>
                <button
                    v-if="researchId && editable && !useDraft && !parentArchived"
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !!pending"
                    @click="newUse"
                >
                    Добавить свидетельство
                </button>
                <ResearchPrivateAttachments
                    v-if="currentSource.scope === 'research_private'"
                    :key="currentSource.id"
                    :actor="actor"
                    kind="source"
                    :uid="currentSource.id"
                    :editable="editable && !busy"
                    @dirty="fileDirty = $event"
                    @working="fileWorking = $event"
                    @session-expired="$emit('session-expired')"
                />
            </div>
            <div v-if="useDraft" class="source-form">
                <h4>Свидетельство: {{ useSource?.description }}</h4>
                <fieldset :disabled="busy || !!pending || !editable || parentArchived">
                    <label
                        >Тип локатора
                        <select
                            aria-label="Тип локатора"
                            v-model="useDraft.locator.type"
                            @change="resetLocator"
                        >
                            <option v-for="(fields, key) in locatorFields" :key="key" :value="key">
                                {{ locatorLabels[key] }}
                            </option>
                        </select></label
                    >
                    <label v-for="field in locatorFields[useDraft.locator.type]" :key="field">
                        {{ fieldLabels[field] || field }}
                        <input
                            v-if="
                                numericFields.includes(field) && useDraft.locator.type !== 'manga'
                            "
                            v-model.number="useDraft.locator[field]"
                            type="number"
                            min="1"
                            max="10000"
                        />
                        <input
                            v-else
                            v-model="useDraft.locator[field]"
                            :type="field === 'accessed_on' ? 'date' : 'text'"
                            maxlength="500"
                        />
                    </label>
                    <label
                        >Способ использования
                        <select aria-label="Способ использования" v-model="useDraft.mode">
                            <option value="quote">Цитата</option>
                            <option value="paraphrase">Пересказ</option>
                            <option value="observation">Наблюдение</option>
                        </select></label
                    >
                    <label
                        >Проверка
                        <select aria-label="Проверка" v-model="useDraft.verification">
                            <option v-for="(label, key) in verifications" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select></label
                    >
                    <label
                        >Комментарий к проверке<textarea
                            v-model="useDraft.verification_note"
                            maxlength="8192"
                            rows="3"
                        />
                    </label>
                    <label
                        >Связанная собственная заметка (необязательно)
                        <select
                            aria-label="Связанная собственная заметка (необязательно)"
                            v-model="useDraft.note_id"
                        >
                            <option value="">Не выбрана</option>
                            <option
                                v-if="
                                    useDraft.note_id &&
                                    !noteOptions.some(n => n.id === useDraft.note_id)
                                "
                                :value="useDraft.note_id"
                            >
                                Ранее связанная заметка
                            </option>
                            <option v-for="note in noteOptions" :key="note.id" :value="note.id">
                                {{ note.title || 'Без названия' }}
                            </option>
                        </select>
                    </label>
                    <button
                        v-if="noteBefore"
                        type="button"
                        class="button button--outline"
                        @click="loadNoteOptions(true)"
                    >
                        Ещё заметки
                    </button>
                    <button
                        type="button"
                        class="button button--primary"
                        :disabled="!!conflict"
                        @click="saveUse"
                    >
                        Сохранить свидетельство
                    </button>
                    <button type="button" class="button button--outline" @click="cancelUse">
                        Отмена
                    </button>
                </fieldset>
            </div>
            <button
                v-if="pending"
                type="button"
                class="button button--primary"
                :disabled="busy || !editable"
                @click="submit"
            >
                Проверить и повторить запрос
            </button>
        </details>
        <ResearchPrivateAttachments
            v-if="researchId"
            :actor="actor"
            kind="research"
            :uid="researchId"
            :editable="editable && !parentArchived"
            @dirty="researchFileDirty = $event"
            @working="researchFileWorking = $event"
            @session-expired="$emit('session-expired')"
        />
    </section>
</template>
<script setup>
import { ref, computed, watch, onBeforeUnmount, onMounted } from 'vue';
import { useRoute, onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router';
import ResearchPrivateAttachments from './ResearchPrivateAttachments.vue';
const props = defineProps({
    actor: { type: String, required: true },
    researchId: { type: String, default: null },
    focusId: { type: String, default: '' },
    editable: Boolean,
    canCreate: Boolean
});
const emit = defineEmits(['dirty', 'working', 'session-expired']);
const sourceFields = {
    description: 'Название / описание',
    url: 'Ссылка',
    archive_reference: 'Архивный шифр',
    work_title: 'Название труда',
    edition: 'Издание',
    provenance: 'Происхождение',
    access_note: 'Условия доступа'
};
const sourceLimits = {
    description: 1000,
    url: 2048,
    archive_reference: 1000,
    work_title: 500,
    edition: 1000,
    provenance: 8192,
    access_note: 8192
};
const kinds = {
    scripture: 'Писание',
    patristic: 'Святые отцы',
    church_document: 'Церковный документ',
    scholarship: 'Исследование',
    literature: 'Литература',
    film: 'Фильм',
    series: 'Сериал',
    anime: 'Аниме',
    manga: 'Манга',
    game: 'Игра',
    localization: 'Локализация',
    web: 'Веб',
    author_material: 'Авторский материал',
    other: 'Другое'
};
const rights = {
    unknown: 'Не установлены',
    private: 'Личное хранение',
    permission: 'Разрешение',
    public_domain: 'Общественное достояние',
    licensed: 'Лицензия'
};
const verifications = {
    unknown: 'Не проверено',
    pending: 'На проверке',
    verified: 'Проверено',
    disputed: 'Спорно',
    rejected: 'Отклонено'
};
const locatorLabels = {
    scripture: 'Книга / глава / стих',
    page: 'Том / страница',
    episode: 'Сезон / серия / время',
    manga: 'Глава манги',
    game: 'Игра / диалог / строка',
    web: 'URL / дата',
    other: 'Другое'
};
const locatorFields = {
    scripture: ['book', 'chapter', 'verse_start', 'verse_end', 'translation'],
    page: ['volume', 'page', 'paragraph', 'section'],
    episode: ['season', 'episode', 'timecode'],
    manga: ['chapter', 'page'],
    game: ['quest', 'dialogue', 'string_id', 'localization', 'branch', 'language', 'edition'],
    web: ['url', 'accessed_on'],
    other: ['detail']
};
const fieldLabels = {
    book: 'Книга',
    chapter: 'Глава',
    verse_start: 'Первый стих',
    verse_end: 'Последний стих',
    translation: 'Перевод',
    volume: 'Том',
    page: 'Страница',
    paragraph: 'Параграф',
    section: 'Раздел',
    season: 'Сезон',
    episode: 'Серия',
    timecode: 'Таймкод',
    quest: 'Квест',
    dialogue: 'Диалог',
    string_id: 'ID строки',
    localization: 'Локализация',
    branch: 'Ветка',
    language: 'Язык',
    edition: 'Редакция',
    url: 'URL',
    accessed_on: 'Дата обращения',
    detail: 'Локатор'
};
const numericFields = ['chapter', 'verse_start', 'verse_end', 'season', 'episode'];
const base = '/api/editor/research-sources',
    useBase = '/api/editor/researches/' + props.researchId + '/sources';
const busy = ref(false),
    pending = ref(null),
    conflict = ref(null),
    parentArchived = ref(false),
    error = ref(''),
    notice = ref(''),
    sources = ref([]),
    uses = ref([]),
    sourceBefore = ref(null),
    noteOptions = ref([]),
    noteBefore = ref(null),
    useBefore = ref(null),
    selected = ref(''),
    currentSource = ref(null),
    sourceDraft = ref(null),
    sourceUid = ref(null),
    useDraft = ref(null),
    currentUse = ref(null),
    useSource = ref(null),
    useUid = ref(null),
    fileDirty = ref(false),
    fileWorking = ref(false),
    researchFileDirty = ref(false),
    researchFileWorking = ref(false);
const dirty = computed(
    () =>
        !!sourceDraft.value ||
        !!useDraft.value ||
        !!pending.value ||
        fileDirty.value ||
        researchFileDirty.value
);
const working = computed(
    () => busy.value || fileWorking.value || researchFileWorking.value || !!pending.value
);
watch(dirty, v => emit('dirty', v), { flush: 'sync' });
watch(working, v => emit('working', v), { flush: 'sync' });
let alive = true,
    loaded = false;
const controller = new AbortController();
const uid = v => typeof v === 'string' && /^[0-9a-f-]{36}$/.test(v);
const version = v => Number.isInteger(v) && v > 0;
const sourceOk = s =>
    s &&
    uid(s.id) &&
    version(s.version) &&
    ['shared', 'research_private'].includes(s.scope) &&
    typeof s.description === 'string' &&
    Object.keys(sourceFields).every(
        k => typeof s[k] === 'string' || (s.scope === 'shared' && s[k] === null)
    );
const useOk = u =>
    u &&
    uid(u.id) &&
    u.research_id === props.researchId &&
    uid(u.source_id) &&
    version(u.source_version) &&
    version(u.version) &&
    sourceOk(u.source_snapshot) &&
    u.source_snapshot.id === u.source_id &&
    u.source_snapshot.version === u.source_version &&
    u.locator &&
    locatorFields[u.locator.type] &&
    verifications[u.verification] &&
    ['quote', 'paraphrase', 'observation'].includes(u.mode) &&
    typeof u.verification_note === 'string' &&
    (u.note_id === null || uid(u.note_id));
function blankSource() {
    return {
        ...Object.fromEntries(Object.keys(sourceFields).map(k => [k, ''])),
        kind: 'other',
        rights: 'unknown'
    };
}
function sourceValues(s) {
    return Object.fromEntries(
        [...Object.keys(sourceFields), 'kind', 'rights'].map(k => [k, s[k] ?? ''])
    );
}
function scalarUse(u) {
    return {
        locator: { ...u.locator },
        mode: u.mode,
        verification: u.verification,
        verification_note: u.verification_note,
        note_id: u.note_id ?? ''
    };
}
function stable(value) {
    if (value && typeof value === 'object' && !Array.isArray(value))
        return Object.fromEntries(
            Object.keys(value)
                .sort()
                .map(k => [k, stable(value[k])])
        );
    return value;
}
const equal = (a, b) => JSON.stringify(stable(a)) === JSON.stringify(stable(b));
async function call(path, method = 'GET', body) {
    const res = await fetch(path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal,
        headers: {
            'X-Logos-Research-Actor': props.actor,
            ...(body ? { 'Content-Type': 'application/json' } : {})
        },
        body: body ? JSON.stringify(body) : undefined
    });
    const data = await res.json().catch(() => null);
    if (!alive) throw Error();
    if (res.status === 401 || data?.code === 'research_actor_mismatch') {
        sources.value = [];
        uses.value = [];
        emit('session-expired');
        throw Error();
    }
    if (!res.ok) {
        const e = Error();
        e.status = res.status;
        throw e;
    }
    const me = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const actor = await me.json().catch(() => null);
    if (!alive) throw Error();
    if (me.status === 401 || (me.ok && actor?.uid !== props.actor)) {
        sources.value = [];
        uses.value = [];
        emit('session-expired');
        throw Error();
    }
    if (!me.ok || !actor?.permissions?.includes('read')) throw Error();
    return data;
}
async function work(fn) {
    if (!alive || busy.value || fileWorking.value || researchFileWorking.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch {
        if (alive)
            error.value = 'Нет подтверждения операции. Проверьте поля и доступ; ввод сохранён.';
    } finally {
        if (alive) busy.value = false;
    }
}
async function page(path, more, target, before, validator) {
    const data = await call(
        path + (more && before.value ? '?before=' + encodeURIComponent(before.value) : '')
    );
    if (
        !Array.isArray(data?.items) ||
        !data.items.every(validator) ||
        (data.before !== null && !uid(data.before))
    )
        throw Error();
    target.value = more
        ? [...target.value, ...data.items.filter(x => !target.value.some(y => y.id === x.id))]
        : data.items;
    before.value = data.before;
}
const sourceListOk = s =>
    s &&
    uid(s.id) &&
    version(s.version) &&
    typeof s.description === 'string' &&
    ['shared', 'research_private'].includes(s.scope);
function refresh() {
    return work(async () => {
        await page(base, false, sources, sourceBefore, sourceListOk);
        if (props.researchId) await page(useBase, false, uses, useBefore, useOk);
        loaded = true;
    });
}
function moreSources() {
    return work(() => page(base, true, sources, sourceBefore, sourceListOk));
}
function moreUses() {
    return work(() => page(useBase, true, uses, useBefore, useOk));
}
function openPanel(e) {
    if (e.target.open && !loaded) void refresh();
}
function openSource() {
    if (fileDirty.value) {
        selected.value = currentSource.value?.id || '';
        return;
    }
    currentSource.value = null;
    if (!selected.value) return;
    return work(async () => {
        const id = selected.value;
        const data = await call(base + '/' + id);
        if (!sourceOk(data) || data.id !== id || selected.value !== id) throw Error();
        currentSource.value = data;
    });
}
function newSource() {
    if (fileDirty.value) return;
    selected.value = '';
    currentSource.value = null;
    sourceUid.value = crypto.randomUUID();
    sourceDraft.value = blankSource();
}
function startEditSource() {
    sourceDraft.value = sourceValues(currentSource.value);
}
function cancelSource() {
    if (conflict.value) return resolveConflict(true);
    if (window.confirm('Отменить несохранённые поля источника?')) sourceDraft.value = null;
}
function sourceFormFields() {
    return Object.fromEntries(Object.entries(sourceDraft.value).map(([k, v]) => [k, v.trim()]));
}
function saveSource() {
    if (!sourceDraft.value || !props.editable || busy.value || pending.value || conflict.value)
        return;
    const fields = sourceFormFields();
    const old = currentSource.value;
    pending.value = {
        type: 'source',
        id: old?.id || sourceUid.value,
        path: old ? base + '/' + old.id : base,
        method: old ? 'PUT' : 'POST',
        body: {
            ...fields,
            ...(old ? { expected_version: old.version } : { uid: sourceUid.value })
        },
        fields,
        version: old?.version,
        noChange: !!old && equal(sourceValues(old), fields)
    };
    void submit();
}
function loadNoteOptions(more = false) {
    return work(async () => {
        const result = await call(
            '/api/editor/notes?status=active' +
                (more && noteBefore.value ? '&before=' + encodeURIComponent(noteBefore.value) : '')
        );
        if (
            !Array.isArray(result?.items) ||
            !result.items.every(n => uid(n.id) && typeof n.title === 'string') ||
            (result.before !== null && typeof result.before !== 'string')
        )
            throw Error();
        noteOptions.value = more
            ? [
                  ...noteOptions.value,
                  ...result.items.filter(n => !noteOptions.value.some(x => x.id === n.id))
              ]
            : result.items;
        noteBefore.value = result.before;
    });
}
function newUse() {
    useSource.value = currentSource.value;
    currentUse.value = null;
    useUid.value = crypto.randomUUID();
    useDraft.value = {
        locator: { type: 'other' },
        mode: 'observation',
        verification: 'unknown',
        verification_note: '',
        note_id: ''
    };
    void loadNoteOptions();
}
function editUse(u) {
    if (dirty.value || fileWorking.value) return;
    currentUse.value = u;
    useSource.value = u.source_snapshot;
    useDraft.value = scalarUse(u);
    void loadNoteOptions();
}
function resetLocator() {
    useDraft.value.locator = { type: useDraft.value.locator.type };
}
function cancelUse() {
    if (conflict.value) return resolveConflict(true);
    if (window.confirm('Отменить несохранённые поля свидетельства?')) useDraft.value = null;
}
function useFormFields() {
    const u = useDraft.value;
    return {
        locator: Object.fromEntries(
            Object.entries(u.locator)
                .filter(([, v]) => v !== '' && v !== null && v !== undefined)
                .map(([k, v]) => [k, typeof v === 'string' ? v.trim() : v])
        ),
        mode: u.mode,
        verification: u.verification,
        verification_note: u.verification_note.trim(),
        note_id: u.note_id.trim() || null
    };
}
function saveUse() {
    if (
        !useDraft.value ||
        !props.editable ||
        busy.value ||
        pending.value ||
        conflict.value ||
        parentArchived.value
    )
        return;
    const fields = useFormFields();
    const old = currentUse.value;
    pending.value = {
        type: 'use',
        id: old?.id || useUid.value,
        path: old ? useBase + '/' + old.id : useBase,
        method: old ? 'PUT' : 'POST',
        body: {
            ...fields,
            ...(old
                ? { expected_version: old.version }
                : {
                      uid: useUid.value,
                      source_id: useSource.value.id,
                      source_version: useSource.value.version
                  })
        },
        fields,
        version: old?.version,
        noChange: !!old && equal({ ...scalarUse(old), note_id: old.note_id }, fields),
        sourceId: useSource.value.id,
        sourceVersion: useSource.value.version
    };
    void submit();
}
function validConflictRow(row, attempt) {
    return attempt.type === 'source'
        ? sourceOk(row) && row.scope === 'research_private' && row.id === attempt.id
        : useOk(row) &&
              row.id === attempt.id &&
              row.source_id === attempt.sourceId &&
              row.source_version === attempt.sourceVersion;
}
async function currentConflictRow(attempt) {
    if (attempt.type === 'source') return call(attempt.path);
    // The existing use API exposes current rows through the bounded list, not GET by ID.
    let before = null;
    const visited = new Set();
    for (let pageIndex = 0; pageIndex < 101; pageIndex++) {
        const data = await call(useBase + (before ? '?before=' + encodeURIComponent(before) : ''));
        if (!Array.isArray(data?.items) || !data.items.every(useOk)) throw Error();
        const found = data.items.find(row => row.id === attempt.id);
        if (found) return found;
        if (!uid(data.before) || visited.has(data.before)) throw Error();
        before = data.before;
        visited.add(before);
    }
    throw Error();
}
async function detectArchived() {
    const parent = await call('/api/editor/researches/' + props.researchId);
    if (!parent || parent.id !== props.researchId || typeof parent.status !== 'string')
        throw Error();
    if (parent.status === 'archived') parentArchived.value = true;
    return parent.status === 'archived';
}
function checkParent() {
    return work(async () => {
        if (await detectArchived()) return;
        if (currentUse.value && useDraft.value) {
            const old = currentUse.value;
            const attempt = {
                type: 'use',
                id: old.id,
                sourceId: old.source_id,
                sourceVersion: old.source_version
            };
            const row = await currentConflictRow(attempt);
            if (!validConflictRow(row, attempt) || row.version < old.version) throw Error();
            if (row.version > old.version) conflict.value = { type: 'use', row };
        }
        parentArchived.value = false;
        notice.value = 'Исследование снова доступно. Проверьте ввод перед сохранением.';
    });
}
function resolveConflict(reload) {
    const value = conflict.value;
    if (!value || busy.value || !props.editable || (value.type === 'use' && parentArchived.value))
        return;
    if (reload && !window.confirm('Заменить ваш несохранённый ввод актуальными полями?')) return;
    const { type, row } = value;
    if (type === 'source') {
        currentSource.value = row;
        if (reload) sourceDraft.value = sourceValues(row);
    } else {
        currentUse.value = row;
        useSource.value = row.source_snapshot;
        if (reload) useDraft.value = scalarUse(row);
    }
    conflict.value = null;
    notice.value = reload
        ? 'Актуальные поля загружены.'
        : 'Ввод сохранён. Проверьте поля и сохраните явно.';
}
function matches(row, attempt) {
    if (attempt.type === 'source')
        return (
            sourceOk(row) &&
            row.scope === 'research_private' &&
            row.id === attempt.id &&
            (attempt.version
                ? row.version === (attempt.noChange ? attempt.version : attempt.version + 1)
                : row.version === 1) &&
            equal(sourceValues(row), attempt.fields)
        );
    return (
        useOk(row) &&
        row.id === attempt.id &&
        row.source_id === attempt.sourceId &&
        row.source_version === attempt.sourceVersion &&
        (attempt.version
            ? row.version === (attempt.noChange ? attempt.version : attempt.version + 1)
            : row.version === 1) &&
        equal({ ...scalarUse(row), note_id: row.note_id }, attempt.fields)
    );
}
function submit() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt || !props.editable) return;
        let row;
        try {
            row = await call(attempt.path, attempt.method, attempt.body);
        } catch (e) {
            if (e.status === 409 && attempt.type === 'use') {
                // An archived research rejects both new and revised witnesses before any write.
                // First look for an exact historical commit (including lost successful ACK).
                try {
                    const historyPath = attempt.version ? attempt.path : useBase + '/' + attempt.id;
                    row = await call(
                        historyPath + '/history/' + (attempt.version ? attempt.version + 1 : 1)
                    );
                } catch (historyError) {
                    if (historyError.status !== 404) throw historyError;
                }
                if (matches(row, attempt)) {
                    // Exact receipt proves the operation already committed.
                } else if (await detectArchived()) {
                    pending.value = null;
                    return;
                } else if (
                    attempt.version &&
                    validConflictRow(row, attempt) &&
                    row.version === attempt.version + 1
                ) {
                    const current = await currentConflictRow(attempt);
                    if (!validConflictRow(current, attempt) || current.version < row.version)
                        throw Error();
                    conflict.value = { type: 'use', row: current };
                    pending.value = null;
                    return;
                } else if (attempt.version && !row) {
                    // The parent could have been restored between the confirmed 409 and
                    // the status read. The exact unchanged current revision is sufficient
                    // to release the rejected request, never to claim it succeeded.
                    const current = await currentConflictRow(attempt);
                    if (!validConflictRow(current, attempt) || current.version !== attempt.version)
                        throw Error();
                    pending.value = null;
                    throw e;
                } else if (!attempt.version) {
                    pending.value = null;
                    throw e;
                } else throw Error();
            } else if (e.status === 409 && attempt.version) {
                row = await call(attempt.path + '/history/' + (attempt.version + 1));
                if (!validConflictRow(row, attempt) || row.version !== attempt.version + 1)
                    throw Error();
                if (!matches(row, attempt)) {
                    const current = await currentConflictRow(attempt);
                    if (!validConflictRow(current, attempt) || current.version < row.version)
                        throw Error();
                    conflict.value = { type: attempt.type, row: current };
                    pending.value = null;
                    return;
                }
            } else if (
                [403, 404, 422].includes(e.status) ||
                (e.status === 409 && !attempt.version)
            ) {
                pending.value = null;
                throw e;
            } else throw e;
        }
        if (!matches(row, attempt)) throw Error();
        if (attempt.type === 'source') {
            currentSource.value = row;
            selected.value = row.id;
            if (sourceDraft.value && equal(sourceFormFields(), attempt.fields))
                sourceDraft.value = null;
            pending.value = null;
            await page(base, false, sources, sourceBefore, sourceListOk);
        } else {
            uses.value = [row, ...uses.value.filter(x => x.id !== row.id)];
            if (useDraft.value && equal(useFormFields(), attempt.fields)) {
                useDraft.value = null;
                currentUse.value = null;
            } else currentUse.value = row;
        }
        pending.value = null;
        notice.value = 'Сохранено.';
    });
}
function leaveGlobal() {
    return (
        !!props.researchId ||
        (!working.value &&
            (!dirty.value || window.confirm('Отменить несохранённые данные источника?')))
    );
}
onBeforeRouteLeave(leaveGlobal);
onBeforeRouteUpdate(leaveGlobal);
function unload(e) {
    if (!props.researchId && (dirty.value || working.value)) {
        e.preventDefault();
        e.returnValue = '';
    }
}
const route = useRoute();
onMounted(() => {
    if (props.researchId && uid(props.focusId)) {
        loaded = true;
        // Bounded existing witness list; never trust a search result as authority.
        void (async () => {
            let found = null;
            await work(async () => {
                await page(base, false, sources, sourceBefore, sourceListOk);
                let before = null;
                const visited = new Set();
                for (let i = 0; i < 101; i++) {
                    const data = await call(
                        useBase + (before ? '?before=' + encodeURIComponent(before) : '')
                    );
                    if (
                        !Array.isArray(data?.items) ||
                        !data.items.every(useOk) ||
                        (data.before !== null && !uid(data.before))
                    )
                        throw Error();
                    if (i === 0) {
                        uses.value = data.items;
                        useBefore.value = data.before;
                    }
                    found = data.items.find(row => row.id === props.focusId);
                    if (found) {
                        if (!uses.value.some(item => item.id === found.id))
                            uses.value = [found, ...uses.value];
                        return;
                    }
                    if (!uid(data.before) || visited.has(data.before)) throw Error();
                    before = data.before;
                    visited.add(before);
                }
                throw Error();
            });
            if (alive && found) editUse(found);
        })();
    }
    if (!props.researchId) {
        window.addEventListener('beforeunload', unload);
        if (uid(route.query.source)) {
            loaded = true;
            const id = route.query.source;
            void work(async () => {
                await page(base, false, sources, sourceBefore, sourceListOk);
                const row = await call(base + '/' + id);
                if (!sourceOk(row) || row.id !== id || row.scope !== 'research_private')
                    throw Error();
                if (!sources.value.some(source => source.id === id))
                    sources.value = [row, ...sources.value];
                selected.value = id;
                currentSource.value = row;
            });
        } else if (!loaded) void refresh();
    }
});
onBeforeUnmount(() => {
    window.removeEventListener('beforeunload', unload);
    alive = false;
    controller.abort();
    emit('dirty', false);
    emit('working', false);
});
</script>
<style scoped>
.research-sources {
    margin-top: 20px;
    padding-top: 12px;
    border-top: 1px solid var(--editor-border, #d2d1cb);
    overflow-wrap: anywhere;
    min-width: 0;
}
.source-form fieldset,
.research-sources label {
    display: grid;
    gap: 6px;
    min-width: 0;
    margin-block: 8px;
}
.research-sources :is(input, textarea, select) {
    max-width: 100%;
    min-width: 0;
}
.research-sources li {
    margin-block: 8px;
}
.research-sources .button {
    margin: 4px 4px 4px 0;
}
</style>
