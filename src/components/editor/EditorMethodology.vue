<template>
    <section class="methodology" aria-label="Личная методология">
        <p>
            Направления, шаблоны и критерии применяются только по выбранной версии. Правки не меняют
            уже закреплённые редакции.
        </p>
        <p v-if="error" role="alert" class="methodology__error">{{ error }}</p>
        <p v-if="notice" role="status">{{ notice }}</p>
        <template v-if="!form">
            <div class="methodology__actions">
                <button
                    class="button button--outline"
                    :aria-pressed="category === 'direction'"
                    :disabled="busy"
                    @click="choose('direction')"
                >
                    Направления</button
                ><button
                    class="button button--outline"
                    :aria-pressed="category === 'methodology'"
                    :disabled="busy"
                    @click="choose('methodology')"
                >
                    Методики и шаблоны</button
                ><button
                    v-if="canCreate"
                    class="button button--primary"
                    :disabled="busy"
                    @click="start()"
                >
                    {{ category === 'direction' ? 'Своё направление' : 'Новая методика' }}
                </button>
            </div>
            <label
                >Состояние
                <select aria-label="Состояние" v-model="filter" :disabled="busy" @change="list()">
                    <option value="active">Действующие</option>
                    <option value="archived">Архив</option>
                </select></label
            >
            <ul class="methodology__list">
                <li v-for="row in rows" :key="row.id">
                    <button class="methodology__item" :disabled="busy" @click="open(row.id)">
                        <strong>{{ row.label }}</strong
                        ><span
                            >{{
                                row.is_default
                                    ? 'Стандартное направление'
                                    : category === 'methodology'
                                    ? methodKinds[row.kind]
                                    : 'Личное направление'
                            }}
                            · v{{ row.version }}</span
                        >
                    </button>
                </li>
            </ul>
            <p v-if="!busy && !rows.length">Пока нет записей.</p>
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
            <div class="methodology__actions">
                <button class="button button--outline" :disabled="busy || !!pending" @click="close">
                    К списку</button
                ><span v-if="current">Версия {{ current.version }}</span
                ><span v-if="changed">Несохранённые изменения</span
                ><button
                    v-if="current?.is_default && canCreate"
                    class="button button--outline"
                    :disabled="busy"
                    @click="copyDefault"
                >
                    Создать свою копию
                </button>
            </div>
            <form @submit.prevent="save">
                <fieldset :disabled="formLocked">
                    <template v-if="category === 'direction'"
                        ><label
                            >Название направления<input
                                v-model="nameModel"
                                maxlength="150"
                                required /></label
                        ><label
                            >Описание<textarea
                                v-model="descriptionModel"
                                maxlength="8000"
                                rows="6"
                            /></label
                    ></template>
                    <template v-else
                        ><label
                            >Вид
                            <select v-model="kindModel" aria-label="Вид методики">
                                <option v-for="(label, key) in methodKinds" :key="key" :value="key">
                                    {{ label }}
                                </option>
                            </select></label
                        ><label
                            >Название методики<input
                                v-model="titleModel"
                                maxlength="255"
                                required /></label
                        ><label
                            >Текст методики<textarea
                                v-model="bodyModel"
                                rows="8"
                                maxlength="32768"
                            />
                        </label>
                        <div class="methodology-checklist">
                            <p>Проверочные пункты (каждый пункт может содержать несколько строк)</p>
                            <div v-for="(item, index) in form.checklist" :key="index">
                                <label
                                    >Проверочный пункт {{ index + 1 }}
                                    <textarea
                                        :value="item"
                                        :aria-label="'Проверочный пункт ' + (index + 1)"
                                        maxlength="500"
                                        rows="2"
                                        @input="changeChecklist(index, $event.target.value)"
                                    />
                                </label>
                                <button
                                    type="button"
                                    class="button button--outline"
                                    @click="removeChecklist(index)"
                                    :aria-label="'Удалить проверочный пункт ' + (index + 1)"
                                >
                                    Удалить пункт
                                </button>
                            </div>
                            <button
                                type="button"
                                class="button button--outline"
                                :disabled="form.checklist.length >= 50"
                                @click="addChecklist"
                            >
                                Добавить проверочный пункт
                            </button>
                        </div>
                        <label
                            >Направление
                            <select v-model="directionChoice" aria-label="Направление">
                                <option value="">Без направления</option>
                                <option
                                    v-if="
                                        form.direction_id &&
                                        !directions.some(
                                            d =>
                                                d.id === form.direction_id &&
                                                d.version === form.direction_version
                                        )
                                    "
                                    :value="directionChoice"
                                >
                                    {{ pinnedDirectionName }} · закреплённая v{{
                                        form.direction_version
                                    }}
                                </option>
                                <option
                                    v-for="d in directions"
                                    :key="d.id + ':' + d.version"
                                    :value="d.id + ':' + d.version"
                                >
                                    {{ d.label }} · v{{ d.version }}
                                </option>
                            </select></label
                        >
                        >
                        <p v-if="form.direction_id">
                            Редакция направления: {{ form.direction_version }}
                        </p>
                        <p
                            v-if="
                                form.direction_id &&
                                current?.direction_reference &&
                                form.direction_id === current.direction_id
                            "
                        >
                            Текущая редакция: {{ current.direction_reference.current_name }} · v{{
                                current.direction_reference.current_version
                            }}
                            ·
                            {{
                                current.direction_reference.current_status === 'archived'
                                    ? 'архив'
                                    : 'активна'
                            }}. Закрепление меняется только явным выбором версии.
                        </p>
                        <button
                            v-if="directionBefore"
                            type="button"
                            class="button button--outline"
                            @click="loadDirections(true)"
                        >
                            Ещё направления
                        </button></template
                    >
                </fieldset>
                <div class="methodology__actions">
                    <button
                        v-if="editable && !pending"
                        class="button button--primary"
                        :disabled="busy || !changed || !valid"
                        type="submit"
                    >
                        Сохранить</button
                    ><button
                        v-if="pending"
                        type="button"
                        class="button button--primary"
                        :disabled="busy"
                        @click="submit"
                    >
                        Проверить и повторить запрос</button
                    ><button
                        v-if="current && !current.is_default && canWrite && !changed && !pending"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="transition"
                    >
                        {{ current.status === 'archived' ? 'Восстановить' : 'В архив' }}</button
                    ><button
                        v-if="current && !pending"
                        type="button"
                        class="button button--outline"
                        :disabled="busy"
                        @click="reload"
                    >
                        Обновить с сервера
                    </button>
                </div>
            </form>
            <details v-if="current" :key="current.id + ':' + current.version" @toggle="historyOpen">
                <summary>История версий</summary>
                <ul class="methodology__list">
                    <li v-for="r in revisions" :key="r.version">
                        <button
                            class="methodology__item"
                            :disabled="busy"
                            @click="viewRevision(r.version)"
                        >
                            Версия {{ r.version }}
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
                <div v-if="snapshot" class="methodology__snapshot">
                    <h3>{{ snapshot.name || snapshot.title }} · v{{ snapshot.version }}</h3>
                    <p v-if="snapshot.direction_reference">
                        Закреплённое направление: {{ snapshot.direction_reference.pinned_name }} ·
                        v{{ snapshot.direction_reference.pinned_version }}
                    </p>
                    <pre>{{ snapshot.description || snapshot.body }}</pre>
                    <ul v-if="snapshot.checklist">
                        <li v-for="(item, index) in snapshot.checklist" :key="index">{{ item }}</li>
                    </ul>
                </div>
            </details>
        </template>
    </section>
</template>
<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue';
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router';
import {
    methodKinds,
    entryFields,
    validMethodEntry,
    sameEntryFields,
    confirmsEntryChange,
    validEntryList,
    validEntryHistory
} from '@/domain/editor-methodology.mjs';
const props = defineProps({
    actor: { type: String, required: true },
    role: { type: String, required: true },
    permissions: { type: Array, required: true }
});
const emit = defineEmits(['session-expired', 'dirty']);
const base = '/api/editor/methodology/';
const category = ref('direction'),
    filter = ref('active'),
    rows = ref([]),
    before = ref(null),
    current = ref(null),
    form = ref(null),
    busy = ref(false),
    pending = ref(null),
    error = ref(''),
    notice = ref(''),
    directions = ref([]),
    directionBefore = ref(null),
    revisions = ref([]),
    historyBefore = ref(null),
    snapshot = ref(null);
const canWrite = computed(() => props.permissions.includes('write')),
    canCreate = computed(() => canWrite.value && props.permissions.includes('create'));
const blank = kind =>
    kind === 'direction'
        ? { name: '', description: '' }
        : {
              kind: 'general',
              title: '',
              body: '',
              checklist: [],
              direction_id: null,
              direction_version: null
          };
function viewFields(row) {
    const out = Object.fromEntries(entryFields[category.value].map(k => [k, row[k]]));
    if (category.value === 'methodology') out.checklist = [...out.checklist];
    return out;
}
function payload() {
    return category.value === 'methodology'
        ? { ...form.value, checklist: [...form.value.checklist] }
        : { ...form.value };
}
const editable = computed(() =>
    current.value
        ? canWrite.value && !current.value.is_default && current.value.status === 'active'
        : canCreate.value
);
const formLocked = computed(() => !editable.value || busy.value || !!pending.value);
function guarded(key) {
    return computed({
        get: () => form.value?.[key],
        set: value => {
            if (form.value && !formLocked.value) form.value[key] = value;
        }
    });
}
const nameModel = guarded('name'),
    descriptionModel = guarded('description'),
    kindModel = guarded('kind'),
    titleModel = guarded('title'),
    bodyModel = guarded('body');
function addChecklist() {
    if (!formLocked.value && form.value.checklist.length < 50) form.value.checklist.push('');
}
function changeChecklist(index, value) {
    if (!formLocked.value && index >= 0 && index < form.value.checklist.length)
        form.value.checklist[index] = value;
}
function removeChecklist(index) {
    if (!formLocked.value) form.value.checklist.splice(index, 1);
}
const directionChoice = computed({
    get: () =>
        form.value?.direction_id
            ? form.value.direction_id + ':' + form.value.direction_version
            : '',
    set: value => {
        if (formLocked.value || value === directionChoice.value) return;
        const row = directions.value.find(d => d.id + ':' + d.version === value);
        if (value && !row) return;
        form.value.direction_id = row?.id ?? null;
        form.value.direction_version = row?.version ?? null;
    }
});
const pinnedDirectionName = computed(() =>
    current.value?.direction_id === form.value?.direction_id &&
    current.value?.direction_version === form.value?.direction_version
        ? current.value.direction_reference?.pinned_name || 'Закреплённое направление'
        : 'Закреплённое направление'
);
const changed = computed(() => {
    if (!form.value) return false;
    if (current.value) return !sameEntryFields(current.value, payload(), category.value);
    return JSON.stringify(form.value) !== JSON.stringify(blank(category.value));
});
const valid = computed(
    () =>
        !!form.value &&
        (category.value === 'direction'
            ? !!form.value.name.trim()
            : !!form.value.title.trim() &&
              (!!form.value.body.trim() || form.value.checklist.some(x => x.trim())) &&
              new TextEncoder().encode(form.value.body).length <= 32768 &&
              payload().checklist.length <= 50 &&
              payload().checklist.every(x => !!x.trim() && [...x].length <= 500))
);
const dirty = computed(() => changed.value || !!pending.value || (busy.value && !!form.value));
watch(dirty, v => emit('dirty', v));
let creationUid = null,
    alive = true,
    generation = 0;
const controller = new AbortController();
class Denied extends Error {
    constructor(status, code) {
        super(String(status));
        this.status = status;
        this.code = code;
    }
}
async function call(path, method = 'GET', body) {
    const own = generation;
    const response = await fetch(base + path, {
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
    if (!alive || own !== generation) throw new Error('stale');
    if (response.status === 403) await verifyActor();
    if (!response.ok) throw new Denied(response.status, data?.code);
    if (data === null) throw new Error('invalid response');
    await verifyActor();
    if (!alive || own !== generation) throw new Error('stale');
    return data;
}
async function verifyActor() {
    const r = await fetch('/api/editor/me', {
        credentials: 'same-origin',
        cache: 'no-store',
        redirect: 'error',
        signal: controller.signal
    });
    const d = await r.json().catch(() => null);
    if (!alive) throw new Error('stale');
    if (!r.ok) throw new Denied(r.status);
    if (!d || !Array.isArray(d.permissions)) throw new Error('invalid actor');
    if (
        d.uid !== props.actor ||
        d.role !== props.role ||
        JSON.stringify([...d.permissions].sort()) !== JSON.stringify([...props.permissions].sort())
    )
        throw new Denied(409, 'research_actor_mismatch');
}
function fail(f) {
    if (f.status === 401 || f.code === 'research_actor_mismatch') {
        generation++;
        form.value = null;
        current.value = null;
        pending.value = null;
        rows.value = [];
        before.value = null;
        directions.value = [];
        directionBefore.value = null;
        creationUid = null;
        resetHistory();
        emit('session-expired');
        return;
    }
    error.value =
        {
            403: 'Недостаточно полномочий.',
            404: 'Запись недоступна.',
            409: 'Редакция изменилась. Ваши поля сохранены в форме; проверьте данные.',
            422: 'Проверьте поля и размер текста.'
        }[f.status] || 'Нет подтверждения результата. Повторите тот же запрос.';
}
async function work(fn) {
    if (!alive || busy.value) return;
    busy.value = true;
    error.value = '';
    notice.value = '';
    try {
        await fn();
    } catch (f) {
        if (alive) fail(f);
    } finally {
        if (alive) busy.value = false;
    }
}
function resetHistory() {
    revisions.value = [];
    historyBefore.value = null;
    snapshot.value = null;
}
function list(more = false) {
    return work(async () => {
        const q = new URLSearchParams({ status: filter.value });
        if (more && before.value) q.set('before', before.value);
        const data = await call(category.value + '?' + q);
        if (!validEntryList(data, category.value)) throw new Error('invalid list');
        rows.value = more
            ? [...rows.value, ...data.items.filter(r => !rows.value.some(x => x.id === r.id))]
            : data.items;
        before.value = data.before;
    });
}
function choose(kind) {
    category.value = kind;
    filter.value = 'active';
    rows.value = [];
    before.value = null;
    void list();
}
async function directionPage(more = false) {
    const data = await call(
        'direction' + (more && directionBefore.value ? '?before=' + directionBefore.value : '')
    );
    if (!validEntryList(data, 'direction')) throw new Error('invalid directions');
    directions.value = more ? [...directions.value, ...data.items] : data.items;
    directionBefore.value = data.before;
}
function loadDirections(more = false) {
    return work(() => directionPage(more));
}
function start() {
    creationUid = crypto.randomUUID();
    current.value = null;
    form.value = blank(category.value);
    resetHistory();
    if (category.value === 'methodology') void loadDirections();
}
function copyDefault() {
    const values = { ...form.value };
    start();
    form.value = values;
    form.value.name = values.name + ' (личное)';
}
function apply(row) {
    if (!validMethodEntry(row, row.id, category.value)) throw new Error('invalid snapshot');
    current.value = row;
    form.value = viewFields(row);
    pending.value = null;
    resetHistory();
}
function open(id) {
    return work(async () => {
        const before = JSON.stringify(form.value);
        const row = await call(category.value + '/' + id);
        if (
            !validMethodEntry(row, id, category.value) ||
            (current.value?.id === id && row.version < current.value.version)
        )
            throw new Error('invalid revision');
        await verifyActor();
        if (before !== JSON.stringify(form.value)) throw new Error('local changes');
        apply(row);
        if (category.value === 'methodology') await directionPage();
    });
}
function confirmLeave() {
    return (
        !pending.value &&
        (!changed.value || window.confirm('Отменить несохранённые изменения методологии?'))
    );
}
function close() {
    if (!confirmLeave()) return;
    form.value = null;
    current.value = null;
    resetHistory();
    void list();
}
function reload() {
    if (current.value && confirmLeave()) void open(current.value.id);
}
function save() {
    if (!editable.value || busy.value || pending.value || !valid.value || !changed.value) return;
    const content = payload();
    const sent = JSON.parse(JSON.stringify(form.value));
    pending.value = current.value
        ? {
              path: category.value + '/' + current.value.id,
              method: 'PUT',
              body: {
                  operation: 'revise',
                  expected_version: current.value.version,
                  fields: content
              },
              sent
          }
        : { path: category.value, method: 'POST', body: { uid: creationUid, ...content }, sent };
    void submit();
}
function transition() {
    if (!current.value || changed.value || busy.value || pending.value) return;
    pending.value = {
        path: category.value + '/' + current.value.id,
        method: 'PUT',
        body: {
            operation: current.value.status === 'archived' ? 'restore' : 'archive',
            expected_version: current.value.version
        },
        sent: JSON.parse(JSON.stringify(form.value))
    };
    void submit();
}
function submit() {
    return work(async () => {
        const attempt = pending.value;
        if (!attempt) return;
        const confirm = async row => {
            if (attempt.method === 'POST') {
                const { uid, ...expected } = attempt.body;
                if (!validMethodEntry(row, uid, category.value)) throw new Error('invalid create');
                const original =
                    row.version === 1 ? row : await call(category.value + '/' + uid + '/history/1');
                if (
                    !validMethodEntry(original, uid, category.value) ||
                    original.version !== 1 ||
                    original.status !== 'active' ||
                    !sameEntryFields(original, expected, category.value) ||
                    row.created_at !== original.created_at
                )
                    throw new Error('invalid original');
            } else if (!confirmsEntryChange(row, current.value, attempt.body, category.value))
                throw new Error('invalid change');
            await verifyActor();
            if (JSON.stringify(form.value) !== JSON.stringify(attempt.sent))
                throw new Error('local changes');
            apply(row);
            notice.value = 'Редакция сохранена.';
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
                    !validMethodEntry(row, current.value.id, category.value) ||
                    row.version < current.value.version
                )
                    throw new Error('invalid reconciliation');
                if (confirmsEntryChange(row, current.value, attempt.body, category.value)) {
                    await confirm(row);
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
            category.value +
                '/' +
                current.value.id +
                '/history' +
                (more && historyBefore.value ? '?before=' + historyBefore.value : '')
        );
        if (!validEntryHistory(data)) throw new Error('invalid history');
        revisions.value = more ? [...revisions.value, ...data.items] : data.items;
        historyBefore.value = data.before;
    });
}
function historyOpen(event) {
    if (event.target.open && !revisions.value.length) void history();
}
function viewRevision(version) {
    return work(async () => {
        const row = await call(category.value + '/' + current.value.id + '/history/' + version);
        if (!validMethodEntry(row, current.value.id, category.value) || row.version !== version)
            throw new Error('invalid revision');
        snapshot.value = row;
    });
}
onBeforeRouteLeave(confirmLeave);
onBeforeRouteUpdate(confirmLeave);
function unload(e) {
    if (dirty.value) {
        e.preventDefault();
        e.returnValue = '';
    }
}
onMounted(() => {
    window.addEventListener('beforeunload', unload);
    void list();
});
onBeforeUnmount(() => {
    alive = false;
    generation++;
    controller.abort();
    window.removeEventListener('beforeunload', unload);
    emit('dirty', false);
});
</script>
<style scoped>
.methodology {
    background: var(--editor-surface, #f4f2ed);
    border: 1px solid var(--editor-border, #d2d1cb);
    border-radius: 8px;
    padding: clamp(12px, 3vw, 24px);
    min-width: 0;
}
.methodology__actions {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    margin: 12px 0;
}
.methodology label {
    display: grid;
    gap: 5px;
    margin: 6px 0;
    min-width: 0;
}
.methodology input,
.methodology select,
.methodology textarea {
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
.methodology fieldset {
    display: grid;
    gap: 8px;
    border: 0;
    padding: 0;
    min-width: 0;
}
.methodology__list {
    list-style: none;
    padding: 0;
    display: grid;
    gap: 8px;
}
.methodology__item {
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
.methodology__error {
    color: #8b2525;
}
.methodology__snapshot {
    background: white;
    padding: 12px;
    overflow-wrap: anywhere;
}
.methodology__snapshot pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
}
</style>
