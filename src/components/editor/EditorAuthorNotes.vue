<template>
    <section class="author-notes" aria-label="Личные заметки">
        <p>Личные записи не появляются на сайте. Исходная версия сохраняется отдельно.</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <p v-if="error" role="alert" class="author-notes__error">{{ error }}</p>
        <template v-if="!form">
            <EditorPrivateNoteImport
                :actor="actor"
                :role="role"
                :permissions="permissions"
                @dirty="importDirty = $event"
                @working="importWorking = $event"
                @session-expired="$emit('session-expired')"
                @open-note="open"
            />
            <div class="author-notes__actions">
                <button
                    v-if="canCreate"
                    class="button button--primary"
                    :disabled="busy || importDirty || importWorking"
                    @click="start('text')"
                >
                    Быстрая заметка
                </button>
                <button
                    v-if="canCreate"
                    class="button button--outline"
                    :disabled="busy || importDirty || importWorking"
                    @click="start('html')"
                >
                    Заметка с форматированием
                </button>
                <button
                    class="button button--outline"
                    :disabled="busy || importWorking"
                    @click="list()"
                >
                    Обновить
                </button>
            </div>
            <label
                >Показать
                <select
                    v-model="filter"
                    aria-label="Показать заметки"
                    :disabled="busy"
                    @change="list()"
                >
                    <option v-for="(label, key) in states" :key="key" :value="key">
                        {{ label }}
                    </option>
                </select></label
            >
            <p v-if="busy" role="status">Загрузка…</p>
            <p v-else-if="!rows.length">Заметок пока нет.</p>
            <ul class="author-notes__list">
                <li v-for="row in rows" :key="row.id">
                    <button
                        class="author-notes__item"
                        :disabled="busy || importDirty || importWorking"
                        @click="open(row.id)"
                    >
                        <strong>{{ row.title || 'Без названия' }}</strong
                        ><span
                            >{{ provenance[row.provenance_kind] || 'Происхождение не указано' }} ·
                            v{{ row.version }} ·
                            {{ new Date(row.updated_at).toLocaleString('ru-RU') }}</span
                        >
                    </button>
                </li>
            </ul>
            <button
                v-if="before"
                class="button button--outline"
                :disabled="busy"
                @click="list(true)"
            >
                Ещё
            </button>
        </template>
        <template v-else>
            <div class="author-notes__actions">
                <button class="button button--outline" :disabled="busy || !!pending" @click="close">
                    К списку</button
                ><span v-if="current">Версия {{ current.version }}</span
                ><span v-if="dirty">{{
                    busy ? 'Сохраняем…' : 'Есть несохранённые изменения'
                }}</span>
            </div>
            <label
                >Название (необязательно)<input
                    v-model="titleModel"
                    maxlength="255"
                    :disabled="formLocked"
            /></label>
            <label v-if="form.content_format === 'text'"
                >Текст заметки<textarea
                    ref="textInput"
                    v-model="contentModel"
                    rows="9"
                    :disabled="formLocked"
                />
            </label>
            <VisualArticleEditor
                v-else
                :key="current?.id || creationUid"
                v-model="contentModel"
                :readonly="formLocked"
                :allow-images="false"
                :invalid-source="sourceInvalid"
                @source-invalid="setSourceInvalid"
            />
            <p v-if="sourceInvalid" role="alert">
                Исправьте HTML. Изображения и небезопасная разметка в заметках пока не
                поддерживаются.
            </p>
            <details>
                <summary>Происхождение записи</summary>
                <label
                    >Тип происхождения
                    <select
                        v-model="provenanceKindModel"
                        aria-label="Тип происхождения"
                        :disabled="formLocked"
                    >
                        <option :value="null">Не указано</option>
                        <option v-for="(label, key) in provenance" :key="key" :value="key">
                            {{ label }}
                        </option>
                    </select></label
                >
                <label
                    >Источник и обстоятельства (необязательно)<textarea
                        v-model="provenanceDetailModel"
                        maxlength="8000"
                        rows="3"
                        :disabled="formLocked"
                    />
                </label>
                <label
                    >Дата и время наблюдения (необязательно)<input
                        v-model="observedAtModel"
                        type="datetime-local"
                        step="1"
                        :disabled="formLocked"
                /></label>
            </details>
            <div class="author-notes__actions">
                <button
                    v-if="editable && !pending"
                    class="button button--primary"
                    :disabled="busy || !dirty || sourceInvalid || !validContent"
                    @click="save"
                >
                    {{ current ? 'Сохранить сейчас' : 'Сохранить исходную запись' }}
                </button>
                <button
                    v-if="pending"
                    class="button button--primary"
                    :disabled="busy"
                    @click="submit"
                >
                    Проверить и повторить запрос
                </button>
                <button
                    v-if="
                        current &&
                        canWrite &&
                        !dirty &&
                        !pending &&
                        !attachmentDirty &&
                        !attachmentWorking &&
                        current.status === 'active'
                    "
                    class="button button--outline"
                    :disabled="busy"
                    @click="transition('archive')"
                >
                    В архив
                </button>
                <button
                    v-if="
                        current &&
                        canWrite &&
                        !dirty &&
                        !pending &&
                        !attachmentDirty &&
                        !attachmentWorking &&
                        current.status !== 'trashed'
                    "
                    class="button button--outline"
                    :disabled="busy"
                    @click="transition('trash')"
                >
                    В корзину
                </button>
                <button
                    v-if="
                        current &&
                        canWrite &&
                        !dirty &&
                        !pending &&
                        !attachmentDirty &&
                        !attachmentWorking &&
                        current.status !== 'active'
                    "
                    class="button button--outline"
                    :disabled="busy"
                    @click="transition('restore')"
                >
                    Восстановить
                </button>
                <button
                    v-if="current && !pending"
                    class="button button--outline"
                    :disabled="busy"
                    @click="reload"
                >
                    Обновить с сервера
                </button>
            </div>
            <ResearchPrivateAttachments
                v-if="current"
                :key="'files:' + current.id"
                :actor="actor"
                kind="note"
                :uid="current.id"
                :editable="editable && !formLocked"
                @dirty="attachmentDirty = $event"
                @working="attachmentWorking = $event"
                @session-expired="$emit('session-expired')"
            />
            <details v-if="current" :key="current.id + ':' + current.version" @toggle="historyOpen">
                <summary>Исходная запись и история</summary>
                <ul class="author-notes__list">
                    <li v-for="entry in revisions" :key="entry.version">
                        <button
                            class="author-notes__item"
                            :disabled="busy"
                            @click="viewRevision(entry.version)"
                        >
                            Версия {{ entry.version }} · {{ operations[entry.operation] }}
                        </button>
                    </li>
                </ul>
                <button
                    v-if="historyBefore"
                    class="button button--outline"
                    :disabled="busy"
                    @click="history(true)"
                >
                    Ещё версии
                </button>
                <div v-if="snapshot" class="author-notes__snapshot">
                    <h3>{{ snapshot.title || 'Без названия' }} · v{{ snapshot.version }}</h3>
                    <p>{{ provenance[snapshot.provenance_kind] || 'Происхождение не указано' }}</p>
                    <p>{{ snapshot.provenance_detail }}</p>
                    <p v-if="snapshot.observed_at">
                        Наблюдение: {{ new Date(snapshot.observed_at).toLocaleString('ru-RU') }}
                    </p>
                    <div v-if="snapshot.content_format === 'html'" ref="snapshotBody" />
                    <pre v-else>{{ snapshot.content }}</pre>
                </div>
            </details>
        </template>
    </section>
</template>
<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue';
import ResearchPrivateAttachments from './ResearchPrivateAttachments.vue';
import EditorPrivateNoteImport from './EditorPrivateNoteImport.vue';
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute } from 'vue-router';
import VisualArticleEditor from '@/components/article/VisualArticleEditor.vue';
import { prepareEditorHtml } from '@/domain/editor-html.mjs';
import {
    canonicalUUID,
    snapshotVersion,
    snapshotTime,
    validNoteSnapshot,
    noteMutationMatches,
    sameNoteFields
} from '@/domain/editor-private-snapshot.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true }
});
const emit = defineEmits(['session-expired', 'dirty']);
const base = '/api/editor/notes';
const route = useRoute();
const states = { active: 'Входящие', archived: 'Архив', trashed: 'Корзина' };
const provenance = {
    author: 'Авторская мысль',
    dictation: 'Диктовка',
    quotation: 'Цитата',
    paraphrase: 'Пересказ',
    editor_suggestion: 'Редакторское предложение',
    ai_suggestion: 'Предложение ИИ',
    unknown: 'Неизвестно'
};
const operations = {
    create: 'Исходная запись',
    revise: 'Редактирование',
    archive: 'Архивирование',
    trash: 'В корзину',
    restore: 'Восстановление'
};
const blank = format => ({
    title: '',
    content: '',
    content_format: format,
    provenance_kind: null,
    provenance_detail: '',
    observed_at: ''
});
function localTime(raw) {
    if (!raw) return '';
    const time = new Date(raw);
    return new Date(time.getTime() - time.getTimezoneOffset() * 60000).toISOString().slice(0, 19);
}
const form = ref(null),
    current = ref(null),
    rows = ref([]),
    before = ref(null),
    filter = ref(
        ['active', 'archived', 'trashed'].includes(route.query.note_status)
            ? route.query.note_status
            : 'active'
    ),
    pending = ref(null),
    busy = ref(false),
    error = ref(''),
    notice = ref(''),
    sourceInvalid = ref(false),
    revisions = ref([]),
    historyBefore = ref(null),
    snapshot = ref(null),
    textInput = ref(null),
    autosaveBlocked = ref(false);
const snapshotBody = ref(null);
watch(
    [snapshot, snapshotBody],
    () => {
        if (snapshotBody.value && snapshot.value?.content_format === 'html') {
            const { fragment } = prepareEditorHtml(snapshot.value.content, { allowImages: false });
            snapshotBody.value.replaceChildren(fragment);
        }
    },
    { flush: 'post' }
);
const canWrite = computed(() => props.permissions.includes('write')),
    canCreate = computed(() => canWrite.value && props.permissions.includes('create'));
const editable = computed(() =>
    current.value ? canWrite.value && current.value.status === 'active' : canCreate.value
);
const initialPending = computed(() => !!pending.value && !current.value);
const reloadLock = ref(false);
// Lifecycle operations and authoritative reloads replace the working form.
// Unlike ordinary CAS autosave they must not accept later typing while in flight.
const formLocked = computed(
    () =>
        !editable.value ||
        initialPending.value ||
        reloadLock.value ||
        (!!pending.value &&
            pending.value.method === 'PUT' &&
            pending.value.body.operation !== 'revise')
);
function guardedField(key) {
    return computed({
        get: () => form.value?.[key],
        set: value => {
            if (form.value && !formLocked.value) form.value[key] = value;
        }
    });
}
const titleModel = guardedField('title'),
    contentModel = guardedField('content'),
    provenanceKindModel = guardedField('provenance_kind'),
    provenanceDetailModel = guardedField('provenance_detail'),
    observedAtModel = guardedField('observed_at');
function setSourceInvalid(value) {
    if (!formLocked.value) sourceInvalid.value = value;
}

const validContent = computed(
    () =>
        !!form.value?.content.trim() &&
        new TextEncoder().encode(form.value.content).length <= 131072
);
const fields = row => ({
    ...Object.fromEntries(Object.keys(blank('text')).map(k => [k, row[k]])),
    observed_at: localTime(row.observed_at)
});
const dirty = computed(
    () =>
        !!form.value &&
        (sourceInvalid.value ||
            JSON.stringify(form.value) !==
                JSON.stringify(
                    current.value ? fields(current.value) : blank(form.value.content_format)
                ))
);
const importDirty = ref(false),
    importWorking = ref(false);
const attachmentDirty = ref(false),
    attachmentWorking = ref(false);
const routeBusy = computed(
    () =>
        importDirty.value ||
        importWorking.value ||
        attachmentDirty.value ||
        attachmentWorking.value ||
        dirty.value ||
        !!pending.value ||
        (busy.value && !!form.value)
);
watch(routeBusy, v => emit('dirty', v), { flush: 'sync' });
let creationUid = null,
    alive = true,
    generation = 0,
    timer = null;
const controller = new AbortController();
function clearTimer() {
    window.clearTimeout(timer);
    timer = null;
}
function schedule() {
    clearTimer();
    if (
        alive &&
        current.value &&
        editable.value &&
        dirty.value &&
        !sourceInvalid.value &&
        validContent.value &&
        !pending.value &&
        !busy.value &&
        !autosaveBlocked.value
    )
        timer = window.setTimeout(save, 1800);
}
watch([form, busy, pending, sourceInvalid, autosaveBlocked], schedule, { deep: true });
class Denied extends Error {
    constructor(status, code) {
        super(String(status));
        this.status = status;
        this.code = code;
    }
}
async function call(path, method = 'GET', body) {
    const actor = props.actor,
        own = generation;
    const response = await fetch(base + path, {
        method,
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal,
        headers: {
            'X-Logos-Research-Actor': actor,
            ...(body ? { 'Content-Type': 'application/json' } : {})
        },
        body: body ? JSON.stringify(body) : undefined
    });
    const data = await response.json().catch(() => null);
    if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
    if (!response.ok) throw new Denied(response.status, data?.code);
    if (data === null) throw new Error('invalid response');
    return data;
}
async function verifyActor() {
    const actor = props.actor,
        own = generation;
    const response = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const data = await response.json().catch(() => null);
    if (!alive || own !== generation || actor !== props.actor) throw new Error('stale');
    if (!response.ok) throw new Denied(response.status);
    if (!data || !Array.isArray(data.permissions) || typeof data.uid !== 'string')
        throw new Error('invalid actor response');
    if (
        data.uid !== actor ||
        JSON.stringify([...data.permissions].sort()) !==
            JSON.stringify([...props.permissions].sort())
    )
        throw new Denied(409, 'research_actor_mismatch');
}
function fail(f) {
    if (f.status === 401 || f.code === 'research_actor_mismatch') {
        clearTimer();
        form.value = null;
        current.value = null;
        pending.value = null;
        rows.value = [];
        resetHistory();
        emit('session-expired');
        return;
    }
    autosaveBlocked.value = true;
    error.value =
        {
            403: 'Недостаточно полномочий.',
            404: 'Заметка не найдена.',
            409: 'Версия изменилась. Ваши правки пока остаются в форме. Проверьте данные на сервере.',
            422: 'Проверьте текст, формат и поля происхождения.'
        }[f.status] || 'Нет подтверждения сервера. Повторите тот же запрос.';
}
async function work(fn) {
    if (!alive || busy.value) return;
    const own = generation;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch (f) {
        if (alive && own === generation) fail(f);
    } finally {
        if (alive && own === generation) busy.value = false;
    }
}
function resetHistory() {
    revisions.value = [];
    snapshot.value = null;
    historyBefore.value = null;
}
function list(more = false) {
    return work(async () => {
        const q = new URLSearchParams({ status: filter.value });
        if (more && before.value) q.set('before', before.value);
        const data = await call('?' + q);
        if (
            !Array.isArray(data?.items) ||
            !(data.before === null || typeof data.before === 'string') ||
            !data.items.every(
                r =>
                    canonicalUUID(r.id) &&
                    typeof r.title === 'string' &&
                    snapshotVersion(r.version) &&
                    snapshotTime(r.updated_at) &&
                    Object.prototype.hasOwnProperty.call(states, r.status) &&
                    (r.provenance_kind === null ||
                        Object.prototype.hasOwnProperty.call(provenance, r.provenance_kind))
            )
        )
            throw new Error('invalid list');
        rows.value = more
            ? [...rows.value, ...data.items.filter(r => !rows.value.some(x => x.id === r.id))]
            : data.items;
        before.value = data.before;
    });
}
function start(format) {
    creationUid = crypto.randomUUID();
    current.value = null;
    form.value = blank(format);
    sourceInvalid.value = false;
    autosaveBlocked.value = false;
    resetHistory();
    nextTick(() => textInput.value?.focus());
}
function apply(row, preserve = false) {
    if (!validNoteSnapshot(row)) throw new Error('invalid note snapshot');
    const draft = preserve ? form.value : fields(row);
    current.value = row;
    form.value = draft;
    pending.value = null;
    autosaveBlocked.value = false;
    if (!preserve) sourceInvalid.value = false;
    resetHistory();
}
function open(id) {
    return work(async () => {
        reloadLock.value = true;
        clearTimer();
        const submitted = JSON.stringify(form.value);
        const wasInvalid = sourceInvalid.value;
        try {
            const row = await call('/' + id);
            if (
                !validNoteSnapshot(row, id) ||
                (current.value?.id === id && row.version < current.value.version)
            )
                throw new Error('invalid snapshot');
            await verifyActor();
            if (submitted !== JSON.stringify(form.value) || wasInvalid !== sourceInvalid.value)
                throw new Error('local edits during reload');
            apply(row);
        } finally {
            reloadLock.value = false;
        }
    });
}
function confirmLeave() {
    return (
        !pending.value &&
        !attachmentWorking.value &&
        !importWorking.value &&
        (!(dirty.value || attachmentDirty.value || importDirty.value) ||
            window.confirm(
                importDirty.value
                    ? 'Отменить подготовленный импорт? При неподтверждённом результате повторите тот же источник и редакцию.'
                    : 'Отменить несохранённые изменения заметки?'
            ))
    );
}
function close() {
    if (!confirmLeave()) return;
    clearTimer();
    form.value = null;
    current.value = null;
    resetHistory();
    void list();
}
function reload() {
    if (!current.value || !confirmLeave()) return;
    clearTimer();
    void open(current.value.id);
}
function payload() {
    return {
        ...form.value,
        observed_at: form.value.observed_at ? new Date(form.value.observed_at).toISOString() : null
    };
}
function save() {
    clearTimer();
    if (
        !editable.value ||
        !dirty.value ||
        sourceInvalid.value ||
        !validContent.value ||
        busy.value ||
        pending.value
    )
        return;
    const values = payload();
    const sent = { ...form.value };
    if (current.value)
        pending.value = {
            path: '/' + current.value.id,
            method: 'PUT',
            body: { operation: 'revise', expected_version: current.value.version, fields: values },
            sent
        };
    else pending.value = { path: '', method: 'POST', body: { uid: creationUid, ...values }, sent };
    void submit();
}
function transition(operation) {
    clearTimer();
    if (
        !current.value ||
        dirty.value ||
        attachmentDirty.value ||
        attachmentWorking.value ||
        pending.value ||
        busy.value ||
        !canWrite.value
    )
        return;
    pending.value = {
        path: '/' + current.value.id,
        method: 'PUT',
        body: { operation, expected_version: current.value.version },
        sent: { ...form.value }
    };
    void submit();
}
function submit() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt) return;
        const changedDuring = () =>
            JSON.stringify(form.value) !== JSON.stringify(attempt.sent) || sourceInvalid.value;
        const confirm = async row => {
            if (attempt.method === 'POST') {
                const { uid, ...expected } = attempt.body;
                if (!validNoteSnapshot(row, uid)) throw new Error('invalid create acknowledgement');
                const original = row.version === 1 ? row : await call('/' + uid + '/history/1');
                await verifyActor();
                if (
                    !validNoteSnapshot(original, uid) ||
                    original.version !== 1 ||
                    original.status !== 'active' ||
                    !sameNoteFields(original, expected) ||
                    row.created_at !== original.created_at ||
                    row.content_format !== original.content_format ||
                    changedDuring()
                )
                    throw new Error('unconfirmed original');
                apply(row);
                notice.value =
                    row.version === 1
                        ? 'Заметка сохранена.'
                        : 'Заметка уже создана; исходная запись подтверждена в истории.';
            } else {
                await verifyActor();
                if (
                    !noteMutationMatches(row, current.value, attempt.body) ||
                    (attempt.body.operation !== 'revise' && changedDuring())
                )
                    throw new Error('invalid change acknowledgement');
                apply(row, attempt.body.operation === 'revise' && changedDuring());
                notice.value = 'Заметка сохранена.';
            }
        };
        try {
            await confirm(await call(attempt.path, attempt.method, attempt.body));
        } catch (f) {
            if (
                f instanceof Denied &&
                f.status === 409 &&
                f.code !== 'research_actor_mismatch' &&
                attempt.method === 'PUT'
            ) {
                const row = await call(attempt.path);
                if (
                    !validNoteSnapshot(row, current.value.id) ||
                    row.version < current.value.version
                )
                    throw new Error('invalid reconciliation');
                if (noteMutationMatches(row, current.value, attempt.body)) {
                    await confirm(row);
                    notice.value = 'Сохранение подтверждено.';
                    return;
                }
            }
            if (f instanceof Denied && [403, 404, 409, 422].includes(f.status))
                pending.value = null;
            throw f;
        }
    });
}
function history(more = false) {
    return work(async () => {
        const data = await call(
            '/' +
                current.value.id +
                '/history' +
                (more && historyBefore.value ? '?before=' + historyBefore.value : '')
        );
        revisions.value = more ? [...revisions.value, ...data.items] : data.items;
        historyBefore.value = data.before;
    });
}
function historyOpen(event) {
    if (event.target.open && !revisions.value.length) void history();
}
function viewRevision(version) {
    return work(async () => {
        const row = await call('/' + current.value.id + '/history/' + version);
        if (!validNoteSnapshot(row, current.value.id) || row.version !== version)
            throw new Error('invalid revision');
        snapshot.value = row;
    });
}
onBeforeRouteLeave(confirmLeave);
onBeforeRouteUpdate(confirmLeave);
function unload(event) {
    if (routeBusy.value) {
        event.preventDefault();
        event.returnValue = '';
    }
}
onMounted(() => {
    window.addEventListener('beforeunload', unload);
    if (canonicalUUID(route.query.note)) void open(route.query.note);
    else void list();
});
onBeforeUnmount(() => {
    alive = false;
    generation++;
    clearTimer();
    controller.abort();
    window.removeEventListener('beforeunload', unload);
    emit('dirty', false);
});
</script>
<style scoped>
.author-notes {
    background: var(--editor-surface, #f4f2ed);
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 8px;
    padding: clamp(12px, 3vw, 24px);
    min-width: 0;
}
.author-notes__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    margin: 12px 0;
}
.author-notes label {
    display: grid;
    gap: 5px;
    margin: 10px 0;
    min-width: 0;
}
.author-notes input,
.author-notes select,
.author-notes textarea {
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
    font: inherit;
    padding: 9px;
    border: 1px solid #939b95;
    border-radius: 4px;
    background: white;
    color: #24312a;
}
.author-notes__list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 8px;
}
.author-notes__item {
    display: grid;
    gap: 5px;
    text-align: left;
    width: 100%;
    background: white;
    color: #23372b;
    border: 1px solid #b5c3b9;
    border-radius: 5px;
    padding: 12px;
    overflow-wrap: anywhere;
    cursor: pointer;
}
.author-notes__error {
    color: #8b2525;
}
.author-notes__snapshot {
    background: white;
    padding: 12px;
    overflow-wrap: anywhere;
}
.author-notes__snapshot pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
</style>
