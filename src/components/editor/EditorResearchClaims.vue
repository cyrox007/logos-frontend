<template>
    <section class="research-claims" aria-labelledby="research-claims-title">
        <h3 id="research-claims-title">Вопросы, гипотезы и действия</h3>
        <details :open="!!focusId" @toggle="opened">
            <summary>Рабочий план и проверки</summary>
            <p>Связываем исходную редакцию заметки; её текст и публикации не меняются.</p>
            <p v-if="error" role="alert">{{ error }}</p>
            <p v-if="notice" role="status">{{ notice }}</p>
            <div class="claim-actions">
                <label
                    >Состояние плана
                    <select
                        aria-label="Состояние плана"
                        v-model="filter"
                        :disabled="busy || !!pending"
                        @change="refresh"
                    >
                        <option value="">Все</option>
                        <option v-for="(label, key) in states" :key="key" :value="key">
                            {{ label }}
                        </option>
                    </select>
                </label>
                <button
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending"
                    @click="refresh"
                >
                    Обновить план
                </button>
                <button
                    v-if="editable"
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !!pending"
                    @click="newClaim"
                >
                    Добавить мысль из заметки
                </button>
            </div>
            <ul>
                <li v-for="item in items" :key="item.id">
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy || !!pending"
                        @click="edit(item)"
                    >
                        {{ item.title || kinds[item.kind] }} · {{ states[item.state] }}
                    </button>
                    <small
                        >{{ verifications[item.verification] }} · порядок {{ item.position
                        }}<span v-if="item.priority !== null">
                            · приоритет {{ item.priority }}</span
                        ></small
                    >
                </li>
            </ul>
            <button
                v-if="before"
                type="button"
                class="button button--outline"
                :disabled="busy || !!pending"
                @click="more"
            >
                Ещё мысли
            </button>
            <div v-if="draft" class="claim-form">
                <h4>{{ current ? 'Редактирование мысли' : 'Новая мысль' }}</h4>
                <fieldset :disabled="busy || !!pending || !editable || parentArchived">
                    <label v-if="!current"
                        >Исходная собственная заметка
                        <select
                            aria-label="Исходная собственная заметка"
                            v-model="noteId"
                            @change="chooseNote"
                        >
                            <option value="">Не выбрана</option>
                            <option v-for="note in notes" :key="note.id" :value="note.id">
                                {{ note.title || 'Без названия' }}
                            </option>
                        </select>
                    </label>
                    <button
                        v-if="!current && notesBefore"
                        type="button"
                        class="button button--outline"
                        @click="loadNotes(true)"
                    >
                        Ещё заметки
                    </button>
                    <label v-if="!current && noteId"
                        >Редакция исходной заметки
                        <input
                            aria-label="Редакция исходной заметки"
                            v-model.number="noteVersion"
                            type="number"
                            min="1"
                            :max="noteLimit"
                            @input="origin = null"
                        />
                    </label>
                    <p v-if="current">
                        Исходная редакция заметки: {{ current.note_version }} (не меняется).
                    </p>
                    <label
                        >Вид мысли
                        <select aria-label="Вид мысли" v-model="draft.kind">
                            <option v-for="(label, key) in kinds" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select>
                    </label>
                    <label
                        >Краткое название (необязательно)<input
                            v-model="draft.title"
                            maxlength="255"
                    /></label>
                    <label
                        >Состояние мысли
                        <select aria-label="Состояние мысли" v-model="draft.state">
                            <option v-for="(label, key) in states" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select>
                    </label>
                    <label
                        >Проверка мысли
                        <select aria-label="Проверка мысли" v-model="draft.verification">
                            <option v-for="(label, key) in verifications" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select>
                    </label>
                    <label
                        >Ручной приоритет (0–100, необязательно)<input
                            v-model.number="draft.priority"
                            type="number"
                            min="0"
                            max="100"
                    /></label>
                    <label
                        >Порядок в плане<input
                            v-model.number="draft.position"
                            type="number"
                            min="0"
                            max="10000"
                    /></label>
                    <label>Срок (необязательно)<input v-model="draft.due_on" type="date" /></label>
                    <label
                        >Результат / ход проверки<textarea
                            v-model="draft.outcome"
                            maxlength="16384"
                            rows="4"
                        />
                    </label>
                    <h5>Связанные свидетельства (точная редакция)</h5>
                    <p>
                        Для отметки «Проверено» нужен комментарий и подтверждённое вручную
                        поддерживающее свидетельство.
                    </p>
                    <ul>
                        <li v-for="ref in draft.evidence" :key="ref.use_id">
                            {{ evidenceLabel(ref) }} · версия {{ ref.use_version }} ·
                            {{ purposes[ref.purpose] }}
                            <button
                                type="button"
                                class="button button--outline"
                                @click="removeRef(ref.use_id)"
                            >
                                Убрать свидетельство
                            </button>
                        </li>
                    </ul>
                    <label
                        >Выбрать свидетельство
                        <select aria-label="Выбрать свидетельство" v-model="selectedUse">
                            <option value="">Не выбрано</option>
                            <option v-for="use in options" :key="use.id" :value="use.id">
                                {{ describeUse(use) }} · v{{ use.version }} ·
                                {{ verifications[use.verification] }}
                            </option>
                        </select>
                    </label>
                    <button
                        v-if="usesBefore"
                        type="button"
                        class="button button--outline"
                        @click="loadUses(true)"
                    >
                        Ещё свидетельства
                    </button>
                    <label
                        >Роль свидетельства
                        <select aria-label="Роль свидетельства" v-model="purpose">
                            <option v-for="(label, key) in purposes" :key="key" :value="key">
                                {{ label }}
                            </option>
                        </select>
                    </label>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="!selectedUse || draft.evidence.length >= 20"
                        @click="addRef"
                    >
                        Закрепить редакцию
                    </button>
                    <div class="claim-actions">
                        <button
                            type="button"
                            class="button button--primary"
                            :disabled="!canSave"
                            @click="save"
                        >
                            Сохранить мысль
                        </button>
                        <button type="button" class="button button--outline" @click="close">
                            Закрыть мысль
                        </button>
                    </div>
                </fieldset>
                <button
                    v-if="noteId && noteVersion"
                    type="button"
                    class="button button--outline"
                    :disabled="busy || !!pending"
                    @click="readOrigin"
                >
                    Показать исходную запись
                </button>
                <div v-if="origin" class="claim-origin">
                    <strong
                        >{{ origin.title || 'Исходная заметка без названия' }} · версия
                        {{ origin.version }}</strong
                    >
                    <pre>{{ origin.content }}</pre>
                </div>
                <button
                    v-if="pending"
                    type="button"
                    class="button button--primary"
                    :disabled="busy || !editable"
                    @click="submit"
                >
                    Проверить и повторить запрос мысли
                </button>
                <div v-if="parentArchived" role="alert">
                    Исследование переведено в архив. Ввод сохранён. Из архива нельзя сохранять
                    мысли.
                    <label
                        >Ваш несохранённый ввод<textarea
                            readonly
                            :value="JSON.stringify(values(draft), null, 2)"
                            rows="5"
                        />
                    </label>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="checkParent"
                    >
                        Проверить состояние исследования
                    </button>
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="close"
                    >
                        Закрыть мысль без сохранения
                    </button>
                </div>
                <div v-if="conflict && !parentArchived" role="alert">
                    Версия изменилась. Ввод сохранён. Откройте актуальные поля и явно подтвердите
                    новую основу.
                    <button
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="loadConflict"
                    >
                        Показать актуальную редакцию
                    </button>
                    <div v-if="serverConflict">
                        <p>
                            Серверная версия {{ serverConflict.version }}:
                            {{ serverConflict.title || kinds[serverConflict.kind] }} ·
                            {{ states[serverConflict.state] }} ·
                            {{ verifications[serverConflict.verification] }}
                        </p>
                        <p>
                            Порядок {{ serverConflict.position }} · приоритет
                            {{ serverConflict.priority ?? 'не указан' }} · срок
                            {{ serverConflict.due_on || 'не указан' }}
                        </p>
                        <ul>
                            <li v-for="ref in serverConflict.evidence" :key="ref.use_id">
                                {{ evidenceLabel(ref) }} · v{{ ref.use_version }} ·
                                {{ purposes[ref.purpose] }}
                            </li>
                        </ul>
                        <pre>{{ serverConflict.outcome }}</pre>
                        <button type="button" class="button button--outline" @click="rebase">
                            Сохранить мой ввод на новой основе
                        </button>
                    </div>
                </div>
                <details
                    v-if="current"
                    :key="current.id + ':' + current.version"
                    @toggle="historyToggle"
                >
                    <summary>История мысли</summary>
                    <button
                        v-for="entry in historyRows"
                        :key="entry.version"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="readHistory(entry.version)"
                    >
                        Редакция {{ entry.version }}
                    </button>
                    <button
                        v-if="historyBefore"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="loadHistory(true)"
                    >
                        Ещё редакции
                    </button>
                    <div v-if="snapshot" class="claim-origin">
                        <strong
                            >Редакция {{ snapshot.version }} · {{ states[snapshot.state] }} ·
                            {{ verifications[snapshot.verification] }}</strong
                        >
                        <p>{{ snapshot.title }}</p>
                        <pre>{{ snapshot.outcome }}</pre>
                        <p>
                            Исходная заметка v{{ snapshot.note_version }} · свидетельств
                            {{ snapshot.evidence.length }}
                        </p>
                        <ul>
                            <li v-for="ref in snapshot.evidence" :key="ref.use_id">
                                {{ evidenceLabel(ref) }} · версия {{ ref.use_version }} ·
                                {{ purposes[ref.purpose] }}
                            </li>
                        </ul>
                    </div>
                </details>
            </div>
        </details>
    </section>
</template>
<script setup>
import { computed, ref, watch, onBeforeUnmount, onMounted } from 'vue';
const props = defineProps({
    actor: { type: String, required: true },
    researchId: { type: String, required: true },
    focusId: { type: String, default: '' },
    editable: Boolean
});
const emit = defineEmits(['dirty', 'working', 'session-expired']);
const kinds = {
    question: 'Вопрос',
    hypothesis: 'Гипотеза',
    thesis: 'Тезис',
    argument: 'Аргумент',
    counterargument: 'Контраргумент',
    check: 'Проверка',
    action: 'Действие'
};
const states = {
    open: 'Открыто',
    in_progress: 'В работе',
    deferred: 'Отложено',
    completed: 'Завершено',
    archived: 'Архив'
};
const verifications = {
    unknown: 'Не проверено',
    pending: 'На проверке',
    partial: 'Частично проверено',
    verified: 'Проверено',
    disputed: 'Спорно',
    rejected: 'Отклонено'
};
const purposes = { supports: 'Поддерживает', contradicts: 'Противоречит', context: 'Контекст' };
const base = '/api/editor/researches/' + props.researchId + '/claims',
    useBase = '/api/editor/researches/' + props.researchId + '/sources',
    noteBase = '/api/editor/notes';
const items = ref([]),
    before = ref(null),
    filter = ref(''),
    busy = ref(false),
    error = ref(''),
    notice = ref(''),
    pending = ref(null),
    draft = ref(null),
    current = ref(null),
    creationUid = ref(null),
    noteId = ref(''),
    noteVersion = ref(null),
    noteLimit = ref(null),
    origin = ref(null),
    notes = ref([]),
    notesBefore = ref(null),
    uses = ref([]),
    usesBefore = ref(null),
    selectedUse = ref(''),
    purpose = ref('supports'),
    historyRows = ref([]),
    historyBefore = ref(null),
    snapshot = ref(null),
    conflict = ref(false),
    parentArchived = ref(false),
    pinnedUses = ref({}),
    serverConflict = ref(null);
const blank = () => ({
    kind: 'question',
    title: '',
    state: 'open',
    verification: 'unknown',
    priority: null,
    position: 0,
    outcome: '',
    due_on: '',
    evidence: []
});
const fields = row => ({
    ...Object.fromEntries(Object.keys(blank()).map(k => [k, row[k]])),
    due_on: row.due_on || '',
    evidence: row.evidence.map(r => ({ ...r }))
});
const uid = v => typeof v === 'string' && /^[0-9a-f-]{36}$/.test(v);
const version = v => Number.isInteger(v) && v > 0;
const validRef = r => r && uid(r.use_id) && version(r.use_version) && purposes[r.purpose];
const valid = row =>
    row &&
    uid(row.id) &&
    row.research_id === props.researchId &&
    uid(row.note_id) &&
    version(row.note_version) &&
    version(row.version) &&
    kinds[row.kind] &&
    states[row.state] &&
    verifications[row.verification] &&
    typeof row.title === 'string' &&
    typeof row.outcome === 'string' &&
    (row.priority === null ||
        (Number.isInteger(row.priority) && row.priority >= 0 && row.priority <= 100)) &&
    Number.isInteger(row.position) &&
    row.position >= 0 &&
    row.position <= 10000 &&
    (row.due_on === null || typeof row.due_on === 'string') &&
    Array.isArray(row.evidence) &&
    row.evidence.length <= 20 &&
    row.evidence.every(validRef) &&
    new Set(row.evidence.map(r => r.use_id)).size === row.evidence.length;
const stable = v =>
    Array.isArray(v)
        ? v.map(stable)
        : v && typeof v === 'object'
        ? Object.fromEntries(
              Object.keys(v)
                  .sort()
                  .map(k => [k, stable(v[k])])
          )
        : v;
const equal = (a, b) => JSON.stringify(stable(a)) === JSON.stringify(stable(b));
function values(d) {
    return {
        ...d,
        title: d.title.trim(),
        outcome: d.outcome.trim(),
        due_on: d.due_on || null,
        priority: d.priority === '' ? null : d.priority,
        evidence: [...d.evidence].sort((a, b) => a.use_id.localeCompare(b.use_id))
    };
}
const dirty = computed(
    () =>
        !!pending.value ||
        (!!draft.value &&
            (!current.value || !equal(values(draft.value), values(fields(current.value)))))
);
const working = computed(() => busy.value || !!pending.value);
const canSave = computed(
    () =>
        !!draft.value &&
        !conflict.value &&
        !parentArchived.value &&
        (!!current.value ||
            (!!origin.value &&
                origin.value.id === noteId.value &&
                origin.value.version === noteVersion.value)) &&
        dirty.value
);
const options = computed(() =>
    uses.value.filter(u => !draft.value?.evidence.some(r => r.use_id === u.id))
);
watch(dirty, v => emit('dirty', v), { flush: 'sync' });
watch(working, v => emit('working', v), { flush: 'sync' });
let alive = true,
    loaded = false;
const controller = new AbortController();
async function call(path, method = 'GET', body) {
    const response = await fetch(path, {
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
    const data = await response.json().catch(() => null);
    if (!alive) throw Error();
    if (response.status === 401 || data?.code === 'research_actor_mismatch') {
        items.value = [];
        emit('session-expired');
        throw Error();
    }
    if (!response.ok) {
        const e = Error();
        e.status = response.status;
        throw e;
    }
    const me = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const user = await me.json().catch(() => null);
    if (!alive) throw Error();
    if (me.status === 401 || (me.ok && user?.uid !== props.actor)) {
        items.value = [];
        emit('session-expired');
        throw Error();
    }
    if (!me.ok || !user?.permissions?.includes('read')) throw Error();
    return data;
}
async function work(fn) {
    if (!alive || busy.value) return;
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
async function page(path, more, target, cursor, validator) {
    const qp = new URLSearchParams();
    if (path === base && filter.value) qp.set('state', filter.value);
    if (path === noteBase) qp.set('status', 'active');
    if (more && cursor.value) qp.set('before', cursor.value);
    const data = await call(path + (qp.size ? '?' + qp : ''));
    if (
        !Array.isArray(data?.items) ||
        !data.items.every(validator) ||
        (data.before !== null && typeof data.before !== 'string')
    )
        throw Error();
    target.value = more
        ? [...target.value, ...data.items.filter(x => !target.value.some(y => y.id === x.id))]
        : data.items;
    cursor.value = data.before;
}
function refresh() {
    return work(async () => {
        await page(base, false, items, before, valid);
        loaded = true;
    });
}
function more() {
    return work(() => page(base, true, items, before, valid));
}
function opened(e) {
    if (e.target.open && !loaded) void refresh();
}
const noteOk = n => n && uid(n.id) && typeof n.title === 'string' && version(n.version);
const useOk = u =>
    u &&
    uid(u.id) &&
    u.research_id === props.researchId &&
    version(u.version) &&
    typeof u.source_snapshot?.description === 'string' &&
    u.locator &&
    typeof u.locator.type === 'string' &&
    ['quote', 'paraphrase', 'observation'].includes(u.mode) &&
    !!verifications[u.verification];
function loadNotes(more = false) {
    return work(() => page(noteBase, more, notes, notesBefore, noteOk));
}
function loadUses(more = false) {
    return work(() => page(useBase, more, uses, usesBefore, useOk));
}
function reset() {
    current.value = null;
    draft.value = null;
    origin.value = null;
    noteId.value = '';
    noteVersion.value = null;
    selectedUse.value = '';
    purpose.value = 'supports';
    historyRows.value = [];
    historyBefore.value = null;
    snapshot.value = null;
    conflict.value = false;
    parentArchived.value = false;
    pinnedUses.value = {};
    serverConflict.value = null;
}
function leave() {
    return !pending.value && (!dirty.value || window.confirm('Отменить несохранённые поля мысли?'));
}
function close() {
    if (leave()) reset();
}
function newClaim() {
    if (!props.editable || !leave()) return;
    reset();
    creationUid.value = crypto.randomUUID();
    draft.value = blank();
    void work(async () => {
        await page(noteBase, false, notes, notesBefore, noteOk);
        await page(useBase, false, uses, usesBefore, useOk);
    });
}
function edit(item) {
    if (!leave()) return;
    reset();
    current.value = item;
    draft.value = fields(item);
    noteId.value = item.note_id;
    noteVersion.value = item.note_version;
    void work(async () => {
        await page(useBase, false, uses, usesBefore, useOk);
        await loadPinned(item.evidence);
    });
}
function chooseNote() {
    const result = notes.value.find(n => n.id === noteId.value);
    noteVersion.value = result?.version || null;
    noteLimit.value = result?.version || null;
    origin.value = null;
}
function readOrigin() {
    return work(async () => {
        const id = noteId.value,
            v = noteVersion.value;
        const result = await call(noteBase + '/' + id + '/history/' + v);
        if (
            !noteOk(result) ||
            result.id !== id ||
            result.version !== v ||
            typeof result.content !== 'string' ||
            noteId.value !== id ||
            noteVersion.value !== v
        )
            throw Error();
        origin.value = result;
    });
}
const locatorNames = {
    scripture: 'Писание',
    page: 'Страница',
    episode: 'Эпизод',
    manga: 'Манга',
    game: 'Игра',
    web: 'Веб',
    other: 'Другое'
};
const locatorFields = {
    book: 'книга',
    chapter: 'глава',
    verse_start: 'стих с',
    verse_end: 'стих по',
    translation: 'перевод',
    volume: 'том',
    page: 'страница',
    paragraph: 'параграф',
    section: 'раздел',
    season: 'сезон',
    episode: 'серия',
    timecode: 'время',
    quest: 'квест',
    dialogue: 'диалог',
    string_id: 'ID строки',
    localization: 'локализация',
    branch: 'ветка',
    language: 'язык',
    edition: 'редакция',
    url: 'URL',
    accessed_on: 'дата доступа',
    detail: 'локатор'
};
const useModes = { quote: 'Цитата', paraphrase: 'Пересказ', observation: 'Наблюдение' };
function describeUse(use) {
    const { type, ...fields } = use.locator;
    const locator = Object.entries(fields)
        .map(([key, value]) => (locatorFields[key] || key) + ': ' + value)
        .join(', ');
    return [
        use.source_snapshot.description,
        useModes[use.mode],
        locatorNames[type] || type,
        locator
    ]
        .filter(Boolean)
        .join(' · ');
}
const refKey = ref => ref.use_id + ':' + ref.use_version;
async function loadPinned(refs) {
    for (const ref of refs) {
        const key = refKey(ref);
        if (pinnedUses.value[key]) continue;
        const row = await call(useBase + '/' + ref.use_id + '/history/' + ref.use_version);
        if (!useOk(row) || row.id !== ref.use_id || row.version !== ref.use_version) throw Error();
        pinnedUses.value = { ...pinnedUses.value, [key]: row };
    }
}
function evidenceLabel(ref) {
    const exact =
        pinnedUses.value[refKey(ref)] ||
        uses.value.find(u => u.id === ref.use_id && u.version === ref.use_version);
    return exact ? describeUse(exact) : 'Ранее закреплённое свидетельство (локатор не загружен)';
}
function removeRef(id) {
    draft.value.evidence = draft.value.evidence.filter(r => r.use_id !== id);
}
function addRef() {
    const e = options.value.find(u => u.id === selectedUse.value);
    if (!e || draft.value.evidence.length >= 20) return;
    const ref = { use_id: e.id, use_version: e.version, purpose: purpose.value };
    pinnedUses.value = { ...pinnedUses.value, [refKey(ref)]: e };
    draft.value.evidence.push(ref);
    selectedUse.value = '';
}
function save() {
    if (!props.editable || !canSave.value || busy.value || pending.value) return;
    const d = values(draft.value);
    const old = current.value;
    pending.value = {
        id: old?.id || creationUid.value,
        method: old ? 'PUT' : 'POST',
        path: old ? base + '/' + old.id : base,
        body: {
            ...d,
            ...(old
                ? { expected_version: old.version }
                : {
                      uid: creationUid.value,
                      note_id: noteId.value,
                      note_version: noteVersion.value
                  })
        },
        fields: d,
        expected: old?.version,
        noteId: noteId.value,
        noteVersion: noteVersion.value
    };
    void submit();
}
function matches(row, a) {
    return (
        valid(row) &&
        row.id === a.id &&
        row.note_id === a.noteId &&
        row.note_version === a.noteVersion &&
        row.version === (a.expected ? a.expected + 1 : 1) &&
        equal(values(fields(row)), a.fields)
    );
}
function submit() {
    return work(async () => {
        const a = pending.value;
        if (!a || !props.editable) return;
        let row;
        try {
            row = await call(a.path, a.method, a.body);
        } catch (e) {
            if (e.status === 409) {
                if (a.expected) {
                    try {
                        row = await call(a.path + '/history/' + (a.expected + 1));
                    } catch (historyError) {
                        if (historyError.status !== 404) throw historyError;
                    }
                    if (matches(row, a)) {
                        // Exact historical commit proves the lost acknowledgement.
                    } else if (await detectArchived()) {
                        pending.value = null;
                        return;
                    } else if (valid(row) && row.id === a.id && row.version === a.expected + 1) {
                        pending.value = null;
                        conflict.value = true;
                        throw Error();
                    } else throw Error();
                } else {
                    if (await detectArchived()) {
                        pending.value = null;
                        return;
                    }
                    pending.value = null;
                    throw e;
                }
            } else if ([403, 404, 422].includes(e.status)) {
                pending.value = null;
                throw e;
            } else throw e;
        }
        if (!matches(row, a)) throw Error();
        const late = !equal(values(draft.value), a.fields);
        current.value = row;
        if (!late) draft.value = fields(row);
        items.value = [row, ...items.value.filter(i => i.id !== row.id)].sort(
            (x, y) => x.position - y.position || x.id.localeCompare(y.id)
        );
        pending.value = null;
        historyRows.value = [];
        historyBefore.value = null;
        snapshot.value = null;
        await loadPinned(row.evidence);
        notice.value = 'Мысль сохранена.';
    });
}
async function detectArchived() {
    const parent = await call('/api/editor/researches/' + props.researchId);
    if (!parent || parent.id !== props.researchId || typeof parent.status !== 'string')
        throw Error();
    parentArchived.value = parent.status === 'archived';
    return parentArchived.value;
}
function checkParent() {
    return work(async () => {
        if (await detectArchived()) return;
        // Remain locked until the current claim was revalidated after recovery.
        parentArchived.value = true;
        if (current.value) {
            const row = await call(base + '/' + current.value.id);
            if (!valid(row) || row.id !== current.value.id || row.version < current.value.version)
                throw Error();
            if (row.version > current.value.version) {
                serverConflict.value = row;
                conflict.value = true;
                await loadPinned(row.evidence);
            }
        }
        parentArchived.value = false;
        notice.value = 'Исследование снова доступно. Проверьте ввод перед сохранением.';
    });
}
function loadConflict() {
    return work(async () => {
        const row = await call(base + '/' + current.value.id);
        if (!valid(row) || row.id !== current.value.id || row.version <= current.value.version)
            throw Error();
        serverConflict.value = row;
        await loadPinned(row.evidence);
    });
}
function rebase() {
    if (
        !serverConflict.value ||
        !window.confirm(
            'Оставить мой ввод и использовать показанную новую серверную версию как основу?'
        )
    )
        return;
    current.value = serverConflict.value;
    serverConflict.value = null;
    conflict.value = false;
}
function historyToggle(e) {
    if (e.target.open && !historyRows.value.length) void loadHistory();
}
function loadHistory(more = false) {
    return work(async () => {
        const row = await call(
            base +
                '/' +
                current.value.id +
                '/history' +
                (more && historyBefore.value
                    ? '?before=' + encodeURIComponent(historyBefore.value)
                    : '')
        );
        if (
            !Array.isArray(row?.items) ||
            !row.items.every(i => version(i.version) && typeof i.created_at === 'string') ||
            (row.before !== null && typeof row.before !== 'string')
        )
            throw Error();
        historyRows.value = more ? [...historyRows.value, ...row.items] : row.items;
        historyBefore.value = row.before;
    });
}
function readHistory(v) {
    return work(async () => {
        const row = await call(base + '/' + current.value.id + '/history/' + v);
        if (!valid(row) || row.id !== current.value.id || row.version !== v) throw Error();
        await loadPinned(row.evidence);
        snapshot.value = row;
    });
}
onMounted(() => {
    if (uid(props.focusId)) {
        loaded = true;
        void (async () => {
            let row = null;
            await work(async () => {
                await page(base, false, items, before, valid);
                const value = await call(base + '/' + props.focusId);
                if (!valid(value) || value.id !== props.focusId) throw Error();
                row = value;
                if (!items.value.some(item => item.id === row.id))
                    items.value = [row, ...items.value];
            });
            if (alive && row) edit(row);
        })();
    }
});
onBeforeUnmount(() => {
    alive = false;
    controller.abort();
    emit('dirty', false);
    emit('working', false);
});
</script>
<style scoped>
.research-claims {
    margin-top: 20px;
    padding-top: 12px;
    border-top: 1px solid var(--editor-border, #d2d1cb);
    min-width: 0;
    overflow-wrap: anywhere;
}
.claim-form fieldset,
.research-claims label {
    display: grid;
    gap: 6px;
    min-width: 0;
    margin-block: 8px;
}
.research-claims :is(input, textarea, select) {
    max-width: 100%;
    min-width: 0;
}
.claim-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 8px;
}
.claim-origin {
    border: 1px solid #b5c3b9;
    background: white;
    padding: 8px;
    max-width: 100%;
    min-width: 0;
}
.claim-origin pre,
.research-claims pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    max-height: 16rem;
    overflow: auto;
}
.research-claims ul {
    padding-inline-start: 18px;
}
.research-claims li {
    margin-block: 8px;
}
.research-claims small {
    display: block;
}
</style>
